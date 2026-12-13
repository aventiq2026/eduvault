import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';

class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});

  @override
  ConsumerState<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends ConsumerState<SettingsScreen> {
  List<dynamic> _payments = [];
  List<dynamic> _notifications = [];

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    final dio = ref.read(dioProvider);
    try {
      final bill = await dio.get('/billing/history');
      final notes = await dio.get('/notifications');
      if (mounted) {
        setState(() {
          _payments = (bill.data['payments'] as List<dynamic>? ?? []);
          _notifications = notes.data as List<dynamic>;
        });
      }
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    final themeMode = ref.watch(themeModeProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Settings, Theme & Billing')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Text('Appearance Theme', style: TextStyle(fontWeight: FontWeight.bold)),
          const SizedBox(height: 8),
          SegmentedButton<ThemeMode>(
            segments: const [
              ButtonSegment(value: ThemeMode.light, label: Text('Light'), icon: Icon(Icons.light_mode)),
              ButtonSegment(value: ThemeMode.dark, label: Text('Dark'), icon: Icon(Icons.dark_mode)),
              ButtonSegment(value: ThemeMode.system, label: Text('System'), icon: Icon(Icons.brightness_auto)),
            ],
            selected: {themeMode},
            onSelectionChanged: (sel) {
              ref.read(themeModeProvider.notifier).state = sel.first;
            },
          ),
          const SizedBox(height: 24),
          const Text('Recent Notifications', style: TextStyle(fontWeight: FontWeight.bold)),
          const SizedBox(height: 8),
          if (_notifications.isEmpty)
            const Text('No notifications.')
          else
            ..._notifications.take(5).map((n) => ListTile(
                  dense: true,
                  leading: const Icon(Icons.notifications_outlined),
                  title: Text(n['title'] ?? ''),
                  subtitle: Text(n['message'] ?? ''),
                )),
          const SizedBox(height: 24),
          const Text('Payment & Subscription History', style: TextStyle(fontWeight: FontWeight.bold)),
          const SizedBox(height: 8),
          if (_payments.isEmpty)
            const Text('No transactions recorded.')
          else
            ..._payments.map((p) => ListTile(
                  dense: true,
                  title: Text('${p['invoice_number']} • ${p['currency']} ${p['amount']}'),
                  subtitle: Text('${p['purpose']} (${p['status']})'),
                )),
          const SizedBox(height: 24),
          OutlinedButton.icon(
            icon: const Icon(Icons.logout, color: Colors.red),
            label: const Text('Sign Out & Clear Cached Records'),
            onPressed: () async {
              await ref.read(offlineCacheProvider).wipeAllOnLogout();
              if (context.mounted) context.go('/login');
            },
          ),
        ],
      ),
    );
  }
}
