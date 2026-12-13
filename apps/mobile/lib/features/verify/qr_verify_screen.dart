import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import '../../core/network/api_client.dart';

class QrVerifyScreen extends ConsumerStatefulWidget {
  const QrVerifyScreen({super.key});

  @override
  ConsumerState<QrVerifyScreen> createState() => _QrVerifyScreenState();
}

class _QrVerifyScreenState extends ConsumerState<QrVerifyScreen> {
  final _codeCtrl = TextEditingController();
  Map<String, dynamic>? _result;
  bool _loading = false;

  Future<void> _verify(String code) async {
    final cleaned = code.contains('/verify/') ? code.split('/verify/').last.trim() : code.trim();
    if (cleaned.isEmpty) return;
    setState(() => _loading = true);
    try {
      final res = await ref.read(dioProvider).get('/public/verify/$cleaned');
      setState(() => _result = res.data as Map<String, dynamic>);
    } catch (_) {
      setState(() => _result = {'valid': false, 'message': 'Unable to reach verification server.'});
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Verify Academic Credential')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          SizedBox(
            height: 220,
            child: ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: MobileScanner(
                onDetect: (capture) {
                  final raw = capture.barcodes.firstOrNull?.rawValue;
                  if (raw != null && !_loading) _verify(raw);
                },
              ),
            ),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _codeCtrl,
                  decoration: const InputDecoration(labelText: 'Verification Code (VRF-...)', border: OutlineInputBorder()),
                ),
              ),
              const SizedBox(width: 8),
              FilledButton(onPressed: _loading ? null : () => _verify(_codeCtrl.text), child: const Text('Verify')),
            ],
          ),
          if (_result != null) ...[
            const SizedBox(height: 16),
            Card(
              color: _result!['valid'] == true ? Colors.green.withOpacity(0.1) : Colors.red.withOpacity(0.1),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      _result!['outcome'] ?? 'RESULT',
                      style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                    ),
                    const SizedBox(height: 6),
                    Text(_result!['message'] ?? ''),
                    if (_result!['institution_name'] != null) Text('Institution: ${_result!['institution_name']}'),
                    if (_result!['document_ref'] != null) Text('Ref: ${_result!['document_ref']}'),
                  ],
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
