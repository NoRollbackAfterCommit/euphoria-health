import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/services/locator.dart';
import '../../../../domain/models/user.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

/// Every app screen from the screen list, with its route. Handy for demos and review.
const screenIndex = <(EhModule, String, String, String)>[
  (EhModule.platform, 'A01', 'Staff home', '/staff/home'),
  (EhModule.platform, 'A02', 'Welcome and language', '/welcome'),
  (EhModule.platform, 'A03', 'Sign in with phone', '/sign-in'),
  (EhModule.platform, 'A04', 'Family home', '/family/home'),
  (EhModule.platform, 'A05', 'Alerts', '/staff/alerts'),
  (EhModule.platform, 'A06', 'Settings on Android', '/me/settings'),
  (EhModule.platform, 'A07', 'Settings on iOS', '/me/settings?platform=ios'),
  (EhModule.reports, 'A01', 'My reports', '/reports'),
  (EhModule.reports, 'A02', 'Report explained', '/reports/r-dec'),
  (EhModule.reports, 'A03', 'One test in detail', '/reports/r-dec/tests/hb'),
  (EhModule.reports, 'A04', 'Questions and answers', '/reports/r-dec/tests/hb/questions'),
  (EhModule.reports, 'A05', 'Family members', '/family'),
  (EhModule.reports, 'A06', 'Share with my doctor', '/reports/r-dec/share'),
  (EhModule.reports, 'A07', 'Release a held result', '/staff/holds/demo-hold-1'),
  (EhModule.reports, 'A08', 'No reports yet', '/reports?state=empty'),
  (EhModule.claims, 'A01', 'Documents to photograph', '/claims/documents'),
  (EhModule.claims, 'A02', 'Take the photo', '/claims/capture'),
  (EhModule.claims, 'A03', 'Check the photo', '/claims/capture/review'),
  (EhModule.claims, 'A04', 'Claim progress', '/claims/patient/claim-14'),
  (EhModule.claims, 'A05', 'A query needs one document', '/claims/query-task/q-7'),
  (EhModule.claims, 'A06', 'Nothing to photograph', '/claims/documents?state=empty'),
  (EhModule.claims, 'A07', 'Photo could not be read', '/claims/capture/unreadable'),
  (EhModule.aftercare, 'A01', 'Callbacks', '/aftercare/callbacks'),
  (EhModule.aftercare, 'A02', 'Listen and call back', '/aftercare/callbacks/rahim'),
  (EhModule.aftercare, 'A03', 'Record the outcome', '/aftercare/callbacks/rahim/outcome'),
  (EhModule.aftercare, 'A04', "Today's check-in", '/patient/checkin/call-1/question/2'),
  (EhModule.aftercare, 'A05', 'My recovery plan', '/patient/plan'),
  (EhModule.aftercare, 'A06', 'You missed our call', '/patient/missed-call'),
  (EhModule.aftercare, 'A07', 'All answers received', '/patient/checkin/call-1/done'),
  (EhModule.scribe, 'A01', 'Today', '/scribe/today'),
  (EhModule.scribe, 'A02', 'Ask for consent', '/scribe/consult/v-sharmila/consent'),
  (EhModule.scribe, 'A03', 'Recording', '/scribe/consult/v-sharmila/record'),
  (EhModule.scribe, 'A04', 'Check the note', '/scribe/note/n-priya/check'),
  (EhModule.scribe, 'A05', 'Check medicines', '/scribe/note/n-priya/medicines'),
  (EhModule.scribe, 'A06', 'Sign and share', '/scribe/note/n-priya/sign'),
  (EhModule.scribe, 'A07', 'Cannot reach the clinic server', '/scribe/consult/v-sharmila/offline'),
  (EhModule.infection, 'A01', 'Alerts', '/infection/alerts'),
  (EhModule.infection, 'A02', 'Cluster summary', '/infection/cluster/cl-4b'),
  (EhModule.infection, 'A03', 'Ward round checklist', '/infection/cluster/cl-4b/round'),
  (EhModule.infection, 'A04', 'Confirm or dismiss', '/infection/cluster/cl-4b/decide'),
  (EhModule.infection, 'A05', 'Tell the team', '/infection/cluster/cl-4b/notify'),
  (EhModule.infection, 'A06', 'No alerts today', '/infection/alerts?state=empty'),
  (EhModule.physio, 'A01', "Today's exercises", '/physio/today'),
  (EhModule.physio, 'A02', 'Set up your phone', '/physio/session/phone-setup'),
  (EhModule.physio, 'A03', 'Check you are in view', '/physio/session/in-view'),
  (EhModule.physio, 'A04', 'Exercise in progress', '/physio/session/exercise'),
  (EhModule.physio, 'A05', 'Rest', '/physio/session/rest'),
  (EhModule.physio, 'A06', 'Session done', '/physio/session/done'),
  (EhModule.physio, 'A07', 'My progress', '/physio/progress'),
  (EhModule.physio, 'A08', 'Message from your physio', '/physio/messages/latest'),
  (EhModule.physio, 'A09', 'Camera cannot see you', '/physio/session/camera-problem'),
  (EhModule.eldercare, 'A01', 'Home today', '/eldercare/home'),
  (EhModule.eldercare, 'A02', 'Possible fall', '/eldercare/alert/al-1'),
  (EhModule.eldercare, 'A03', 'Alert timeline', '/eldercare/alert/al-1/timeline'),
  (EhModule.eldercare, 'A04', "Yesterday's summary", '/eldercare/summary/yesterday'),
  (EhModule.eldercare, 'A05', 'Medicine reminders', '/eldercare/medicines'),
  (EhModule.eldercare, 'A06', 'People to alert', '/eldercare/contacts'),
  (EhModule.eldercare, 'A07', 'Monitoring is paused', '/eldercare/home?state=paused'),
  (EhModule.eldercare, 'A08', 'Sensors', '/eldercare/sensors'),
  (EhModule.eldercare, 'A09', 'The home is offline', '/eldercare/home?state=offline')
];

