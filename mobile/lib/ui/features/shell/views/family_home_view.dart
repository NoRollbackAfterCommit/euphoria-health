import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/platform_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

/// A04 Family home: Bengali first. Care alert from home, newest report, today's exercises.
class FamilyHomeScreen extends StatefulWidget {
  const FamilyHomeScreen({super.key, PlatformRepository? repo}) : _repo = repo;
  final PlatformRepository? _repo;
  PlatformRepository get repo => _repo ?? repos.platform;

  @override
  State<FamilyHomeScreen> createState() => _FamilyHomeScreenState();
}

class _FamilyHomeScreenState extends State<FamilyHomeScreen> {
  bool fine = false;
  int person = 0;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: widget.repo.familyHome,
      builder: (context, d, live, reload) {
        final u = appState.user!;
        final linked = (d['linked'] as List).cast<Json>();
        final p = person < linked.length ? linked[person] : d['person'] as Json;
        final alert = d['care_alert'] as Json?;
        final report = d['report'] as Json?;
        final ex = d['exercises'] as Json;
        final done = (ex['done'] as num).toInt(), total = (ex['total'] as num).toInt();
        final isSelf = u.isPatient;
        return ModulePage(
            module: EhModule.platform,
            back: false,
            live: live,
            showLang: true,
            icon: Icons.local_hospital_rounded,
            title: '${context.tr('Namaskar', 'নমস্কার', 'नमस्कार')}, ${u.name.split(' ').first}',
            subtitle: context.tr('Meghna Hospital', 'মেঘনা হাসপাতাল', 'मेघना अस्पताल'),
            gradient: const LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color(0xFF1B34C4), EhColors.cobalt, EhColors.pink]),
            heroBottom: isSelf
                ? null
                : ActionChip(
                    avatar: InitialsAvatar(p['name'].toString().substring(0, 1), color: EhColors.pink, size: 30),
                    label: Text('${p['name']} · ${context.txt(d['relation_label'])}', style: const TextStyle(fontWeight: FontWeight.w700)),
                    backgroundColor: Colors.white,
                    side: BorderSide.none,
                    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 8),
                    onPressed: () => _switchPerson(context, linked)),
            children: [
              if (alert != null && !fine && !isSelf) _careAlert(context, alert, p),
              if (fine && !isSelf)
                EhCard(
                    color: EhColors.goodTint,
                    child: Row(children: [
                      const Icon(Icons.check_circle_rounded, color: EhColors.good, size: 36),
                      const SizedBox(width: 12),
                      Expanded(
                          child: Text(context.tr('All is fine. The care desk knows.', 'সব ঠিক আছে। কেয়ার ডেস্ক জানে।', 'सब ठीक है।'),
                              style: ehHeading(17, color: EhColors.good)))
                    ])),
              if (report != null)
                _bigRow(context,
                    color: EhColors.violet,
                    icon: Icons.science_rounded,
                    chip: StatusChip(context.tr('New report', 'নতুন রিপোর্ট', 'नई रिपोर्ट'), tone: Tone.info, icon: Icons.fiber_new_rounded),
                    title: context.txt(report['title']),
                    sub: context.txt(report['body']),
                    trailing: const Icon(Icons.verified_rounded, color: EhColors.violet, size: 30),
                    onTap: () => context.push('/reports/${report['id'] ?? 'r-dec'}')),
              _bigRow(context,
                  color: EhColors.green,
                  icon: Icons.directions_run_rounded,
                  chip:
                      StatusChip('${context.n(done)}/${context.n(total)} ${context.tr('done', 'হয়েছে', 'हुए')}', tone: done >= total ? Tone.good : Tone.watch),
                  title: context.tr("Today's exercises", 'আজকের ব্যায়াম', 'आज के व्यायाम'),
                  sub: context.tr('About 10 minutes left', 'বাকি প্রায় ১০ মিনিট', 'लगभग 10 मिनट बाकी'),
                  trailing: ProgressRing(
                      value: total == 0 ? 0 : done / total,
                      color: EhColors.green,
                      size: 58,
                      stroke: 7,
                      center: Text('${context.n(done)}/${context.n(total)}', style: ehHeading(15, weight: FontWeight.w700))),
                  onTap: () => context.go('/physio/today')),
              const Center(child: LocalAIBadge()),
              GridView.count(
                  crossAxisCount: 3,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  mainAxisSpacing: 10,
                  crossAxisSpacing: 10,
                  childAspectRatio: 0.95,
                  children: [
                    BigTile(
                        icon: Icons.favorite_rounded,
                        label: context.tr('My plan', 'প্ল্যান', 'योजना'),
                        color: EhColors.pink,
                        onTap: () => context.go('/patient/plan')),
                    BigTile(
                        icon: Icons.mark_chat_unread_rounded,
                        label: context.tr('Check-in', 'খোঁজখবর', 'हालचाल'),
                        color: EhColors.amber,
                        onTap: () => context.push('/patient/checkin/call-1/question/1')),
                    BigTile(
                        icon: Icons.elderly_rounded,
                        label: context.tr('Home care', 'বাড়ির খবর', 'घर की खबर'),
                        color: EhColors.sky,
                        onTap: () => context.go('/eldercare/home')),
                    BigTile(
                        icon: Icons.science_rounded,
                        label: context.tr('Reports', 'রিপোর্ট', 'रिपोर्ट'),
                        color: EhColors.violet,
                        onTap: () => context.go('/reports')),
                    BigTile(
                        icon: Icons.family_restroom_rounded,
                        label: context.tr('Family', 'পরিবার', 'परिवार'),
                        color: EhColors.teal,
                        onTap: () => context.push('/family')),
                    BigTile(icon: Icons.person_rounded, label: context.tr('Me', 'আমি', 'मैं'), color: EhColors.cobalt, onTap: () => context.push('/me'))
                  ])
            ]);
      });

  Widget _careAlert(BuildContext context, Json alert, Json p) => Container(
      decoration:
          BoxDecoration(color: EhColors.watchTint, borderRadius: BorderRadius.circular(22), border: Border.all(color: const Color(0xFFF5C451), width: 1.6)),
      padding: const EdgeInsets.all(16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const IconTile(Icons.sensors_rounded, color: EhColors.amber, size: 48),
          const SizedBox(width: 12),
          Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              StatusChip(context.tr('Watch', 'দেখে নিন', 'ध्यान दें'), tone: Tone.watch),
              const Spacer(),
              Text(context.txt(alert['time']), style: const TextStyle(color: EhColors.watch, fontWeight: FontWeight.w700))
            ]),
            const SizedBox(height: 4),
            Text(context.tr("News from Dadu's home", 'দাদুর বাড়ির খবর', 'दादू के घर की खबर'),
                style: const TextStyle(color: EhColors.watch, fontWeight: FontWeight.w600))
          ]))
        ]),
        const SizedBox(height: 10),
        Text(context.txt(alert['title']), style: ehHeading(20)),
        Text(context.txt(alert['body']), style: const TextStyle(fontSize: 15, color: EhColors.text2)),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(
              child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: EhColors.green),
                  onPressed: () => context.push('/eldercare/home'),
                  icon: const Icon(Icons.home_rounded),
                  label: Text(context.tr("Dadu's home", 'দাদুর বাড়ি', 'दादू का घर')))),
          const SizedBox(width: 10),
          Expanded(
              child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(backgroundColor: Colors.white),
                  onPressed: () async {
                    setState(() => fine = true);
                    final ok = await widget.repo.allFine('${p['id']}', alert['id'] as String?);
                    if (context.mounted) actionResult(context, ok, context.tr('Marked all fine', 'সব ঠিক আছে জানানো হল', 'सब ठीक बताया'));
                  },
                  icon: const Icon(Icons.thumb_up_alt_rounded),
                  label: Text(context.tr('All fine', 'সব ঠিক', 'सब ठीक'))))
        ])
      ]));

  Widget _bigRow(BuildContext context,
          {required Color color,
          required IconData icon,
          required Widget chip,
          required String title,
          required String sub,
          required Widget trailing,
          VoidCallback? onTap}) =>
      EhCard(
          onTap: onTap,
          strip: color,
          child: Row(children: [
            IconTile(icon, color: color, size: 52),
            const SizedBox(width: 12),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              chip,
              const SizedBox(height: 4),
              Text(title, style: ehHeading(18)),
              Text(sub, style: const TextStyle(fontSize: 14.5, color: EhColors.text2))
            ])),
            trailing
          ]));

  void _switchPerson(BuildContext context, List<Json> linked) => showEhSheet(
      context,
      Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(context.tr('Whose news?', 'কার খবর দেখবেন?', 'किसकी खबर?'), style: ehHeading(21)),
            const SizedBox(height: 10),
            for (var i = 0; i < linked.length; i++)
              Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: ListTile(
                      minTileHeight: 64,
                      shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(16), side: BorderSide(color: i == person ? EhColors.pink : EhColors.line, width: 1.6)),
                      leading: InitialsAvatar(linked[i]['name'].toString().substring(0, 1), color: [EhColors.pink, EhColors.sky, EhColors.green][i % 3]),
                      title: Text('${linked[i]['name']}', style: ehHeading(17)),
                      trailing: i == person ? const Icon(Icons.check_circle_rounded, color: EhColors.pink) : null,
                      onTap: () {
                        setState(() => person = i);
                        Navigator.pop(context);
                      }))
          ])));
}
