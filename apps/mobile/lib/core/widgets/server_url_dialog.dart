import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../network/api_client.dart';

Future<void> showServerUrlDialog(BuildContext context, WidgetRef ref) async {
  final current = ref.read(apiBaseUrlProvider);
  final ctrl = TextEditingController(text: current);

  final saved = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: const Text('Server Connection'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Enter your EDUVAULT backend URL (EC2 public IP, CloudFront HTTPS URL, or local Wi-Fi IP):',
            style: TextStyle(fontSize: 12.5),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: ctrl,
            keyboardType: TextInputType.url,
            decoration: const InputDecoration(
              labelText: 'Backend API URL',
              hintText: 'http://192.168.1.10:8000/api/v1',
            ),
          ),
        ],
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
        FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Save URL')),
      ],
    ),
  );

  if (saved == true) {
    await ref.read(apiBaseUrlProvider.notifier).setUrl(ctrl.text);
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Server URL set to ${ref.read(apiBaseUrlProvider)}')),
      );
    }
  }
}
