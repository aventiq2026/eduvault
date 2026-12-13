import 'dart:convert';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

const String apiBaseUrl = String.fromEnvironment(
  'EDUVAULT_API_URL',
  defaultValue: 'http://10.0.2.2:8000/api/v1',
);

final secureStorageProvider = Provider<FlutterSecureStorage>(
  (ref) => const FlutterSecureStorage(),
);

final currentUserProvider = StateProvider<Map<String, dynamic>?>((ref) => null);

String extractApiError(Object error, [String fallback = 'Request failed. Please try again.']) {
  if (error is DioException) {
    final data = error.response?.data;
    if (data is Map && data['detail'] != null) {
      return data['detail'].toString();
    }
    if (error.type == DioExceptionType.connectionTimeout ||
        error.type == DioExceptionType.connectionError) {
      return 'Unable to reach EDUVAULT server. Check your connection.';
    }
  }
  return fallback;
}

class EncryptedOfflineCache {
  final FlutterSecureStorage _storage;
  const EncryptedOfflineCache(this._storage);

  static const _profilesKey = 'eduvault_cached_student_profiles';
  static const _userKey = 'eduvault_cached_user';
  static const _offlineTranscriptsKey = 'eduvault_offline_transcripts';

  Future<void> saveUser(Map<String, dynamic> user) async {
    await _storage.write(key: _userKey, value: jsonEncode(user));
  }

  Future<Map<String, dynamic>?> readUser() async {
    final raw = await _storage.read(key: _userKey);
    if (raw == null || raw.isEmpty) return null;
    return jsonDecode(raw) as Map<String, dynamic>;
  }

  Future<void> saveProfiles(List<dynamic> profiles) async {
    await _storage.write(key: _profilesKey, value: jsonEncode(profiles));
  }

  Future<List<dynamic>> readProfiles() async {
    final raw = await _storage.read(key: _profilesKey);
    if (raw == null || raw.isEmpty) return [];
    return jsonDecode(raw) as List<dynamic>;
  }

  Future<void> saveOfflineTranscriptMeta(Map<String, dynamic> meta) async {
    final existing = await readOfflineTranscripts();
    existing.removeWhere((e) => e['id'] == meta['id']);
    existing.insert(0, meta);
    await _storage.write(key: _offlineTranscriptsKey, value: jsonEncode(existing));
  }

  Future<List<Map<String, dynamic>>> readOfflineTranscripts() async {
    final raw = await _storage.read(key: _offlineTranscriptsKey);
    if (raw == null || raw.isEmpty) return [];
    return (jsonDecode(raw) as List<dynamic>).cast<Map<String, dynamic>>();
  }

  Future<void> wipeAllOnLogout() async {
    await _storage.deleteAll();
  }
}

final offlineCacheProvider = Provider<EncryptedOfflineCache>(
  (ref) => EncryptedOfflineCache(ref.read(secureStorageProvider)),
);

final dioProvider = Provider<Dio>((ref) {
  final storage = ref.read(secureStorageProvider);
  final dio = Dio(
    BaseOptions(
      baseUrl: apiBaseUrl,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 25),
    ),
  );

  dio.interceptors.add(
    InterceptorsWrapper(
      onRequest: (options, handler) async {
        final token = await storage.read(key: 'eduvault_access_token');
        if (token != null && token.isNotEmpty) {
          options.headers['Authorization'] = 'Bearer $token';
        }
        return handler.next(options);
      },
      onError: (err, handler) async {
        if (err.response?.statusCode == 401 &&
            !err.requestOptions.path.contains('/auth/refresh') &&
            !err.requestOptions.path.contains('/auth/login')) {
          final refresh = await storage.read(key: 'eduvault_refresh_token');
          if (refresh != null && refresh.isNotEmpty) {
            try {
              final r = await Dio(BaseOptions(baseUrl: apiBaseUrl)).post(
                '/auth/refresh',
                data: {'refresh_token': refresh},
              );
              final newAccess = r.data['access_token'] as String;
              final newRefresh = r.data['refresh_token'] as String;
              await storage.write(key: 'eduvault_access_token', value: newAccess);
              await storage.write(key: 'eduvault_refresh_token', value: newRefresh);
              err.requestOptions.headers['Authorization'] = 'Bearer $newAccess';
              final clone = await dio.fetch(err.requestOptions);
              return handler.resolve(clone);
            } catch (_) {
              await storage.deleteAll();
            }
          }
        }
        return handler.next(err);
      },
    ),
  );
  return dio;
});
