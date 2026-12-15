import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/network/api_client.dart';
import '../../core/widgets/theme_toggle_button.dart';

class ForgotPasswordScreen extends ConsumerStatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  ConsumerState<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends ConsumerState<ForgotPasswordScreen> {
  final _emailCtrl = TextEditingController();
  final _tokenCtrl = TextEditingController();
  final _newPassCtrl = TextEditingController();
  bool _codeSent = false;
  bool _loading = false;
  bool _obscure = true;
  String? _status;

  @override
  void dispose() {
    _emailCtrl.dispose();
    _tokenCtrl.dispose();
    _newPassCtrl.dispose();
    super.dispose();
  }

  Future<void> _requestReset() async {
    setState(() {
      _loading = true;
      _status = null;
    });
    try {
      await ref.read(dioProvider).post('/auth/password-reset/request', data: {
        'email': _emailCtrl.text.trim(),
      });
      if (mounted) {
        setState(() {
          _codeSent = true;
          _status = 'If an account exists for that email, a reset token has been sent.';
        });
      }
    } catch (e) {
      if (mounted) setState(() => _status = extractApiError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _confirmReset() async {
    setState(() {
      _loading = true;
      _status = null;
    });
    try {
      await ref.read(dioProvider).post('/auth/password-reset/confirm', data: {
        'token': _tokenCtrl.text.trim(),
        'new_password': _newPassCtrl.text,
      });
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Password updated. You can now sign in.')),
        );
        context.go('/login');
      }
    } catch (e) {
      if (mounted) setState(() => _status = extractApiError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Reset Password'),
        actions: const [ThemeToggleButton()],
      ),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextField(
              controller: _emailCtrl,
              enabled: !_codeSent,
              keyboardType: TextInputType.emailAddress,
              decoration: const InputDecoration(labelText: 'Account Email Address'),
            ),
            if (_codeSent) ...[
              const SizedBox(height: 14),
              TextField(
                controller: _tokenCtrl,
                decoration: const InputDecoration(labelText: 'Reset Token'),
              ),
              const SizedBox(height: 14),
              TextField(
                controller: _newPassCtrl,
                obscureText: _obscure,
                decoration: InputDecoration(
                  labelText: 'New Password',
                  suffixIcon: IconButton(
                    icon: Icon(_obscure ? Icons.visibility_off_outlined : Icons.visibility_outlined),
                    onPressed: () => setState(() => _obscure = !_obscure),
                  ),
                ),
              ),
            ],
            if (_status != null) ...[
              const SizedBox(height: 12),
              Text(_status!, style: const TextStyle(fontSize: 13)),
            ],
            const SizedBox(height: 18),
            FilledButton(
              onPressed: _loading ? null : (_codeSent ? _confirmReset : _requestReset),
              child: Text(_loading ? 'Processing...' : (_codeSent ? 'Confirm New Password' : 'Send Reset Token')),
            ),
          ],
        ),
      ),
    );
  }
}
