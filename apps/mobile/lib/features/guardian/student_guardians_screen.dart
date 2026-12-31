import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';

class StudentGuardiansScreen extends ConsumerStatefulWidget {
  const StudentGuardiansScreen({super.key});

  @override
  ConsumerState<StudentGuardiansScreen> createState() => _StudentGuardiansScreenState();
}

class _StudentGuardiansScreenState extends ConsumerState<StudentGuardiansScreen> {
  List<dynamic> _guardians = [];
  bool _loading = true;
  String? _lastInviteCode;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final res = await ref.read(dioProvider).get('/student/guardians');
      if (mounted) {
        setState(() {
          _guardians = res.data as List<dynamic>;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _inviteGuardian() async {
    final emailCtrl = TextEditingController();
    final relCtrl = TextEditingController(text: 'Parent');
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Invite Parent / Guardian'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(controller: emailCtrl, decoration: const InputDecoration(labelText: 'Guardian Email (Optional)')),
            const SizedBox(height: 10),
            TextField(controller: relCtrl, decoration: const InputDecoration(labelText: 'Relationship')),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Generate Code')),
        ],
      ),
    );
    if (ok != true) return;

    try {
      final profiles = await ref.read(offlineCacheProvider).readProfiles();
      if (profiles.isEmpty) throw Exception('No linked student profile.');
      final res = await ref.read(dioProvider).post('/student/guardians/invite', data: {
        'student_id': profiles.first['student']['id'],
        'guardian_email': emailCtrl.text.trim().isEmpty ? null : emailCtrl.text.trim(),
        'relationship': relCtrl.text.trim().isEmpty ? 'Parent' : relCtrl.text.trim(),
      });
      if (mounted) {
        setState(() => _lastInviteCode = (res.data['invite_code'] ?? res.data['invitation_code']) as String?);
      }
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(extractApiError(e))));
      }
    }
  }

  Future<void> _togglePerm(String linkId, String field, bool value) async {
    try {
      await ref.read(dioProvider).patch('/student/guardians/$linkId', data: {field: value});
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(extractApiError(e))));
      }
    }
  }

  Future<void> _revoke(String linkId) async {
    try {
      await ref.read(dioProvider).delete('/student/guardians/$linkId');
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(extractApiError(e))));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Authorized Guardians')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _inviteGuardian,
        icon: const Icon(Icons.person_add_alt_1),
        label: const Text('Invite'),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_lastInviteCode != null)
                  Card(
                    margin: const EdgeInsets.only(bottom: 14),
                    child: ListTile(
                      leading: const Icon(Icons.key, color: AppTheme.royalAccent),
                      title: Text('Invitation Code: $_lastInviteCode', style: const TextStyle(fontWeight: FontWeight.w700)),
                      subtitle: const Text('Share this code with your parent/guardian to link their account.'),
                      trailing: IconButton(
                        icon: const Icon(Icons.copy),
                        onPressed: () => Clipboard.setData(ClipboardData(text: _lastInviteCode!)),
                      ),
                    ),
                  ),
                if (_guardians.isEmpty)
                  const Center(
                    child: Padding(
                      padding: EdgeInsets.all(24),
                      child: Text('No authorized guardians linked yet.'),
                    ),
                  )
                else
                  for (final raw in _guardians)
                    Builder(builder: (context) {
                      final g = raw as Map<String, dynamic>;
                      final id = g['id'].toString();
                      return Card(
                        margin: const EdgeInsets.only(bottom: 12),
                        child: Padding(
                          padding: const EdgeInsets.all(14),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Expanded(
                                    child: Text(
                                      (g['guardian_name'] ?? g['guardian_email'] ?? 'Pending Guardian').toString(),
                                      style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
                                    ),
                                  ),
                                  IconButton(
                                    icon: const Icon(Icons.delete_outline, color: Colors.red),
                                    onPressed: () => _revoke(id),
                                  ),
                                ],
                              ),
                              Text('Relationship: ${g['relationship'] ?? 'Guardian'} • Status: ${g['status'] ?? 'pending'}'),
                              SwitchListTile(
                                dense: true,
                                contentPadding: EdgeInsets.zero,
                                title: const Text('Can View Results'),
                                value: g['can_view_results'] == true,
                                onChanged: (v) => _togglePerm(id, 'can_view_results', v),
                              ),
                              SwitchListTile(
                                dense: true,
                                contentPadding: EdgeInsets.zero,
                                title: const Text('Can View Attendance'),
                                value: g['can_view_attendance'] == true,
                                onChanged: (v) => _togglePerm(id, 'can_view_attendance', v),
                              ),
                              SwitchListTile(
                                dense: true,
                                contentPadding: EdgeInsets.zero,
                                title: const Text('Can Download Reports'),
                                value: g['can_download_reports'] == true,
                                onChanged: (v) => _togglePerm(id, 'can_download_reports', v),
                              ),
                            ],
                          ),
                        ),
                      );
                    }),
              ],
            ),
    );
  }
}
