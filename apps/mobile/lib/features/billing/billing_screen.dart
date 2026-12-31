import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:purchases_flutter/purchases_flutter.dart';
import '../../core/network/api_client.dart';
import '../../core/services/revenuecat_service.dart';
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
  List<dynamic> _graduatedProfiles = [];
  List<dynamic> _pins = [];
  Offerings? _offerings;
  CustomerInfo? _customerInfo;
  bool _loading = true;
  bool _purchasing = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final dio = ref.read(dioProvider);
      final user = ref.read(currentUserProvider);
      final country = user?['country'] as String?;
      final plansRes = await dio.get(
        '/billing/plans',
        queryParameters: country != null && country.isNotEmpty ? {'country': country} : null,
      );
      final histRes = await dio.get('/billing/history');
      final histData = histRes.data;
      final histList = histData is Map ? (histData['payments'] as List<dynamic>? ?? []) : (histData as List<dynamic>);

      List<dynamic> gradProfiles = [];
      List<dynamic> pins = [];
      try {
        final pinRes = await dio.get('/student/verification-pins');
        if (pinRes.data is Map) {
          gradProfiles = (pinRes.data['eligible_graduated_profiles'] as List<dynamic>? ?? []);
          pins = (pinRes.data['pins'] as List<dynamic>? ?? []);
        }
      } catch (_) {}

      Offerings? offerings;
      CustomerInfo? customerInfo;
      final rc = ref.read(revenueCatServiceProvider);
      if (rc.isConfigured) {
        final appUserId = user?['id']?.toString();
        offerings = await rc.getOfferings(appUserId: appUserId);
        customerInfo = await rc.getCustomerInfo(appUserId: appUserId);
      }

      if (mounted) {
        setState(() {
          _plans = plansRes.data as List<dynamic>;
          _history = histList;
          _graduatedProfiles = gradProfiles;
          _pins = pins;
          _offerings = offerings;
          _customerInfo = customerInfo;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _purchasePackage(Package pkg) async {
    setState(() => _purchasing = true);
    try {
      final user = ref.read(currentUserProvider);
      await ref.read(revenueCatServiceProvider).purchasePackage(
            pkg,
            appUserId: user?['id']?.toString(),
          );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Subscription activated: ${pkg.storeProduct.title}')),
        );
      }
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Purchase failed: $e')),
        );
      }
    } finally {
      if (mounted) setState(() => _purchasing = false);
    }
  }

  Future<void> _buyVerificationPin(String studentId) async {
    setState(() => _purchasing = true);
    try {
      final res = await ref.read(dioProvider).post('/student/verification-pins/purchase', data: {
        'student_id': studentId,
        'max_uses': 5,
      });
      final pinCode = res.data['pin']?['pin_code'] ?? '';
      final refCode = res.data['provider_reference'] ?? '';
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('PIN created: $pinCode (Ref: $refCode). Complete checkout to activate.')),
        );
      }
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(extractApiError(e, 'Could not initialize PIN purchase.'))),
        );
      }
    } finally {
      if (mounted) setState(() => _purchasing = false);
    }
  }

  Future<void> _restorePurchases() async {
    setState(() => _purchasing = true);
    try {
      final user = ref.read(currentUserProvider);
      await ref.read(revenueCatServiceProvider).restorePurchases(
            appUserId: user?['id']?.toString(),
          );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Purchases restored and synced.')),
        );
      }
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Restore failed: $e')),
        );
      }
    } finally {
      if (mounted) setState(() => _purchasing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final rc = ref.read(revenueCatServiceProvider);
    final packages = _offerings?.current?.availablePackages ?? const <Package>[];
    final activeEntitlements = _customerInfo?.entitlements.active.keys.toList() ?? const <String>[];

    return Scaffold(
      appBar: AppBar(
        title: const Text('Subscriptions & Payments'),
        actions: [
          if (rc.isConfigured)
            TextButton(
              onPressed: _purchasing ? null : _restorePurchases,
              child: const Text('Restore'),
            ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (activeEntitlements.isNotEmpty) ...[
                    Card(
                      color: AppTheme.emerald.withValues(alpha: 0.12),
                      child: ListTile(
                        leading: const Icon(Icons.verified, color: AppTheme.emerald),
                        title: const Text('Active Mobile Entitlements', style: TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: Text(activeEntitlements.join(', ')),
                      ),
                    ),
                    const SizedBox(height: 12),
                  ],
                  const Text('Mobile In-App Subscriptions (RevenueCat)', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 8),
                  if (!rc.isConfigured)
                    const Card(
                      child: Padding(
                        padding: EdgeInsets.all(16),
                        child: Text(
                          'RevenueCat SDK is installed. Pass REVENUECAT_PUBLIC_API_KEY (or REVENUECAT_IOS_API_KEY / REVENUECAT_ANDROID_API_KEY) via --dart-define to load App Store & Google Play packages.',
                        ),
                      ),
                    )
                  else if (packages.isEmpty)
                    const Card(
                      child: Padding(
                        padding: EdgeInsets.all(16),
                        child: Text('No active RevenueCat offering packages found.'),
                      ),
                    )
                  else
                    for (final pkg in packages)
                      Card(
                        margin: const EdgeInsets.only(bottom: 10),
                        child: ListTile(
                          title: Text(pkg.storeProduct.title, style: const TextStyle(fontWeight: FontWeight.w700)),
                          subtitle: Text('${pkg.storeProduct.priceString} • ${pkg.storeProduct.description}'),
                          trailing: FilledButton(
                            onPressed: _purchasing ? null : () => _purchasePackage(pkg),
                            child: const Text('Subscribe'),
                          ),
                        ),
                      ),
                  const SizedBox(height: 18),
                  const Text('Platform Plans', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 8),
                  if (_plans.isEmpty)
                    const Card(child: Padding(padding: EdgeInsets.all(16), child: Text('No plans configured.')))
                  else
                    for (final raw in _plans)
                      Builder(builder: (context) {
                        final p = raw as Map<String, dynamic>;
                        final currency = p['display_currency'] ?? p['currency'] ?? 'USD';
                        final amount = p['display_price'] ?? p['price_amount'] ?? 0;
                        return Card(
                          margin: const EdgeInsets.only(bottom: 10),
                          child: ListTile(
                            title: Text('${p['name']} (${p['target_type'] ?? 'all'})', style: const TextStyle(fontWeight: FontWeight.w700)),
                            subtitle: Text('$currency $amount / ${p['billing_interval'] ?? 'monthly'}'),
                          ),
                        );
                      }),
                  if (_graduatedProfiles.isNotEmpty) ...[
                    const SizedBox(height: 18),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Expanded(
                          child: Text(
                            'Graduated Verification PINs (e-PIN)',
                            style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
                          ),
                        ),
                        FilledButton.tonal(
                          onPressed: _purchasing
                              ? null
                              : () => _buyVerificationPin(_graduatedProfiles.first['id'].toString()),
                          child: const Text('Buy PIN (5 uses)'),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    if (_pins.isEmpty)
                      const Card(
                        child: Padding(
                          padding: EdgeInsets.all(16),
                          child: Text('No graduated verification PINs purchased yet.'),
                        ),
                      )
                    else
                      for (final raw in _pins)
                        Builder(builder: (context) {
                          final pin = raw as Map<String, dynamic>;
                          final isActive = pin['is_active'] == true;
                          return Card(
                            margin: const EdgeInsets.only(bottom: 8),
                            child: ListTile(
                              title: Text(
                                '${pin['pin_code'] ?? ''}',
                                style: const TextStyle(fontWeight: FontWeight.w700, fontFamily: 'monospace'),
                              ),
                              subtitle: Text(
                                'Uses: ${pin['uses_count'] ?? 0}/${pin['max_uses'] ?? 5} (${pin['remaining_uses'] ?? 0} left) • ${pin['currency'] ?? 'USD'} ${pin['fee_amount'] ?? 0}',
                              ),
                              trailing: StatusBadge(
                                label: isActive ? 'ACTIVE' : 'PENDING',
                                color: isActive ? AppTheme.emerald : AppTheme.amber,
                              ),
                            ),
                          );
                        }),
                  ],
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
                            subtitle: Text('Ref: ${h['provider_reference'] ?? h['reference'] ?? ''}'),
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
