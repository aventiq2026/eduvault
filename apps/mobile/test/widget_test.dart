import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:eduvault_mobile/core/l10n/app_l10n.dart';
import 'package:eduvault_mobile/core/theme/app_theme.dart';
import 'package:eduvault_mobile/main.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const channel = MethodChannel('plugins.it_nomads.com/flutter_secure_storage');
  final Map<String, String> mockStorage = {};

  setUp(() {
    mockStorage.clear();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(channel, (call) async {
      final args = call.arguments as Map<dynamic, dynamic>?;
      final key = args?['key'] as String?;
      switch (call.method) {
        case 'read':
          return key != null ? mockStorage[key] : null;
        case 'write':
          if (key != null && args?['value'] != null) {
            mockStorage[key] = args!['value'] as String;
          }
          return null;
        case 'delete':
          if (key != null) mockStorage.remove(key);
          return null;
        case 'deleteAll':
          mockStorage.clear();
          return null;
        default:
          return null;
      }
    });
  });

  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(channel, null);
  });

  testWidgets('EduVaultApp renders login screen and supports themes and locales', (tester) async {
    final container = ProviderContainer();
    addTearDown(container.dispose);

    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: const EduVaultApp(),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('EDUVAULT'), findsOneWidget);
    expect(find.text('Sign In'), findsOneWidget);
    expect(find.text('Create Account'), findsOneWidget);

    await container.read(themeModeProvider.notifier).setTheme(ThemeMode.dark);
    await tester.pump();
    expect(container.read(themeModeProvider), ThemeMode.dark);

    await container.read(localeProvider.notifier).setLocale('ar');
    await tester.pump();
    expect(container.read(localeProvider), 'ar');
    expect(localeTextDirection('ar'), TextDirection.rtl);
  });
}
