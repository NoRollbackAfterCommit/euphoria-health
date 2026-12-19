import 'package:euphoria_health/ui/features/eldercare/views/eldercare_views.dart';
import 'package:euphoria_health/ui/features/infection/views/infection_views.dart';
import 'package:euphoria_health/ui/features/physio/views/physio_views.dart';
import 'package:euphoria_health/ui/features/reports/views/reports_views.dart';
import 'package:euphoria_health/ui/features/scribe/views/scribe_views.dart';
import 'package:euphoria_health/ui/features/shell/views/gallery_view.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  testWidgets('Scribe today lists the morning clinic', (tester) async {
    await pumpScreen(tester, const ScribeTodayScreen());
    expect(find.text('Sharmila Dutta, 38'), findsOneWidget);
    expect(find.text('Start consultation'), findsOneWidget);
  });

  testWidgets('Infection alerts show the Ward 4B cluster', (tester) async {
    await pumpScreen(tester, const InfectionAlertsScreen());
    expect(find.text('Klebsiella pneumoniae'), findsOneWidget);
    expect(find.text('Review'), findsWidgets);
  });

  testWidgets('Infection empty state (A06)', (tester) async {
    await pumpScreen(tester, const InfectionAlertsScreen(forceEmpty: true));
    expect(find.text('Nothing needs you right now'), findsOneWidget);
  });

  testWidgets('Physio today is Bengali first', (tester) async {
    await pumpScreen(tester, const PhysioTodayScreen(), lang: 'bn');
    expect(find.text('আজকের ব্যায়াম'), findsWidgets);
    expect(find.text('বসে হাঁটু সোজা করা'), findsOneWidget);
  });

  testWidgets('Elder care paused state (A07)', (tester) async {
    await pumpScreen(tester, const ElderHomeScreen(state: 'paused'));
    expect(find.text('Monitoring is paused'), findsOneWidget);
  });

  testWidgets('Elder care home today (A01)', (tester) async {
    await pumpScreen(tester, const ElderHomeScreen());
    expect(find.text('All well'), findsOneWidget);
  });

  testWidgets('Lab reports list renders', (tester) async {
    await pumpScreen(tester, const MyReportsScreen());
    expect(find.byType(Scaffold), findsWidgets);
  });

  testWidgets('Gallery indexes all 60 mobile screens', (tester) async {
    expect(screenIndex.length, 60);
  });
}
