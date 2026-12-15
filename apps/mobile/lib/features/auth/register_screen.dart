import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_logo.dart';
import '../../core/widgets/server_url_dialog.dart';

class RegisterScreen extends ConsumerStatefulWidget {
  const RegisterScreen({super.key});

  @override
  ConsumerState<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends ConsumerState<RegisterScreen> {
  final _nameCtrl = TextEditingController();
  final _emailCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();
  final _passCtrl = TextEditingController();
  String _role = 'student';
  bool _loading = false;
  bool _obscure = true;
  String? _error;

  @override
  void dispose() {
    _nameCtrl.dispose();
    _emailCtrl.dispose();
    _phoneCtrl.dispose();
    _passCtrl.dispose();
    super.dispose();
  }

  Future<void> _register() async {
    if (_nameCtrl.text.trim().isEmpty || _emailCtrl.text.trim().isEmpty || _passCtrl.text.length < 8) {
      setState(() => _error = 'Enter full name, valid email, and password (min 8 chars).');
      return;
    }
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await ref.read(dioProvider).post('/auth/register', data: {
        'full_name': _nameCtrl.text.trim(),
        'email': _emailCtrl.text.trim(),
        'phone': _phoneCtrl.text.trim().isEmpty ? null : _phoneCtrl.text.trim(),
        'password': _passCtrl.text,
        'role': _role,
      });

      final storage = ref.read(secureStorageProvider);
      await storage.write(key: 'eduvault_access_token', value: res.data['access_token']);
      await storage.write(key: 'eduvault_refresh_token', value: res.data['refresh_token']);
      final user = res.data['user'] as Map<String, dynamic>?;
      if (user != null) {
        ref.read(currentUserProvider.notifier).state = user;
        await ref.read(offlineCacheProvider).saveUser(user);
      }

      if (mounted) {
        context.go(_role == 'parent' ? '/guardian' : '/home');
      }
    } catch (e) {
      if (mounted) setState(() => _error = extractApiError(e, 'Registration failed.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final serverUrl = ref.watch(apiBaseUrlProvider);

    return DarkTextureScaffold(
      appBar: AppBar(title: const Text('Create Account')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const GradientHeadline('Join EDUVAULT', fontSize: 30),
              const SizedBox(height: 6),
              Text(
                'Create your student or guardian portal',
                textAlign: TextAlign.center,
                style: TextStyle(color: Theme.of(context).colorScheme.onSurfaceVariant, fontSize: 14),
              ),
              const SizedBox(height: 22),
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'student', icon: Icon(Icons.school), label: Text('Student')),
                  ButtonSegment(value: 'parent', icon: Icon(Icons.family_restroom), label: Text('Parent / Guardian')),
                ],
                selected: {_role},
                onSelectionChanged: (s) => setState(() => _role = s.first),
              ),
              const SizedBox(height: 18),
              TextField(
                controller: _nameCtrl,
                decoration: const InputDecoration(labelText: 'Full Name'),
              ),
              const SizedBox(height: 14),
              TextField(
                controller: _emailCtrl,
                keyboardType: TextInputType.emailAddress,
                decoration: const InputDecoration(labelText: 'Email Address'),
              ),
              const SizedBox(height: 14),
              TextField(
                controller: _phoneCtrl,
                keyboardType: TextInputType.phone,
                decoration: const InputDecoration(labelText: 'Phone Number (Optional)'),
              ),
              const SizedBox(height: 14),
              TextField(
                controller: _passCtrl,
                obscureText: _obscure,
                decoration: InputDecoration(
                  labelText: 'Password (8+ characters)',
                  suffixIcon: IconButton(
                    icon: Icon(_obscure ? Icons.visibility_off_outlined : Icons.visibility_outlined),
                    onPressed: () => setState(() => _obscure = !_obscure),
                  ),
                ),
              ),
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(_error!, style: const TextStyle(color: Colors.redAccent, fontSize: 13)),
              ],
              const SizedBox(height: 20),
              FilledButton(
                onPressed: _loading ? null : _register,
                child: Text(_loading ? 'Creating account...' : 'Sign Up'),
              ),
              const SizedBox(height: 10),
              TextButton.icon(
                onPressed: () => showServerUrlDialog(context, ref),
                icon: const Icon(Icons.dns_outlined, size: 16, color: AppTheme.cyanAccent),
                label: Text(
                  'Server: $serverUrl',
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 11.5, color: AppTheme.cyanAccent),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
