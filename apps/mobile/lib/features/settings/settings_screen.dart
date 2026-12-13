import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/l10n/app_l10n.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/server_url_dialog.dart';

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final themeMode = ref.watch(themeModeProvider);
    final locale = ref.watch(localeProvider);
    final user = ref.watch(currentUserProvider);

    return Scaffold(
      appBar: AppBar(title: Text(tr(ref, 'nav_settings'))),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (user != null)
            Card(
              margin: const EdgeInsets.only(bottom: 16),
              child: ListTile(
                leading: CircleAvatar(
                  backgroundColor: AppTheme.royalAccent.withValues(alpha: 0.15),
                  child: const Icon(Icons.person, color: AppTheme.royalAccent),
                ),
                title: Text((user['full_name'] ?? 'EDUVAULT User').toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                subtitle: Text('${user['email'] ?? ''} • ${(user['role'] ?? '').toString().toUpperCase()}'),
              ),
            ),
          const Text('Appearance Theme', style: TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          SegmentedButton<ThemeMode>(
            segments: const [
              ButtonSegment(value: ThemeMode.light, label: Text('Light'), icon: Icon(Icons.light_mode)),
              ButtonSegment(value: ThemeMode.dark, label: Text('Dark'), icon: Icon(Icons.dark_mode)),
              ButtonSegment(value: ThemeMode.system, label: Text('System'), icon: Icon(Icons.brightness_auto)),
            ],
            selected: {themeMode},
            onSelectionChanged: (sel) => ref.read(themeModeProvider.notifier).setTheme(sel.first),
          ),
          const SizedBox(height: 20),
          const Text('Language', style: TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          DropdownButtonFormField<String>(
            value: locale,
            decoration: const InputDecoration(prefixIcon: Icon(Icons.language)),
            items: const [
              DropdownMenuItem(value: 'en', child: Text('English (EN)')),
              DropdownMenuItem(value: 'fr', child: Text('Français (FR)')),
              DropdownMenuItem(value: 'es', child: Text('Español (ES)')),
              DropdownMenuItem(value: 'ar', child: Text('العربية (AR)')),
            ],
            onChanged: (v) {
              if (v != null) ref.read(localeProvider.notifier).setLocale(v);
            },
          ),
          const SizedBox(height: 20),
          Card(
            child: Column(
              children: [
                ListTile(
                  leading: const Icon(Icons.security_outlined),
                  title: const Text('Account Security & 2FA'),
                  subtitle: const Text('Authenticator 2FA, active sessions, GDPR data export'),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => context.push('/security'),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.credit_card_outlined),
                  title: const Text('Subscriptions & Billing'),
                  subtitle: const Text('Plans, checkout, and payment history'),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => context.push('/billing'),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.dns_outlined),
                  title: const Text('Server Connection URL'),
                  subtitle: Text(ref.watch(apiBaseUrlProvider)),
                  trailing: const Icon(Icons.edit_outlined),
                  onTap: () => showServerUrlDialog(context, ref),
                ),
              ],
            ),
          ),
          const SizedBox(height: 24),
          OutlinedButton.icon(
            icon: const Icon(Icons.logout, color: Colors.red),
            label: const Text('Sign Out & Clear Cached Records'),
            onPressed: () async {
              try {
                await ref.read(dioProvider).post('/auth/logout');
              } catch (_) {}
              ref.read(currentUserProvider.notifier).state = null;
              await ref.read(offlineCacheProvider).wipeAllOnLogout();
              if (context.mounted) context.go('/login');
            },
          ),
        ],
      ),
    );
  }
}
