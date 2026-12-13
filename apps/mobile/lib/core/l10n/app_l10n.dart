import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../network/api_client.dart';

class LocaleNotifier extends StateNotifier<String> {
  final Ref _ref;
  static const _key = 'eduvault_locale';

  LocaleNotifier(this._ref) : super('en') {
    _load();
  }

  Future<void> _load() async {
    final saved = await _ref.read(secureStorageProvider).read(key: _key);
    if (saved != null && _translations.containsKey(saved)) {
      state = saved;
    }
  }

  Future<void> setLocale(String code) async {
    if (!_translations.containsKey(code)) return;
    state = code;
    await _ref.read(secureStorageProvider).write(key: _key, value: code);
  }
}

final localeProvider = StateNotifierProvider<LocaleNotifier, String>(
  (ref) => LocaleNotifier(ref),
);

TextDirection localeTextDirection(String code) =>
    code == 'ar' ? TextDirection.rtl : TextDirection.ltr;

String tr(WidgetRef ref, String key) {
  final lang = ref.watch(localeProvider);
  return _translations[lang]?[key] ?? _translations['en']?[key] ?? key;
}

const Map<String, Map<String, String>> _translations = {
  'en': {
    'app_name': 'EDUVAULT',
    'tagline': 'Your Academic Records. Securely Stored. Accessible Anywhere.',
    'nav_home': 'Overview',
    'nav_transcripts': 'Transcripts',
    'nav_guardian': 'Wards',
    'nav_verify': 'Verify',
    'nav_alerts': 'Alerts',
    'nav_settings': 'Settings',
    'sign_in': 'Sign In',
    'register': 'Create Account',
    'sign_out': 'Sign Out',
  },
  'fr': {
    'app_name': 'EDUVAULT',
    'tagline': 'Vos dossiers académiques. Stockés en sécurité. Accessibles partout.',
    'nav_home': 'Aperçu',
    'nav_transcripts': 'Relevés',
    'nav_guardian': 'Élèves',
    'nav_verify': 'Vérifier',
    'nav_alerts': 'Alertes',
    'nav_settings': 'Paramètres',
    'sign_in': 'Connexion',
    'register': 'Créer un compte',
    'sign_out': 'Déconnexion',
  },
  'es': {
    'app_name': 'EDUVAULT',
    'tagline': 'Tus expedientes académicos. Seguros. Accesibles en cualquier lugar.',
    'nav_home': 'Resumen',
    'nav_transcripts': 'Certificados',
    'nav_guardian': 'Tutelados',
    'nav_verify': 'Verificar',
    'nav_alerts': 'Alertas',
    'nav_settings': 'Ajustes',
    'sign_in': 'Iniciar sesión',
    'register': 'Crear cuenta',
    'sign_out': 'Cerrar sesión',
  },
  'ar': {
    'app_name': 'EDUVAULT',
    'tagline': 'سجلاتك الأكاديمية. محفوظة بأمان. متاحة في أي مكان.',
    'nav_home': 'نظرة عامة',
    'nav_transcripts': 'السجلات',
    'nav_guardian': 'الطلاب',
    'nav_verify': 'تحقق',
    'nav_alerts': 'التنبيهات',
    'nav_settings': 'الإعدادات',
    'sign_in': 'تسجيل الدخول',
    'register': 'إنشاء حساب',
    'sign_out': 'تسجيل الخروج',
  },
};
