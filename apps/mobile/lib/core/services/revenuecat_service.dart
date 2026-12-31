import 'dart:io' show Platform;
import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:purchases_flutter/purchases_flutter.dart';
import '../network/api_client.dart';

const String _rcPublicKey = String.fromEnvironment('REVENUECAT_PUBLIC_API_KEY');
const String _rcAppleKey = String.fromEnvironment('REVENUECAT_IOS_API_KEY');
const String _rcGoogleKey = String.fromEnvironment(
  'REVENUECAT_ANDROID_API_KEY',
  defaultValue: 'goog_xTZSJMHPFGkUjcAsjqHhQaNGmGJ',
);

final revenueCatServiceProvider = Provider<RevenueCatService>((ref) {
  return RevenueCatService(ref.read(dioProvider));
});

class RevenueCatService {
  final Dio _dio;
  bool _configured = false;

  RevenueCatService(this._dio);

  String get _resolvedApiKey {
    if (!kIsWeb) {
      if (Platform.isIOS && _rcAppleKey.isNotEmpty) return _rcAppleKey;
      if (Platform.isAndroid && _rcGoogleKey.isNotEmpty) return _rcGoogleKey;
    }
    if (_rcPublicKey.isNotEmpty) return _rcPublicKey;
    return kDebugMode ? 'test_AJPLGcBOLXsJyiLNkkNrGuyGFuL' : '';
  }

  bool get isConfigured => _resolvedApiKey.isNotEmpty;

  Future<bool> ensureConfigured({String? appUserId}) async {
    if (kIsWeb || _resolvedApiKey.isEmpty) return false;
    if (!_configured) {
      await Purchases.setLogLevel(kDebugMode ? LogLevel.debug : LogLevel.info);
      final config = PurchasesConfiguration(_resolvedApiKey)..appUserID = appUserId;
      await Purchases.configure(config);
      _configured = true;
    } else if (appUserId != null && appUserId.isNotEmpty) {
      await Purchases.logIn(appUserId);
    }
    return true;
  }

  Future<Offerings?> getOfferings({String? appUserId}) async {
    final ok = await ensureConfigured(appUserId: appUserId);
    if (!ok) return null;
    return Purchases.getOfferings();
  }

  Future<CustomerInfo?> getCustomerInfo({String? appUserId}) async {
    final ok = await ensureConfigured(appUserId: appUserId);
    if (!ok) return null;
    return Purchases.getCustomerInfo();
  }

  Future<CustomerInfo> purchasePackage(Package package, {String? appUserId}) async {
    final ok = await ensureConfigured(appUserId: appUserId);
    if (!ok) {
      throw StateError('RevenueCat API key is not configured for this build.');
    }
    final result = await Purchases.purchase(PurchaseParams.package(package));
    await syncWithBackend();
    return result.customerInfo;
  }

  Future<CustomerInfo> restorePurchases({String? appUserId}) async {
    final ok = await ensureConfigured(appUserId: appUserId);
    if (!ok) {
      throw StateError('RevenueCat API key is not configured for this build.');
    }
    final info = await Purchases.restorePurchases();
    await syncWithBackend();
    return info;
  }

  Future<void> syncWithBackend() async {
    try {
      await _dio.post('/billing/revenuecat/sync');
    } catch (_) {
      // Webhook will also settle entitlements asynchronously.
    }
  }

  Future<void> logOut() async {
    if (_configured) {
      await Purchases.logOut();
    }
  }
}
