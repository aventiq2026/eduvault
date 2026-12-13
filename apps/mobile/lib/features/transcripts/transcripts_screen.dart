import 'dart:io';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_logo.dart';

class TranscriptsScreen extends ConsumerStatefulWidget {
  const TranscriptsScreen({super.key});

  @override
  ConsumerState<TranscriptsScreen> createState() => _TranscriptsScreenState();
}

class _TranscriptsScreenState extends ConsumerState<TranscriptsScreen>
    with SingleTickerProviderStateMixin {
  late final TabController _tabCtrl;
  List<dynamic> _credentials = [];
  List<dynamic> _requests = [];
  List<dynamic> _shares = [];
  List<Map<String, dynamic>> _offlineDocs = [];
  bool _loading = true;
  String? _busyId;

  @override
  void initState() {
    super.initState();
    _tabCtrl = TabController(length: 3, vsync: this);
    _load();
  }

  @override
  void dispose() {
    _tabCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final dio = ref.read(dioProvider);
    final cache = ref.read(offlineCacheProvider);
    try {
      final creds = await dio.get('/credentials');
      final reqs = await dio.get('/transcripts/requests');
      final shares = await dio.get('/shares');
      final offline = await cache.readOfflineTranscripts();
      if (mounted) {
        setState(() {
          _credentials = creds.data as List<dynamic>;
          _requests = reqs.data as List<dynamic>;
          _shares = shares.data as List<dynamic>;
          _offlineDocs = offline;
          _loading = false;
        });
      }
    } catch (_) {
      final offline = await cache.readOfflineTranscripts();
      if (mounted) {
        setState(() {
          _offlineDocs = offline;
          _loading = false;
        });
      }
    }
  }

  Future<void> _downloadAndSharePdf(Map<String, dynamic> cred) async {
    final id = cred['id'].toString();
    setState(() => _busyId = id);
    try {
      final dio = ref.read(dioProvider);
      final linkRes = await dio.post('/credentials/$id/download-link');
      final dlToken = linkRes.data['download_token'] as String?;
      final dir = await getApplicationDocumentsDirectory();
      final refCode = (cred['document_ref'] ?? id).toString().replaceAll('/', '_');
      final filePath = '${dir.path}/$refCode.pdf';

      await dio.download(
        '/credentials/$id/pdf',
        filePath,
        queryParameters: dlToken != null ? {'dl': dlToken} : null,
        options: Options(responseType: ResponseType.bytes),
      );

      await ref.read(offlineCacheProvider).saveOfflineTranscriptMeta({
        'id': id,
        'document_ref': cred['document_ref'],
        'verification_code': cred['verification_code'],
        'file_path': filePath,
      });

      await Share.shareXFiles(
        [XFile(filePath)],
        text: 'Official EDUVAULT Academic Transcript (${cred['verification_code']})',
      );
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(extractApiError(e, 'Unable to download transcript PDF.'))),
        );
      }
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _shareCredentialLink(String credentialId) async {
    try {
      final res = await ref.read(dioProvider).post('/shares', data: {
        'credential_id': credentialId,
        'expires_in_hours': 72,
      });
      final url = res.data['share_url'] as String? ?? '';
      await _load();
      if (url.isNotEmpty) {
        await Share.share('Verify my official EDUVAULT academic transcript: $url');
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(extractApiError(e))),
        );
      }
    }
  }

  Future<void> _requestTranscript() async {
    final purposeCtrl = TextEditingController();
    final recipientCtrl = TextEditingController();
    String type = 'official';

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('Request Transcript'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<String>(
                value: type,
                decoration: const InputDecoration(labelText: 'Transcript Type'),
                items: const [
                  DropdownMenuItem(value: 'official', child: Text('Official Transcript')),
                  DropdownMenuItem(value: 'unofficial', child: Text('Unofficial Transcript')),
                  DropdownMenuItem(value: 'interim', child: Text('Interim Transcript')),
                ],
                onChanged: (v) => setS(() => type = v ?? 'official'),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: recipientCtrl,
                decoration: const InputDecoration(labelText: 'Recipient / Institution (Optional)'),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: purposeCtrl,
                decoration: const InputDecoration(labelText: 'Purpose (e.g. Graduate Admission)'),
              ),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Submit')),
          ],
        ),
      ),
    );
    if (ok != true) return;

    try {
      final profiles = await ref.read(offlineCacheProvider).readProfiles();
      if (profiles.isEmpty) {
        throw Exception('No linked student profile found.');
      }
      final studentId = profiles.first['student']['id'];
      await ref.read(dioProvider).post('/transcripts/requests', data: {
        'student_id': studentId,
        'transcript_type': type,
        'recipient_name': recipientCtrl.text.trim().isEmpty ? null : recipientCtrl.text.trim(),
        'purpose': purposeCtrl.text.trim().isEmpty ? 'Academic Record Access' : purposeCtrl.text.trim(),
      });
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(extractApiError(e, 'Could not submit transcript request.'))),
        );
      }
    }
  }

  Future<void> _revokeShare(String shareId) async {
    try {
      await ref.read(dioProvider).delete('/shares/$shareId');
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
      appBar: AppBar(
        title: const Text('Transcripts & Sharing'),
        bottom: TabBar(
          controller: _tabCtrl,
          tabs: const [
            Tab(text: 'Credentials'),
            Tab(text: 'Requests'),
            Tab(text: 'Share Links'),
          ],
        ),
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _requestTranscript,
        icon: const Icon(Icons.add),
        label: const Text('Request'),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : TabBarView(
              controller: _tabCtrl,
              children: [
                _buildCredentialsTab(),
                _buildRequestsTab(),
                _buildSharesTab(),
              ],
            ),
    );
  }

  Widget _buildCredentialsTab() {
    if (_credentials.isEmpty && _offlineDocs.isEmpty) {
      return const Center(child: Text('No signed credentials issued yet.'));
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          for (final raw in _credentials)
            Builder(builder: (context) {
              final c = raw as Map<String, dynamic>;
              final id = c['id'].toString();
              final isBusy = _busyId == id;
              return Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.verified, color: AppTheme.royalAccent),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              (c['document_ref'] ?? 'Official Transcript').toString(),
                              style: const TextStyle(fontWeight: FontWeight.w700),
                            ),
                          ),
                          StatusBadge(
                            label: (c['status'] ?? 'valid').toString().toUpperCase(),
                            color: c['status'] == 'revoked' ? AppTheme.rose : AppTheme.emerald,
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text('Verification Code: ${c['verification_code'] ?? ''}'),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Expanded(
                            child: FilledButton.icon(
                              onPressed: isBusy ? null : () => _downloadAndSharePdf(c),
                              icon: const Icon(Icons.picture_as_pdf_outlined, size: 18),
                              label: Text(isBusy ? 'Downloading...' : 'Download PDF'),
                            ),
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: OutlinedButton.icon(
                              onPressed: () => _shareCredentialLink(id),
                              icon: const Icon(Icons.link, size: 18),
                              label: const Text('Share Link'),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              );
            }),
          if (_offlineDocs.isNotEmpty) ...[
            const SizedBox(height: 12),
            const Text('Saved Offline PDFs', style: TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(height: 8),
            for (final doc in _offlineDocs)
              Card(
                margin: const EdgeInsets.only(bottom: 8),
                child: ListTile(
                  leading: const Icon(Icons.offline_pin, color: AppTheme.emerald),
                  title: Text((doc['document_ref'] ?? 'Cached Transcript').toString()),
                  subtitle: Text('Code: ${doc['verification_code'] ?? ''}'),
                  trailing: IconButton(
                    icon: const Icon(Icons.ios_share),
                    onPressed: () async {
                      final path = doc['file_path'] as String?;
                      if (path != null && File(path).existsSync()) {
                        await Share.shareXFiles([XFile(path)]);
                      }
                    },
                  ),
                ),
              ),
          ],
        ],
      ),
    );
  }

  Widget _buildRequestsTab() {
    if (_requests.isEmpty) {
      return const Center(child: Text('No transcript requests submitted yet.'));
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _requests.length,
        itemBuilder: (context, idx) {
          final r = _requests[idx] as Map<String, dynamic>;
          return Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: ListTile(
              title: Text('${(r['transcript_type'] ?? 'official').toString().toUpperCase()} Transcript'),
              subtitle: Text('Purpose: ${r['purpose'] ?? '—'}\nStatus: ${r['status'] ?? 'pending'}'),
              isThreeLine: true,
              trailing: StatusBadge(
                label: (r['fee_paid'] == true ? 'PAID' : (r['status'] ?? 'PENDING')).toString().toUpperCase(),
                color: r['fee_paid'] == true ? AppTheme.emerald : AppTheme.amber,
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildSharesTab() {
    if (_shares.isEmpty) {
      return const Center(child: Text('No active share links created yet.'));
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _shares.length,
        itemBuilder: (context, idx) {
          final s = _shares[idx] as Map<String, dynamic>;
          return Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: ListTile(
              leading: const Icon(Icons.link, color: AppTheme.royalAccent),
              title: Text((s['recipient_email'] ?? 'Public Time-Limited Link').toString()),
              subtitle: Text('Views: ${s['view_count'] ?? 0} • Expires: ${s['expires_at'] ?? '—'}'),
              trailing: IconButton(
                icon: const Icon(Icons.delete_outline, color: Colors.red),
                tooltip: 'Revoke link',
                onPressed: () => _revokeShare(s['id'].toString()),
              ),
            ),
          );
        },
      ),
    );
  }
}
