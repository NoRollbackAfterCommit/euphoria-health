import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'data/services/locator.dart';
import 'l10n/app_localizations.dart';
import 'ui/core/theme/app_theme.dart';
import 'ui/core/widgets/deferred_screen.dart';
import 'ui/core/widgets/lock_screen.dart';
import 'ui/features/aftercare/views/aftercare_patient_views.dart' deferred as aftercare_patient;
import 'ui/features/aftercare/views/aftercare_staff_views.dart' deferred as aftercare_staff;
import 'ui/features/claims/views/claims_views.dart' deferred as claims;
import 'ui/features/eldercare/views/eldercare_views.dart' deferred as eldercare;
import 'ui/features/infection/views/infection_views.dart' deferred as infection;
import 'ui/features/physio/views/physio_record_view.dart' deferred as physio_record;
import 'ui/features/physio/views/physio_session_views.dart' deferred as physio_session;
import 'ui/features/physio/views/physio_views.dart' deferred as physio;
import 'ui/features/reports/views/reports_staff_views.dart' deferred as reports_staff;
import 'ui/features/reports/views/reports_views.dart' deferred as reports;
import 'ui/features/scribe/views/scribe_views.dart' deferred as scribe;
import 'ui/features/shell/views/family_home_view.dart';
import 'ui/features/shell/views/gallery_view.dart';
import 'ui/features/shell/views/settings_view.dart';
import 'ui/features/shell/views/shells.dart';
import 'ui/features/shell/views/sign_in_view.dart';
import 'ui/features/shell/views/staff_views.dart';
import 'ui/features/shell/views/welcome_view.dart';

final rootKey = GlobalKey<NavigatorState>();
final _theme = buildEhTheme();

/// Module screens are split out of the first download (web) and loaded on first use.
Widget _lazy(Future<void> Function() load, Widget Function() screen) => DeferredScreen(load: load, screen: screen);

const _open = {'/welcome', '/sign-in', '/gallery'};

