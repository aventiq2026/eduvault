import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/network/api_client.dart';
import '../../core/widgets/theme_toggle_button.dart';

class GuardianWardsScreen extends ConsumerStatefulWidget {
  const GuardianWardsScreen({super.key});

  @override
  ConsumerState<GuardianWardsScreen> createState() => _GuardianWardsScreenState();
}

class _GuardianWardsScreenState extends ConsumerState<GuardianWardsScreen> {
  final _inviteCtrl = TextEditingController();
  List<dynamic> _wards = [];
  bool _loading = true;
  String? _message;

  @override
  void initState() {
    super.initState();
    _loadWards();
  }

  Future<void> _loadWards() async {
    try {
      final res = await ref.read(dioProvider).get('/guardian/wards');
      if (mounted) {
        setState(() {
          _wards = res.data as List<dynamic>;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _linkWard() async {
    if (_inviteCtrl.text.trim().isEmpty) return;
    try {
      await ref.read(dioProvider).post('/guardian/link', data: {
        'invite_code': _inviteCtrl.text.trim().toUpperCase(),
      });
      _inviteCtrl.clear();
      setState(() => _message = 'Student linked successfully.');
      await _loadWards();
    } catch (_) {
      setState(() => _message = 'Invalid or expired guardian invite code.');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Parent & Guardian Portal'),
        actions: const [ThemeToggleButton()],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _inviteCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Student Invite Code (GRD-...)',
                    border: OutlineInputBorder(),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              FilledButton(onPressed: _linkWard, child: const Text('Link')),
            ],
          ),
          if (_message != null) ...[
            const SizedBox(height: 8),
            Text(_message!),
          ],
          const SizedBox(height: 16),
          if (_loading)
            const Center(child: CircularProgressIndicator())
          else if (_wards.isEmpty)
            const Text('No authorized wards linked yet.')
          else
            ..._wards.map((w) {
              final student = w['student'] as Map<String, dynamic>? ?? {};
              final summary = w['summary'] as Map<String, dynamic>? ?? {};
              return Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: ListTile(
                  title: Text(student['full_name'] ?? 'Ward', style: const TextStyle(fontWeight: FontWeight.bold)),
                  subtitle: Text('${w['institution']?['name'] ?? ''} • ID: ${student['student_number'] ?? ''}'),
                  trailing: Text('CGPA: ${summary['cgpa'] ?? '—'}', style: const TextStyle(fontWeight: FontWeight.w700)),
                ),
              );
            }),
        ],
      ),
    );
  }
}
