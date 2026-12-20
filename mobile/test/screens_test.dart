import 'package:euphoria_health/data/services/locator.dart';
import 'package:euphoria_health/ui/core/widgets/eh_widgets.dart';
import 'package:euphoria_health/ui/core/widgets/exercise_figure.dart';
import 'package:euphoria_health/ui/features/eldercare/views/eldercare_views.dart';
import 'package:euphoria_health/ui/features/infection/views/infection_views.dart';
import 'package:euphoria_health/ui/features/physio/views/physio_record_view.dart';
import 'package:euphoria_health/ui/features/physio/views/physio_session_views.dart';
import 'package:euphoria_health/ui/features/physio/views/physio_views.dart';
import 'package:euphoria_health/ui/features/reports/views/reports_views.dart';
import 'package:euphoria_health/ui/features/scribe/views/scribe_views.dart';
import 'package:euphoria_health/ui/features/shell/views/gallery_view.dart';
import 'package:euphoria_health/ui/features/shell/views/staff_views.dart';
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
    expect(find.text('বসে হাঁটু ভাঁজ'), findsOneWidget);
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

  testWidgets('Physio in view (A03) and exercise (A04) run on simulated landmarks', (tester) async {
    await pumpScreen(tester, const InViewScreen());
    expect(find.text('Whole body in view'), findsOneWidget);
    await pumpScreen(tester, const ExerciseScreen());
    for (var i = 0; i < 60; i++) {
      await tester.pump(const Duration(milliseconds: 100)); // 6 s ≈ 2.5 simulated reps
    }
    expect(find.text('2'), findsOneWidget, reason: 'two reps counted from the moving joint');
    await tester.pumpWidget(const SizedBox()); // stop the camera stand-in
  });

  testWidgets('Physio phone set-up (A02) shows the exercise moving before the session', (tester) async {
    await pumpScreen(tester, const PhoneSetupScreen());
    expect(find.text('Watch how to do it'), findsOneWidget);
    expect(find.byType(ExerciseFigure), findsOneWidget);
    expect(tester.hasRunningAnimations, isTrue);
    expect(find.text('Share the moving picture'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('Physio: a physiotherapist records a new exercise (stick figure only) and saves a draft', (tester) async {
    await pumpScreen(tester, const RecordExerciseScreen());
    expect(find.text('Record (3–15 s)'), findsOneWidget);
    await tester.tap(find.text('Record (3–15 s)'));
    for (var i = 0; i < 35; i++) {
      await tester.pump(const Duration(milliseconds: 100)); // 3 s count-down
    }
    for (var i = 0; i < 65; i++) {
      await tester.pump(const Duration(milliseconds: 100)); // 6.5 s of simulated knee bends
    }
    await tester.tap(find.text('Stop'));
    await tester.pump();
    expect(find.text('Check the recording'), findsOneWidget);
    expect(find.byType(ExerciseFigure), findsOneWidget);
    await tester.enterText(find.widgetWithText(TextField, 'English *'), 'Seated knee swing');
    await tester.pump();
    await tester.scrollUntilVisible(find.text('Highest °'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.text('Suggested: knee'), findsOneWidget);
    final hi = tester.widget<TextField>(find.widgetWithText(TextField, 'Highest °'));
    expect(int.parse(hi.controller!.text), inInclusiveRange(80, 95), reason: 'filled from the recorded knee angles');
    await tester.ensureVisible(find.text('Save draft'));
    await tester.tap(find.text('Save draft'));
    for (var i = 0; i < 5; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
    expect(find.text('Saved on this phone'), findsOneWidget, reason: 'offline in tests: it waits in the outbox');
    await tester.pumpWidget(const SizedBox());
    await appState.outbox.clear(); // leave the shared outbox as the other tests expect it
  });

  testWidgets('Scribe recording shows what the phone heard', (tester) async {
    await pumpScreen(tester, const RecordingScreen(visitId: 'v-1'));
    expect(find.textContaining('মাথা ধরছে'), findsOneWidget);
    expect(find.text('Bengali'), findsWidgets);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('Scribe speaker toggle: tap anywhere on it, the next segment is the patient\'s', (tester) async {
    await pumpScreen(tester, const RecordingScreen(visitId: 'v-1'));
    expect(find.widgetWithText(ColorChip, 'Doctor'), findsOneWidget, reason: 'Doctor by default');
    await tester.tap(find.byType(SpeakerToggle)); // the centre, on the Doctor half: still flips
    await tester.pump(const Duration(seconds: 6)); // the next sample line is heard
    expect(find.widgetWithText(ColorChip, 'Patient'), findsOneWidget);
    await tester.tap(find.text('Patient').first);
    await tester.pump(const Duration(seconds: 6));
    expect(find.widgetWithText(ColorChip, 'Doctor'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('Outbox card: items from before the update, discard after confirming', (tester) async {
    await localStore.addOutbox(module: 'claims', method: 'POST', path: '/claims/x', body: const {}, label: 'Old claim photo');
    await appState.outbox.setUser('u1');
    await pumpScreen(tester, const Scaffold(body: OutboxCard()));
    expect(find.text('From before the update: 1'), findsOneWidget);
    expect(find.text('Old claim photo'), findsOneWidget);
    await tester.tap(find.byTooltip('Discard'));
    await tester.pump();
    await tester.tap(find.widgetWithText(FilledButton, 'Discard'));
    await tester.pump();
    expect(find.text('Old claim photo'), findsNothing);
    expect(await localStore.outbox(), isEmpty);
    await appState.outbox.setUser(null);
  });

  testWidgets('Gallery indexes all 60 mobile screens', (tester) async {
    expect(screenIndex.length, 60);
  });
}
