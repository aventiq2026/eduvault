import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/data/world_countries.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_logo.dart';
import '../../core/widgets/country_picker_sheet.dart';
import '../../core/widgets/theme_toggle_button.dart';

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
  WorldCountry _selectedCountry = getCountryByName('United Kingdom');
  WorldCountry _selectedDialCountry = getCountryByName('United Kingdom');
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
      final localPhone = _phoneCtrl.text.trim();
      final fullPhone = localPhone.isEmpty ? null : '${_selectedDialCountry.dialCode} $localPhone';
      final res = await ref.read(dioProvider).post('/auth/register', data: {
        'full_name': _nameCtrl.text.trim(),
        'email': _emailCtrl.text.trim(),
        'country': _selectedCountry.name,
        'phone': fullPhone,
        'password': _passCtrl.text,
        'role': _role,
      });

      if (res.data['verification_required'] == true || res.data['access_token'] == null) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(
                res.data['message']?.toString() ??
                    'Account created! Please verify your email link before signing in.',
              ),
            ),
          );
          context.go('/login');
        }
        return;
      }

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
    return DarkTextureScaffold(
      appBar: AppBar(
        title: const Text('Create Account'),
        actions: const [ThemeToggleButton()],
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const GradientHeadline('Join EduRec', fontSize: 30),
              const SizedBox(height: 6),
              Text(
                'Create your student or guardian portal',
                textAlign: TextAlign.center,
                style: TextStyle(color: Theme.of(context).colorScheme.onSurfaceVariant, fontSize: 14),
              ),
              const SizedBox(height: 22),
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'student', icon: Icon(Icons.school), label: Text('Student / Graduate')),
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
              InkWell(
                borderRadius: BorderRadius.circular(12),
                onTap: () async {
                  final picked = await showWorldCountryPicker(
                    context,
                    title: 'Select Country / Jurisdiction',
                    selected: _selectedCountry,
                  );
                  if (picked != null) {
                    setState(() {
                      _selectedCountry = picked;
                      _selectedDialCountry = picked;
                    });
                  }
                },
                child: InputDecorator(
                  decoration: const InputDecoration(
                    labelText: 'Country / Jurisdiction',
                    suffixIcon: Icon(Icons.arrow_drop_down),
                  ),
                  child: Text('${_selectedCountry.name} (${_selectedCountry.code})'),
                ),
              ),
              const SizedBox(height: 14),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  SizedBox(
                    width: 132,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(12),
                      onTap: () async {
                        final picked = await showWorldCountryPicker(
                          context,
                          title: 'Select Country Dial Code',
                          selected: _selectedDialCountry,
                          showDialCode: true,
                        );
                        if (picked != null) {
                          setState(() => _selectedDialCountry = picked);
                        }
                      },
                      child: InputDecorator(
                        decoration: const InputDecoration(
                          labelText: 'Code',
                          suffixIcon: Icon(Icons.arrow_drop_down),
                        ),
                        child: Text(
                          '${_selectedDialCountry.dialCode} (${_selectedDialCountry.code})',
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: TextField(
                      controller: _phoneCtrl,
                      keyboardType: TextInputType.phone,
                      decoration: const InputDecoration(labelText: 'Phone Number (Optional)'),
                    ),
                  ),
                ],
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
            ],
          ),
        ),
      ),
    );
  }
}