final router = GoRouter(
  navigatorKey: rootKey,
  initialLocation: '/welcome',
  refreshListenable: appState,
  redirect: (context, state) {
    final loc = state.matchedLocation;
    final user = appState.user;
    if (user == null) return _open.contains(loc) ? null : '/welcome';
    if (loc == '/welcome' || loc == '/sign-in') return user.isStaff ? '/staff/home' : '/family/home';
    return null;
  },
  routes: [
    GoRoute(path: '/welcome', builder: (_, _) => const WelcomeScreen()),
    GoRoute(path: '/sign-in', builder: (_, s) => SignInScreen(phone: s.uri.queryParameters['phone'])),
    GoRoute(path: '/gallery', builder: (_, _) => const GalleryScreen()),

    // ---------------------------------------------------------------- staff shell
    StatefulShellRoute.indexedStack(
      builder: (_, _, shell) => StaffShell(shell: shell),
      branches: [
        StatefulShellBranch(routes: [GoRoute(path: '/staff/home', builder: (_, _) => const StaffHomeScreen())]),
        StatefulShellBranch(routes: [GoRoute(path: '/staff/work', builder: (_, _) => const StaffWorkScreen())]),
        StatefulShellBranch(routes: [GoRoute(path: '/staff/alerts', builder: (_, _) => const AlertsScreen())]),
        StatefulShellBranch(routes: [GoRoute(path: '/staff/me', builder: (_, _) => const MeScreen())]),
      ],
    ),

    // ---------------------------------------------------------------- patient and family shell
    StatefulShellRoute.indexedStack(
      builder: (_, _, shell) => FamilyShell(shell: shell),
      branches: [
        StatefulShellBranch(routes: [GoRoute(path: '/family/home', builder: (_, _) => const FamilyHomeScreen())]),
        StatefulShellBranch(routes: [GoRoute(path: '/reports', builder: (_, s) => _lazy(reports.loadLibrary, () => reports.MyReportsScreen(forceEmpty: s.uri.queryParameters['state'] == 'empty')))]),
        StatefulShellBranch(routes: [GoRoute(path: '/patient/plan', builder: (_, _) => _lazy(aftercare_patient.loadLibrary, () => aftercare_patient.RecoveryPlanScreen()))]),
        StatefulShellBranch(routes: [GoRoute(path: '/physio/today', builder: (_, _) => _lazy(physio.loadLibrary, () => physio.PhysioTodayScreen()))]),
        StatefulShellBranch(routes: [GoRoute(path: '/eldercare/home', builder: (_, s) => _lazy(eldercare.loadLibrary, () => eldercare.ElderHomeScreen(state: s.uri.queryParameters['state'])))]),
      ],
    ),

    // ---------------------------------------------------------------- shared
    GoRoute(path: '/me/settings', builder: (_, s) => SettingsScreen(forceIos: s.uri.queryParameters['platform'] == 'ios')),
    GoRoute(path: '/me', builder: (_, _) => const MeScreen(standalone: true)),

    // ---------------------------------------------------------------- Lab Reports
    GoRoute(path: '/reports/:reportId', builder: (_, s) => _lazy(reports.loadLibrary, () => reports.ReportExplainedScreen(reportId: s.pathParameters['reportId']!)), routes: [
      GoRoute(path: 'share', builder: (_, s) => _lazy(reports.loadLibrary, () => reports.ShareScreen(reportId: s.pathParameters['reportId']!))),
      GoRoute(path: 'tests/:testId', builder: (_, s) => _lazy(reports.loadLibrary, () => reports.TestDetailScreen(reportId: s.pathParameters['reportId']!, testId: s.pathParameters['testId']!)), routes: [
        GoRoute(
            path: 'questions',
            builder: (_, s) => _lazy(reports.loadLibrary, () => reports.QuestionsScreen(
                reportId: s.pathParameters['reportId']!, testId: s.pathParameters['testId']!, labTestId: s.uri.queryParameters['lab_test_id']))),
      ]),
    ]),
    GoRoute(path: '/family', builder: (_, _) => _lazy(reports.loadLibrary, () => reports.FamilyMembersScreen())),
    GoRoute(path: '/staff/holds', builder: (_, _) => _lazy(reports_staff.loadLibrary, () => reports_staff.HeldListScreen())),
    GoRoute(path: '/staff/holds/:resultId', builder: (_, s) => _lazy(reports_staff.loadLibrary, () => reports_staff.HeldResultScreen(holdId: s.pathParameters['resultId']!))),

    // ---------------------------------------------------------------- Claims
    GoRoute(path: '/claims/documents', builder: (_, s) => _lazy(claims.loadLibrary, () => claims.DocumentsScreen(forceEmpty: s.uri.queryParameters['state'] == 'empty'))),
    GoRoute(path: '/claims/capture', builder: (_, s) => _lazy(claims.loadLibrary, () => claims.CaptureScreen(request: s.extra as Map<String, dynamic>?)), routes: [
      GoRoute(path: 'review', builder: (_, s) => _lazy(claims.loadLibrary, () => claims.CaptureReviewScreen(request: s.extra as Map<String, dynamic>?))),
      GoRoute(path: 'unreadable', builder: (_, s) => _lazy(claims.loadLibrary, () => claims.UnreadableScreen(request: s.extra as Map<String, dynamic>?))),
    ]),
    GoRoute(path: '/claims/patient/:claimId', builder: (_, s) => _lazy(claims.loadLibrary, () => claims.ClaimProgressScreen(claimId: s.pathParameters['claimId']!))),
    GoRoute(path: '/claims/query-task/:taskId', builder: (_, s) => _lazy(claims.loadLibrary, () => claims.QueryTaskScreen(taskId: s.pathParameters['taskId']!))),

    // ---------------------------------------------------------------- Aftercare
    GoRoute(path: '/aftercare/callbacks', builder: (_, _) => _lazy(aftercare_staff.loadLibrary, () => aftercare_staff.CallbacksScreen()), routes: [
      GoRoute(path: ':taskId', builder: (_, s) => _lazy(aftercare_staff.loadLibrary, () => aftercare_staff.CallbackTaskScreen(taskId: s.pathParameters['taskId']!)), routes: [
        GoRoute(path: 'outcome', builder: (_, s) => _lazy(aftercare_staff.loadLibrary, () => aftercare_staff.CallbackTaskScreen(taskId: s.pathParameters['taskId']!, openOutcome: true))),
      ]),
    ]),
    GoRoute(
        path: '/patient/checkin/:callId/question/:n',
        builder: (_, s) => _lazy(aftercare_patient.loadLibrary, () => aftercare_patient.CheckinScreen(callId: s.pathParameters['callId']!, n: int.tryParse(s.pathParameters['n']!) ?? 1))),
    GoRoute(path: '/patient/checkin/:callId/done', builder: (_, s) => _lazy(aftercare_patient.loadLibrary, () => aftercare_patient.CheckinDoneScreen(callId: s.pathParameters['callId']!))),
    GoRoute(path: '/patient/missed-call', builder: (_, _) => _lazy(aftercare_patient.loadLibrary, () => aftercare_patient.MissedCallScreen())),

    // ---------------------------------------------------------------- Scribe
    GoRoute(path: '/scribe/today', builder: (_, _) => _lazy(scribe.loadLibrary, () => scribe.ScribeTodayScreen())),
    GoRoute(path: '/scribe/consult/:visitId/consent', builder: (_, s) => _lazy(scribe.loadLibrary, () => scribe.ConsentScreen(visitId: s.pathParameters['visitId']!))),
    GoRoute(path: '/scribe/consult/:visitId/record', builder: (_, s) => _lazy(scribe.loadLibrary, () => scribe.RecordingScreen(visitId: s.pathParameters['visitId']!))),
    GoRoute(path: '/scribe/consult/:visitId/offline', builder: (_, s) => _lazy(scribe.loadLibrary, () => scribe.ScribeOfflineScreen(visitId: s.pathParameters['visitId']!))),
    GoRoute(path: '/scribe/note/:noteId/check', builder: (_, s) => _lazy(scribe.loadLibrary, () => scribe.NoteCheckScreen(noteId: s.pathParameters['noteId']!))),
    GoRoute(path: '/scribe/note/:noteId/medicines', builder: (_, s) => _lazy(scribe.loadLibrary, () => scribe.MedicinesCheckScreen(noteId: s.pathParameters['noteId']!))),
    GoRoute(path: '/scribe/note/:noteId/sign', builder: (_, s) => _lazy(scribe.loadLibrary, () => scribe.SignScreen(noteId: s.pathParameters['noteId']!))),

    // ---------------------------------------------------------------- Infection Watch
    GoRoute(path: '/infection/alerts', builder: (_, s) => _lazy(infection.loadLibrary, () => infection.InfectionAlertsScreen(forceEmpty: s.uri.queryParameters['state'] == 'empty'))),
    GoRoute(path: '/infection/cluster/:id', builder: (_, s) => _lazy(infection.loadLibrary, () => infection.ClusterScreen(id: s.pathParameters['id']!)), routes: [
      GoRoute(path: 'round', builder: (_, s) => _lazy(infection.loadLibrary, () => infection.RoundChecklistScreen(id: s.pathParameters['id']!))),
      GoRoute(path: 'decide', builder: (_, s) => _lazy(infection.loadLibrary, () => infection.ClusterScreen(id: s.pathParameters['id']!, openDecide: true))),
      GoRoute(path: 'notify', builder: (_, s) => _lazy(infection.loadLibrary, () => infection.NotifyTeamScreen(id: s.pathParameters['id']!))),
    ]),

    // ---------------------------------------------------------------- Physio
    GoRoute(path: '/physio/session/phone-setup', builder: (_, _) => _lazy(physio_session.loadLibrary, () => physio_session.PhoneSetupScreen())),
    GoRoute(path: '/physio/session/in-view', builder: (_, _) => _lazy(physio_session.loadLibrary, () => physio_session.InViewScreen())),
    GoRoute(path: '/physio/session/exercise', builder: (_, _) => _lazy(physio_session.loadLibrary, () => physio_session.ExerciseScreen())),
    GoRoute(path: '/physio/session/rest', builder: (_, _) => _lazy(physio_session.loadLibrary, () => physio_session.RestScreen())),
    GoRoute(
        path: '/physio/session/done',
        builder: (_, st) => _lazy(physio_session.loadLibrary, () => physio_session.SessionDoneScreen(partial: st.uri.queryParameters['partial'] == '1'))),
    GoRoute(path: '/physio/session/camera-problem', builder: (_, _) => _lazy(physio_session.loadLibrary, () => physio_session.CameraProblemScreen())),
    GoRoute(path: '/physio/progress', builder: (_, _) => _lazy(physio.loadLibrary, () => physio.PhysioProgressScreen())),
    GoRoute(path: '/physio/record', builder: (_, _) => _lazy(physio_record.loadLibrary, () => physio_record.RecordExerciseScreen())),
    GoRoute(path: '/physio/messages/latest', builder: (_, _) => _lazy(physio.loadLibrary, () => physio.PhysioMessageScreen())),

    // ---------------------------------------------------------------- Elder Care
    GoRoute(path: '/eldercare/alert/:id', builder: (_, s) => _lazy(eldercare.loadLibrary, () => eldercare.FallAlertScreen(id: s.pathParameters['id']!)), routes: [
      GoRoute(path: 'timeline', builder: (_, s) => _lazy(eldercare.loadLibrary, () => eldercare.AlertTimelineScreen(id: s.pathParameters['id']!))),
    ]),
    GoRoute(path: '/eldercare/summary/yesterday', builder: (_, _) => _lazy(eldercare.loadLibrary, () => eldercare.YesterdayScreen())),
    GoRoute(path: '/eldercare/medicines', builder: (_, _) => _lazy(eldercare.loadLibrary, () => eldercare.ElderMedicinesScreen())),
    GoRoute(path: '/eldercare/contacts', builder: (_, _) => _lazy(eldercare.loadLibrary, () => eldercare.ElderContactsScreen())),
    GoRoute(path: '/eldercare/sensors', builder: (_, _) => _lazy(eldercare.loadLibrary, () => eldercare.SensorsScreen())),
  ],
);

class EuphoriaApp extends StatelessWidget {
  const EuphoriaApp({super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: appState,
        builder: (context, _) => MaterialApp.router(
          title: 'Euphoria Health',
          debugShowCheckedModeBanner: false,
          theme: _theme,
          locale: appState.locale,
          supportedLocales: AppLocalizations.supportedLocales,
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          routerConfig: router,
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(appState.textScale)),
            child: ListenableBuilder(
              listenable: appLock,
              builder: (context, _) => Stack(children: [child!, if (appLock.locked) const LockScreen()]),
            ),
          ),
        ),
      );
}
