import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'data/services/locator.dart';
import 'l10n/app_localizations.dart';
import 'ui/core/theme/app_theme.dart';
import 'ui/core/widgets/lock_screen.dart';
import 'ui/features/aftercare/views/aftercare_patient_views.dart';
import 'ui/features/aftercare/views/aftercare_staff_views.dart';
import 'ui/features/claims/views/claims_views.dart';
import 'ui/features/eldercare/views/eldercare_views.dart';
import 'ui/features/infection/views/infection_views.dart';
import 'ui/features/physio/views/physio_session_views.dart';
import 'ui/features/physio/views/physio_views.dart';
import 'ui/features/reports/views/reports_staff_views.dart';
import 'ui/features/reports/views/reports_views.dart';
import 'ui/features/scribe/views/scribe_views.dart';
import 'ui/features/shell/views/family_home_view.dart';
import 'ui/features/shell/views/gallery_view.dart';
import 'ui/features/shell/views/settings_view.dart';
import 'ui/features/shell/views/shells.dart';
import 'ui/features/shell/views/sign_in_view.dart';
import 'ui/features/shell/views/staff_views.dart';
import 'ui/features/shell/views/welcome_view.dart';

final rootKey = GlobalKey<NavigatorState>();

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
        StatefulShellBranch(routes: [GoRoute(path: '/reports', builder: (_, s) => MyReportsScreen(forceEmpty: s.uri.queryParameters['state'] == 'empty'))]),
        StatefulShellBranch(routes: [GoRoute(path: '/patient/plan', builder: (_, _) => const RecoveryPlanScreen())]),
        StatefulShellBranch(routes: [GoRoute(path: '/physio/today', builder: (_, _) => const PhysioTodayScreen())]),
        StatefulShellBranch(routes: [GoRoute(path: '/eldercare/home', builder: (_, s) => ElderHomeScreen(state: s.uri.queryParameters['state']))]),
      ],
    ),

    // ---------------------------------------------------------------- shared
    GoRoute(path: '/me/settings', builder: (_, s) => SettingsScreen(forceIos: s.uri.queryParameters['platform'] == 'ios')),
    GoRoute(path: '/me', builder: (_, _) => const MeScreen(standalone: true)),

    // ---------------------------------------------------------------- Lab Reports
    GoRoute(path: '/reports/:reportId', builder: (_, s) => ReportExplainedScreen(reportId: s.pathParameters['reportId']!), routes: [
      GoRoute(path: 'share', builder: (_, s) => ShareScreen(reportId: s.pathParameters['reportId']!)),
      GoRoute(path: 'tests/:testId', builder: (_, s) => TestDetailScreen(reportId: s.pathParameters['reportId']!, testId: s.pathParameters['testId']!), routes: [
        GoRoute(
            path: 'questions',
            builder: (_, s) => QuestionsScreen(
                reportId: s.pathParameters['reportId']!, testId: s.pathParameters['testId']!, labTestId: s.uri.queryParameters['lab_test_id'])),
      ]),
    ]),
    GoRoute(path: '/family', builder: (_, _) => const FamilyMembersScreen()),
    GoRoute(path: '/staff/holds', builder: (_, _) => const HeldListScreen()),
    GoRoute(path: '/staff/holds/:resultId', builder: (_, s) => HeldResultScreen(holdId: s.pathParameters['resultId']!)),

    // ---------------------------------------------------------------- Claims
    GoRoute(path: '/claims/documents', builder: (_, s) => DocumentsScreen(forceEmpty: s.uri.queryParameters['state'] == 'empty')),
    GoRoute(path: '/claims/capture', builder: (_, s) => CaptureScreen(request: s.extra as Map<String, dynamic>?), routes: [
      GoRoute(path: 'review', builder: (_, s) => CaptureReviewScreen(request: s.extra as Map<String, dynamic>?)),
      GoRoute(path: 'unreadable', builder: (_, s) => UnreadableScreen(request: s.extra as Map<String, dynamic>?)),
    ]),
    GoRoute(path: '/claims/patient/:claimId', builder: (_, s) => ClaimProgressScreen(claimId: s.pathParameters['claimId']!)),
    GoRoute(path: '/claims/query-task/:taskId', builder: (_, s) => QueryTaskScreen(taskId: s.pathParameters['taskId']!)),

    // ---------------------------------------------------------------- Aftercare
    GoRoute(path: '/aftercare/callbacks', builder: (_, _) => const CallbacksScreen(), routes: [
      GoRoute(path: ':taskId', builder: (_, s) => CallbackTaskScreen(taskId: s.pathParameters['taskId']!), routes: [
        GoRoute(path: 'outcome', builder: (_, s) => CallbackTaskScreen(taskId: s.pathParameters['taskId']!, openOutcome: true)),
      ]),
    ]),
    GoRoute(
        path: '/patient/checkin/:callId/question/:n',
        builder: (_, s) => CheckinScreen(callId: s.pathParameters['callId']!, n: int.tryParse(s.pathParameters['n']!) ?? 1)),
    GoRoute(path: '/patient/checkin/:callId/done', builder: (_, s) => CheckinDoneScreen(callId: s.pathParameters['callId']!)),
    GoRoute(path: '/patient/missed-call', builder: (_, _) => const MissedCallScreen()),

    // ---------------------------------------------------------------- Scribe
    GoRoute(path: '/scribe/today', builder: (_, _) => const ScribeTodayScreen()),
    GoRoute(path: '/scribe/consult/:visitId/consent', builder: (_, s) => ConsentScreen(visitId: s.pathParameters['visitId']!)),
    GoRoute(path: '/scribe/consult/:visitId/record', builder: (_, s) => RecordingScreen(visitId: s.pathParameters['visitId']!)),
    GoRoute(path: '/scribe/consult/:visitId/offline', builder: (_, s) => ScribeOfflineScreen(visitId: s.pathParameters['visitId']!)),
    GoRoute(path: '/scribe/note/:noteId/check', builder: (_, s) => NoteCheckScreen(noteId: s.pathParameters['noteId']!)),
    GoRoute(path: '/scribe/note/:noteId/medicines', builder: (_, s) => MedicinesCheckScreen(noteId: s.pathParameters['noteId']!)),
    GoRoute(path: '/scribe/note/:noteId/sign', builder: (_, s) => SignScreen(noteId: s.pathParameters['noteId']!)),

    // ---------------------------------------------------------------- Infection Watch
    GoRoute(path: '/infection/alerts', builder: (_, s) => InfectionAlertsScreen(forceEmpty: s.uri.queryParameters['state'] == 'empty')),
    GoRoute(path: '/infection/cluster/:id', builder: (_, s) => ClusterScreen(id: s.pathParameters['id']!), routes: [
      GoRoute(path: 'round', builder: (_, s) => RoundChecklistScreen(id: s.pathParameters['id']!)),
      GoRoute(path: 'decide', builder: (_, s) => ClusterScreen(id: s.pathParameters['id']!, openDecide: true)),
      GoRoute(path: 'notify', builder: (_, s) => NotifyTeamScreen(id: s.pathParameters['id']!)),
    ]),

    // ---------------------------------------------------------------- Physio
    GoRoute(path: '/physio/session/phone-setup', builder: (_, _) => const PhoneSetupScreen()),
    GoRoute(path: '/physio/session/in-view', builder: (_, _) => const InViewScreen()),
    GoRoute(path: '/physio/session/exercise', builder: (_, _) => const ExerciseScreen()),
    GoRoute(path: '/physio/session/rest', builder: (_, _) => const RestScreen()),
    GoRoute(path: '/physio/session/done', builder: (_, _) => const SessionDoneScreen()),
    GoRoute(path: '/physio/session/camera-problem', builder: (_, _) => const CameraProblemScreen()),
    GoRoute(path: '/physio/progress', builder: (_, _) => const PhysioProgressScreen()),
    GoRoute(path: '/physio/messages/latest', builder: (_, _) => const PhysioMessageScreen()),

    // ---------------------------------------------------------------- Elder Care
    GoRoute(path: '/eldercare/alert/:id', builder: (_, s) => FallAlertScreen(id: s.pathParameters['id']!), routes: [
      GoRoute(path: 'timeline', builder: (_, s) => AlertTimelineScreen(id: s.pathParameters['id']!)),
    ]),
    GoRoute(path: '/eldercare/summary/yesterday', builder: (_, _) => const YesterdayScreen()),
    GoRoute(path: '/eldercare/medicines', builder: (_, _) => const ElderMedicinesScreen()),
    GoRoute(path: '/eldercare/contacts', builder: (_, _) => const ElderContactsScreen()),
    GoRoute(path: '/eldercare/sensors', builder: (_, _) => const SensorsScreen()),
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
          theme: buildEhTheme(),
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
