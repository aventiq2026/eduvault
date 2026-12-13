import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:local_auth/local_auth.dart';
import '../../core/network/api_client.dart';

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _emailCtrl = TextEditingController();
  final _passCtrl = TextEditingController();
  final _localAuth = LocalAuthentication();
  bool _loading = false;
  String? _error;

  Future<void> _login() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final dio = ref.read(dioProvider);
      final storage = ref.read(secureStorageProvider);
      final res = await dio.post('/auth/login', data: {
        'email': _emailCtrl.text.trim(),
        'password': _passCtrl.text,
      });
      await storage.write(key: 'eduvault_access_token', value: res.data['access_token']);
      await storage.write(key: 'eduvault_refresh_token', value: res.data['refresh_token']);
      if (mounted) context.go('/home');
    } catch (e) {
      setState(() => _error = 'Authentication failed. Check credentials.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _biometricUnlock() async {
    final canCheck = await _localAuth.canCheckBiometrics;
    if (!canCheck) return;
    final authenticated = await _localAuth.authenticate(
      localizedReason: 'Authenticate to access your EDUVAULT academic records',
    );
    if (authenticated && mounted) {
      final token = await ref.read(secureStorageProvider).read(key: 'eduvault_access_token');
      if (token != null && mounted) context.go('/home');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Icon(Icons.verified_user, size: 56, color: Color(0xFF2563EB)),
              const SizedBox(height: 12),
              const Text(
                'EDUVAULT',
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 28, fontWeight: FontWeight.w800),
              ),
              const Text(
                'Your Academic Records. Securely Stored. Accessible Anywhere.',
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 32),
              TextField(controller: _emailCtrl, decoration: const InputDecoration(labelText: 'Email Address', border: OutlineInputBorder())),
              const SizedBox(height: 14),
              TextField(controller: _passCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'Password', border: OutlineInputBorder())),
              if (_error != null) ...[
                const SizedBox(height: 10),
                Text(_error!, style: const TextStyle(color: Colors.red)),
              ],
              const SizedBox(height: 18),
              FilledButton(
                onPressed: _loading ? null : _login,
                child: Text(_loading ? 'Signing in...' : 'Sign In'),
              ),
              const SizedBox(height: 10),
              OutlinedButton.icon(
                onPressed: _biometricUnlock,
                icon: const Icon(Icons.fingerprint),
                label: const Text('Unlock with Biometrics'),
              ),
              TextButton.icon(
                onPressed: () => context.push('/verify'),
                icon: const Icon(Icons.qr_code_scanner),
                label: const Text('Scan & Verify Academic Credential'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
