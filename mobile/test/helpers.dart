import 'package:euphoria_health/l10n/app_localizations.dart';
import 'package:euphoria_health/ui/core/theme/app_theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Wraps a screen the way the app does, at a phone size.
Future<void> pumpScreen(WidgetTester tester, Widget screen, {String lang = 'en'}) async {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MaterialApp(
    theme: buildEhTheme(),
    locale: Locale(lang),
    localizationsDelegates: AppLocalizations.localizationsDelegates,
    supportedLocales: AppLocalizations.supportedLocales,
    home: screen,
  ));
  // Loaders resolve demo data on the next microtask; animations never settle, so pump a few frames.
  for (var i = 0; i < 5; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
}
