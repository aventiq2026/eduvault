import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_logo.dart';

class SecurityScreen extends ConsumerStatefulWidget {
  const SecurityScreen({super.key});

  @override
  ConsumerState<SecurityScreen> createState() => _SecurityScreenState();
}

class _SecurityScreenState extends ConsumerState<SecurityScreen> {
  Map<String, dynamic>? _me;
  List<dynamic> _sessions = [];
  String? _mfaSecret;
  final _mfaCodeCtrl = TextEditingController();
  bool _loading = true;
  String? _message;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _mfaCodeCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final dio = ref.read(dioProvider);
      final meRes = await dio.get('/auth/me');
      final sessRes = await dio.get('/auth/sessions');
      if (mounted) {
        setState(() {
          _me = meRes.data as Map<String, dynamic>;
          _sessions = sessRes.data as List<dynamic>;
          _loading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _message = extractApiError(e);
          _loading = false;
        });
      }
    }
  }

  Future<void> _setupMfa() async {
    try {
      final res = await ref.read(dioProvider).post('/auth/mfa/setup');
      if (mounted) {
        setState(() {
          _mfaSecret = res.data['secret'] as String?;
          _message = 'Add this secret to your authenticator app, then enter the 6-digit code below.';
        });
      }
    } catch (e) {
      if (mounted) setState(() => _message = extractApiError(e));
    }
  }

  Future<void> _verifyMfa() async {
    try {
      await ref.read(dioProvider).post('/auth/mfa/verify', data: {
        'code': _mfaCodeCtrl.text.trim(),
      });
      _mfaCodeCtrl.clear();
      _mfaSecret = null;
      await _load();
      if (mounted) setState(() => _message = 'Two-factor authentication enabled.');
    } catch (e) {
      if (mounted) setState(() => _message = extractApiError(e));
    }
  }

  Future<void> _revokeSession(String id) async {
    try {
      await ref.read(dioProvider).delete('/auth/sessions/$id');
      await _load();
    } catch (e) {
      if (mounted) setState(() => _message = extractApiError(e));
    }
  }

  Future<void> _exportData() async {
    try {
      await ref.read(dioProvider).get('/auth/data-export');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Personal data export package retrieved successfully.')),
        );
      }
    } catch (e) {
      if (mounted) setState(() => _message = extractApiError(e));
    }
  }

  @override
  Widget build(BuildContext context) {
    final mfaEnabled = _me?['mfa_enabled'] == true;
    return Scaffold(
      appBar: AppBar(title: const Text('Account Security & Privacy')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_message != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Card(
                      child: Padding(
                        padding: const EdgeInsets.all(12),
                        child: Text(_message!, style: const TextStyle(fontSize: 13)),
                      ),
                    ),
                  ),
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Text('Two-Factor Authentication', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                            StatusBadge(
                              label: mfaEnabled ? 'ENABLED' : 'OFF',
                              color: mfaEnabled ? AppTheme.emerald : AppTheme.amber,
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        if (!mfaEnabled && _mfaSecret == null)
                          FilledButton.icon(
                            onPressed: _setupMfa,
                            icon: const Icon(Icons.security),
                            label: const Text('Enable 2FA (TOTP)'),
                          ),
                        if (_mfaSecret != null) ...[
                          SelectableText('Secret: $_mfaSecret', style: const TextStyle(fontWeight: FontWeight.w600)),
                          TextButton.icon(
                            onPressed: () => Clipboard.setData(ClipboardData(text: _mfaSecret!)),
                            icon: const Icon(Icons.copy, size: 16),
                            label: const Text('Copy Secret'),
                          ),
                          const SizedBox(height: 8),
                          TextField(
                            controller: _mfaCodeCtrl,
                            keyboardType: TextInputType.number,
                            decoration: const InputDecoration(labelText: 'Enter 6-digit code'),
                          ),
                          const SizedBox(height: 10),
                          FilledButton(onPressed: _verifyMfa, child: const Text('Verify & Activate 2FA')),
                        ],
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 16),
                const Text('Active Sessions', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                const SizedBox(height: 8),
                for (final s in _sessions)
                  Card(
                    margin: const EdgeInsets.only(bottom: 8),
                    child: ListTile(
                      leading: const Icon(Icons.devices),
                      title: Text((s['ip_address'] ?? 'Unknown IP').toString()),
                      subtitle: Text('Expires: ${s['expires_at'] ?? ''}'),
                      trailing: IconButton(
                        icon: const Icon(Icons.logout, color: Colors.red),
                        tooltip: 'Revoke session',
                        onPressed: () => _revokeSession(s['id'].toString()),
                      ),
                    ),
                  ),
                const SizedBox(height: 16),
                OutlinedButton.icon(
                  onPressed: _exportData,
                  icon: const Icon(Icons.download_for_offline_outlined),
                  label: const Text('Export My Personal Data (GDPR / NDPA)'),
                ),
              ],
            ),
    );
  }
}
