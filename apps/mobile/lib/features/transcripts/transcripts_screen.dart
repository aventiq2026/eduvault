import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:share_plus/share_plus.dart';
import '../../core/network/api_client.dart';

class TranscriptsScreen extends ConsumerStatefulWidget {
  const TranscriptsScreen({super.key});

  @override
  ConsumerState<TranscriptsScreen> createState() => _TranscriptsScreenState();
}

class _TranscriptsScreenState extends ConsumerState<TranscriptsScreen> {
  List<dynamic> _credentials = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final res = await ref.read(dioProvider).get('/credentials');
      if (mounted) {
        setState(() {
          _credentials = res.data as List<dynamic>;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _shareCredential(String credentialId) async {
    final res = await ref.read(dioProvider).post('/shares', data: {
      'credential_id': credentialId,
      'expires_in_hours': 72,
    });
    final url = res.data['share_url'] as String? ?? '';
    if (url.isNotEmpty) {
      await Share.share('Verify my official EDUVAULT academic transcript: $url');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Transcripts & Sharing')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _credentials.isEmpty
              ? const Center(child: Text('No signed credentials issued yet.'))
              : ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: _credentials.length,
                  itemBuilder: (context, idx) {
                    final c = _credentials[idx] as Map<String, dynamic>;
                    return Card(
                      margin: const EdgeInsets.only(bottom: 12),
                      child: ListTile(
                        leading: const Icon(Icons.verified, color: Color(0xFF2563EB)),
                        title: Text(c['document_ref'] ?? 'Transcript'),
                        subtitle: Text('Code: ${c['verification_code']} • Status: ${c['status']}'),
                        trailing: IconButton(
                          icon: const Icon(Icons.share),
                          tooltip: 'Create 72h Share Link',
                          onPressed: () => _shareCredential(c['id'] as String),
                        ),
                      ),
                    );
                  },
                ),
    );
  }
}
