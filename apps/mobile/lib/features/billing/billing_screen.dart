import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_logo.dart';

class BillingScreen extends ConsumerStatefulWidget {
  const BillingScreen({super.key});

  @override
  ConsumerState<BillingScreen> createState() => _BillingScreenState();
}

class _BillingScreenState extends ConsumerState<BillingScreen> {
  List<dynamic> _plans = [];
  List<dynamic> _history = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final dio = ref.read(dioProvider);
      final plansRes = await dio.get('/billing/plans');
      final histRes = await dio.get('/billing/history');
      final histData = histRes.data;
      final histList = histData is Map ? (histData['payments'] as List<dynamic>? ?? []) : (histData as List<dynamic>);
      if (mounted) {
        setState(() {
          _plans = plansRes.data as List<dynamic>;
          _history = histList;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _startCheckout(Map<String, dynamic> plan) async {
    try {
      final res = await ref.read(dioProvider).post('/billing/checkout', data: {
        'plan_id': plan['id'],
        'provider': 'stripe',
        'billing_cycle': 'monthly',
      });
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Checkout initialized: ${res.data['reference'] ?? 'ready'}')),
        );
      }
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
      appBar: AppBar(title: const Text('Subscriptions & Payments')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  const Text('Available Plans', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 8),
                  if (_plans.isEmpty)
                    const Card(child: Padding(padding: EdgeInsets.all(16), child: Text('No plans configured.')))
                  else
                    for (final raw in _plans)
                      Builder(builder: (context) {
                        final p = raw as Map<String, dynamic>;
                        return Card(
                          margin: const EdgeInsets.only(bottom: 10),
                          child: ListTile(
                            title: Text('${p['name']} (${p['target_role'] ?? 'all'})', style: const TextStyle(fontWeight: FontWeight.w700)),
                            subtitle: Text('${p['currency'] ?? 'USD'} ${p['price_monthly'] ?? 0}/mo'),
                            trailing: FilledButton(
                              onPressed: () => _startCheckout(p),
                              child: const Text('Select'),
                            ),
                          ),
                        );
                      }),
                  const SizedBox(height: 18),
                  const Text('Payment History', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 8),
                  if (_history.isEmpty)
                    const Card(child: Padding(padding: EdgeInsets.all(16), child: Text('No payment transactions yet.')))
                  else
                    for (final raw in _history)
                      Builder(builder: (context) {
                        final h = raw as Map<String, dynamic>;
                        return Card(
                          margin: const EdgeInsets.only(bottom: 8),
                          child: ListTile(
                            title: Text('${h['currency'] ?? 'USD'} ${h['amount'] ?? 0} • ${h['provider'] ?? ''}'),
                            subtitle: Text('Ref: ${h['reference'] ?? ''}'),
                            trailing: StatusBadge(
                              label: (h['status'] ?? 'pending').toString().toUpperCase(),
                              color: h['status'] == 'succeeded' ? AppTheme.emerald : AppTheme.amber,
                            ),
                          ),
                        );
                      }),
                ],
              ),
            ),
    );
  }
}