class GalleryScreen extends StatelessWidget {
  const GalleryScreen({super.key});

  bool _shellRoute(String r) => const ['/staff/home', '/staff/alerts', '/family/home', '/reports', '/patient/plan', '/physio/today', '/eldercare/home']
      .any((p) => r == p || r.startsWith('$p?'));

  @override
  Widget build(BuildContext context) => ListenableBuilder(
      listenable: appState,
      builder: (context, _) => ModulePage(
              module: EhModule.platform,
              back: context.canPop(),
              icon: Icons.apps_rounded,
              title: context.tr('All app screens', 'সব স্ক্রিন', 'सभी स्क्रीन'),
              subtitle: context.tr('60 screens, 8 areas', '৬০টি স্ক্রিন, ৮টি বিভাগ', '60 स्क्रीन, 8 हिस्से'),
              gradient: const LinearGradient(colors: [EhColors.cobalt, EhColors.violet, EhColors.pink, EhColors.amber]),
              showLang: true,
              children: [
                if (appState.user == null)
                  EhCard(
                      color: EhColors.watchTint,
                      child: Row(children: [
                        const Icon(Icons.lock_open_rounded, color: EhColors.watch),
                        const SizedBox(width: 10),
                        Expanded(child: Text(context.tr('Sign in first to open a screen.', 'আগে ঢুকুন।', 'पहले साइन इन करें।'))),
                        FilledButton(
                            style: FilledButton.styleFrom(minimumSize: const Size(64, 44)),
                            onPressed: () => appState.signInAs(personas.firstWhere((p) => p.phone == '9000000000')),
                            child: const Text('Admin'))
                      ])),
                for (final m in EhModule.values)
                  if (screenIndex.any((s) => s.$1 == m))
                    EhCard(
                        strip: m.color,
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Row(children: [
                            IconTile(m.icon, color: m.color, size: 40),
                            const SizedBox(width: 10),
                            Text(m == EhModule.platform ? 'Platform shell' : m.en, style: ehHeading(18)),
                            const Spacer(),
                            ColorChip('${screenIndex.where((s) => s.$1 == m).length}', color: m.color)
                          ]),
                          const SizedBox(height: 10),
                          Wrap(spacing: 8, runSpacing: 8, children: [
                            for (final s in screenIndex.where((s) => s.$1 == m))
                              ActionChip(
                                  avatar: CircleAvatar(
                                      backgroundColor: m.color,
                                      child: Text(s.$2.substring(1), style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w800))),
                                  label: Text(s.$3),
                                  onPressed: appState.user == null && s.$4 != '/welcome' && !s.$4.startsWith('/sign-in')
                                      ? null
                                      : () => _shellRoute(s.$4) || s.$4 == '/welcome' ? context.go(s.$4) : context.push(s.$4))
                          ])
                        ]))
              ]));
}
