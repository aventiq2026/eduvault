import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:local_auth/local_auth.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_logo.dart';
import '../../core/widgets/theme_toggle_button.dart';

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _emailCtrl = TextEditingController();
  final _passCtrl = TextEditingController();
  final _mfaCtrl = TextEditingController();
  final _localAuth = LocalAuthentication();
  bool _loading = false;
  bool _needsMfa = false;
  bool _obscure = true;
  String? _error;

  @override
  void dispose() {
    _emailCtrl.dispose();
    _passCtrl.dispose();
    _mfaCtrl.dispose();
    super.dispose();
  }

  Future<void> _login() async {
    if (_emailCtrl.text.trim().isEmpty || _passCtrl.text.isEmpty) {
      setState(() => _error = 'Please enter your email (or student ID) and password.');
      return;
    }
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final dio = ref.read(dioProvider);
      final storage = ref.read(secureStorageProvider);
      final payload = <String, dynamic>{
        'email': _emailCtrl.text.trim(),
        'password': _passCtrl.text,
      };
      if (_needsMfa && _mfaCtrl.text.trim().isNotEmpty) {
        payload['mfa_code'] = _mfaCtrl.text.trim();
      }

      final res = await dio.post('/auth/login', data: payload);
      await storage.write(key: 'eduvault_access_token', value: res.data['access_token']);
      await storage.write(key: 'eduvault_refresh_token', value: res.data['refresh_token']);

      final user = res.data['user'] as Map<String, dynamic>?;
      if (user != null) {
        ref.read(currentUserProvider.notifier).state = user;
        await ref.read(offlineCacheProvider).saveUser(user);
      }

      final role = (user?['role'] as String? ?? 'student').toLowerCase();
      if (mounted) {
        context.go(role == 'parent' ? '/guardian' : '/home');
      }
    } catch (e) {
      final msg = extractApiError(e, 'Authentication failed. Check credentials.');
      if (mounted) {
        setState(() {
          if (msg.toLowerCase().contains('two-factor')) {
            _needsMfa = true;
          }
          _error = msg;
        });
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _biometricUnlock() async {
    try {
      final canCheck = await _localAuth.canCheckBiometrics || await _localAuth.isDeviceSupported();
      if (!canCheck) {
        setState(() => _error = 'Biometric authentication is not available on this device.');
        return;
      }
      final authenticated = await _localAuth.authenticate(
        localizedReason: 'Authenticate to access your EDUVAULT academic records',
      );
      if (!authenticated || !mounted) return;

      final token = await ref.read(secureStorageProvider).read(key: 'eduvault_access_token');
      if (token == null || token.isEmpty) {
        setState(() => _error = 'No saved session found. Please sign in with your password first.');
        return;
      }
      final cachedUser = await ref.read(offlineCacheProvider).readUser();
      if (cachedUser != null) {
        ref.read(currentUserProvider.notifier).state = cachedUser;
      }
      final role = (cachedUser?['role'] as String? ?? 'student').toLowerCase();
      if (mounted) context.go(role == 'parent' ? '/guardian' : '/home');
    } catch (_) {
      if (mounted) setState(() => _error = 'Biometric unlock cancelled or unavailable.');
    }
  }

  @override
  Widget build(BuildContext context) {
    return DarkTextureScaffold(
      body: SafeArea(
        child: Stack(
          children: [
            Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 26, vertical: 20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const GradientHeadline('Welcome Back', fontSize: 34),
                  const SizedBox(height: 6),
                  Text(
                    'Sign in to access your EDUVAULT portal',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                      fontSize: 15,
                    ),
                  ),
                  const SizedBox(height: 32),
                  TextField(
                    controller: _emailCtrl,
                    keyboardType: TextInputType.emailAddress,
                    decoration: const InputDecoration(
                      labelText: 'Email or Student ID',
                    ),
                  ),
                  const SizedBox(height: 16),
                  TextField(
                    controller: _passCtrl,
                    obscureText: _obscure,
                    decoration: InputDecoration(
                      labelText: 'Password',
                      suffixIcon: IconButton(
                        icon: Icon(_obscure ? Icons.visibility_off_outlined : Icons.visibility_outlined),
                        onPressed: () => setState(() => _obscure = !_obscure),
                      ),
                    ),
                  ),
                  if (_needsMfa) ...[
                    const SizedBox(height: 16),
                    TextField(
                      controller: _mfaCtrl,
                      keyboardType: TextInputType.number,
                      maxLength: 6,
                      decoration: const InputDecoration(
                        labelText: '6-Digit 2FA Code',
                      ),
                    ),
                  ],
                  const SizedBox(height: 6),
                  Align(
                    alignment: Alignment.centerRight,
                    child: TextButton(
                      onPressed: () => context.push('/forgot-password'),
                      child: const Text('Forgot?', style: TextStyle(color: AppTheme.cyanAccent, fontSize: 13)),
                    ),
                  ),
                  if (_error != null) ...[
                    const SizedBox(height: 8),
                    Container(
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: Colors.red.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Text(_error!, style: const TextStyle(color: Colors.redAccent, fontSize: 13)),
                    ),
                  ],
                  const SizedBox(height: 18),
                  FilledButton(
                    onPressed: _loading ? null : _login,
                    child: Text(_loading ? 'Signing in...' : 'Sign In'),
                  ),
                  const SizedBox(height: 12),
                  OutlinedButton.icon(
                    onPressed: _biometricUnlock,
                    icon: const Icon(Icons.fingerprint),
                    label: const Text('Unlock with Biometrics'),
                  ),
                  const SizedBox(height: 20),
                  Wrap(
                    alignment: WrapAlignment.center,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Text(
                        "Don't have an account? ",
                        style: TextStyle(color: Theme.of(context).colorScheme.onSurfaceVariant),
                      ),
                      GestureDetector(
                        onTap: () => context.push('/register'),
                        child: const Text(
                          'Sign up',
                          style: TextStyle(color: AppTheme.cyanAccent, fontWeight: FontWeight.w700),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
            const Positioned(
              top: 8,
              right: 12,
              child: ThemeToggleButton(),
            ),
          ],
        ),
      ),
    );
  }
}
