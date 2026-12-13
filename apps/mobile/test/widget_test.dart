import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:eduvault_mobile/core/l10n/app_l10n.dart';
import 'package:eduvault_mobile/core/theme/app_theme.dart';
import 'package:eduvault_mobile/main.dart';

void main() {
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
