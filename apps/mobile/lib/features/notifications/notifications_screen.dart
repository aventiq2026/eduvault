import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';

class NotificationsScreen extends ConsumerStatefulWidget {
  const NotificationsScreen({super.key});

  @override
  ConsumerState<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends ConsumerState<NotificationsScreen> {
  List<dynamic> _items = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final res = await ref.read(dioProvider).get('/notifications');
      if (mounted) {
        setState(() {
          _items = res.data as List<dynamic>;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _markRead(String id) async {
    try {
      await ref.read(dioProvider).post('/notifications/$id/read');
      await _load();
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Notifications')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _items.isEmpty
              ? const Center(child: Text('No notifications yet.'))
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView.builder(
                    padding: const EdgeInsets.all(16),
                    itemCount: _items.length,
                    itemBuilder: (context, idx) {
                      final n = _items[idx] as Map<String, dynamic>;
                      final read = n['is_read'] == true;
                      return Card(
                        margin: const EdgeInsets.only(bottom: 10),
                        child: ListTile(
                          leading: Icon(
                            read ? Icons.notifications_none : Icons.notifications_active,
                            color: read ? Colors.grey : AppTheme.royalAccent,
                          ),
                          title: Text(
                            (n['title'] ?? 'Notification').toString(),
                            style: TextStyle(fontWeight: read ? FontWeight.w500 : FontWeight.w700),
                          ),
                          subtitle: Text((n['message'] ?? '').toString()),
                          onTap: read ? null : () => _markRead(n['id'].toString()),
                        ),
                      );
                    },
                  ),
                ),
    );
  }
}
