import 'dart:async';

import 'package:fl_chart/fl_chart.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/physio_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';
import 'physio_figure.dart';

const _m = EhModule.physio;

const exerciseColors = [EhColors.sky, EhColors.violet, EhColors.amber, EhColors.pink, EhColors.teal];
const exerciseIcons = [
  Icons.directions_walk_rounded,
  Icons.airline_seat_legroom_extra_rounded,
  Icons.accessibility_new_rounded,
  Icons.sports_gymnastics_rounded
];

String patientFirstName() {
  final n = appState.user?.name ?? 'Mitali Das';
  return n;
}

// ============================================================================ A01 today's exercises
class PhysioTodayScreen extends StatelessWidget {
  const PhysioTodayScreen({super.key, this.repo});
  final PhysioRepository? repo;

  @override
  Widget build(BuildContext context) {
    final r = repo ?? repos.physio;
    return Loader<Json>(
        load: r.today,
        builder: (context, d, live, reload) {
          final ex = (d['exercises'] as List).cast<PhysioExercise>();
          final done = ex.where((e) => e.done).length;
          final msg = d['message'] as Json?;
          final minutes = ex.fold<int>(0, (a, e) => a + (e.sets * e.reps * 3 / 60).ceil() + 1);
          return ModulePage(
              module: _m,
              live: live,
              showLang: true,
              back: false,
              icon: Icons.self_improvement_rounded,
              title: context.tr("Today's exercises", 'আজকের ব্যায়াম', 'आज के व्यायाम'),
              subtitle: '${context.tr('Hello', 'নমস্কার', 'नमस्ते')}, ${patientFirstName()}',
              onRefresh: () async => reload(),
              heroBottom: Row(children: [
                ProgressRing(
                    value: ex.isEmpty ? 0 : done / ex.length,
                    color: EhColors.cobalt,
                    size: 62,
                    center: Text('${context.n(done)}/${context.n(ex.length)}', style: ehHeading(16))),
                const SizedBox(width: 12),
                Expanded(
                    child: Text(
                        context.tr('${ex.length} exercises, about $minutes minutes',
                            '${context.n(ex.length)}টি ব্যায়াম, প্রায় ${context.n(minutes)} মিনিট লাগবে', '${ex.length} व्यायाम, लगभग $minutes मिनट'),
                        style: const TextStyle(color: EhColors.midnight, fontWeight: FontWeight.w700, fontSize: 16)))
              ]),
              bottom: Column(mainAxisSize: MainAxisSize.min, children: [
                FilledButton.icon(
                    style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(58)),
                    onPressed: ex.isEmpty
                        ? null
                        : () async {
                            await r.startSession(ex, live: live);
                            if (context.mounted) unawaited(context.push('/physio/session/phone-setup'));
                          },
                    icon: const Icon(Icons.play_arrow_rounded, size: 30),
                    label: Text(context.tr('Start', 'শুরু করুন', 'शुरू करें'), style: const TextStyle(fontSize: 18))),
                const SizedBox(height: 8),
                LocalAIBadge(
                    text:
                        context.tr('Runs on this phone. No video is stored.', 'এই ফোনেই চলে। ভিডিও জমা হয় না।', 'इसी फ़ोन पर चलता है। वीडियो सेव नहीं होता।'))
              ]),
              children: [
                if (!live)
                  EhCard(
                      color: EhColors.watchTint,
                      child: Row(children: [
                        const Icon(Icons.info_outline_rounded, color: EhColors.amber),
                        const SizedBox(width: 10),
                        Expanded(
                            child: Text(
                                context.tr(
                                    'Practice routine: this account has no exercise plan from the hospital, so results are not sent. Sign in as the patient to record sessions.',
                                    'অনুশীলনের রুটিন: এই অ্যাকাউন্টে হাসপাতালের ব্যায়াম পরিকল্পনা নেই, তাই ফল পাঠানো হবে না। সেশন রেকর্ড করতে রোগীর অ্যাকাউন্টে ঢুকুন।',
                                    'अभ्यास रूटीन: इस खाते में अस्पताल की व्यायाम योजना नहीं है, इसलिए नतीजे नहीं भेजे जाएँगे। सेशन रिकॉर्ड करने के लिए मरीज़ के खाते से लॉग इन करें।'),
                                style: const TextStyle(fontWeight: FontWeight.w600)))
                      ])),
                if (ex.isEmpty)
                  EhCard(
                      child: Row(children: [
                    const Icon(Icons.event_available_rounded, color: EhColors.text3),
                    const SizedBox(width: 10),
                    Expanded(
                        child: Text(
                            context.tr('No exercises for today. Your physiotherapist will add them to your plan.', 'আজ কোনো ব্যায়াম নেই। ফিজিওথেরাপিস্ট পরিকল্পনায় যোগ করবেন।',
                                'आज कोई व्यायाम नहीं है। फ़िज़ियोथेरेपिस्ट योजना में जोड़ेंगे।'),
                            style: const TextStyle(fontWeight: FontWeight.w600)))
                  ])),
                if (msg != null)
                  EhCard(
                      color: EhColors.goodTint,
                      onTap: () => context.push('/physio/messages/latest'),
                      child: Row(children: [
                        const IconTile(Icons.mark_email_unread_rounded, color: EhColors.green, size: 46),
                        const SizedBox(width: 12),
                        Expanded(
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(context.tr('New message from ${d['physio']}', 'দেবযানী মিত্রের নতুন বার্তা', '${d['physio']} का नया संदेश'),
                              style: const TextStyle(fontWeight: FontWeight.w700, color: EhColors.good, fontSize: 13.5)),
                          Text(context.txt(msg['body']), style: ehHeading(16), maxLines: 2, overflow: TextOverflow.ellipsis)
                        ])),
                        const Icon(Icons.chevron_right_rounded, color: EhColors.good)
                      ])),
                for (final (i, e) in ex.indexed) _ExerciseCard(e: e, i: i)
              ]);
        });
  }
}

class _ExerciseCard extends StatelessWidget {
  const _ExerciseCard({required this.e, required this.i});
  final PhysioExercise e;
  final int i;

  @override
  Widget build(BuildContext context) {
    final c = exerciseColors[i % exerciseColors.length];
    return EhCard(
        child: Row(children: [
          e.drawing.isNotEmpty
              ? PhysioFigure(e: e, size: 64)
              : Container(
                  width: 64,
                  height: 64,
                  decoration: BoxDecoration(color: EhColors.midnight, borderRadius: BorderRadius.circular(EhSpace.radius)),
                  child: Icon(exerciseIcons[i % exerciseIcons.length], color: EhColors.aqua, size: 36)),
          const SizedBox(width: 12),
          Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(e.name.of(context), style: ehHeading(17)),
            const SizedBox(height: 6),
            Wrap(spacing: 6, runSpacing: 4, children: [
              ColorChip(context.tr('${e.sets} sets', '${context.n(e.sets)} সেট', '${e.sets} सेट'), color: c, icon: Icons.layers_rounded),
              ColorChip(context.tr('${e.reps} times', '${context.n(e.reps)} বার', '${e.reps} बार'), color: c, icon: Icons.repeat_rounded),
              if (e.changed) StatusChip(context.tr('Changed', 'বদলেছে', 'बदला'), tone: Tone.watch, icon: Icons.edit_rounded)
            ])
          ])),
          if (e.done) const Icon(Icons.check_circle_rounded, color: EhColors.good, size: 30)
        ]));
  }
}

// ============================================================================ A07 my progress
class PhysioProgressScreen extends StatelessWidget {
  const PhysioProgressScreen({super.key, this.repo});
  final PhysioRepository? repo;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: (repo ?? repos.physio).progress,
      builder: (context, d, live, _) {
        final angles = (d['angles'] as List).cast<int>();
        final days = (d['days'] as List).cast<bool>();
        final done = d['done'] as int;
        final dayNames = [
          context.tr('Mon', 'সোম', 'सोम'),
          context.tr('Tue', 'মঙ্গল', 'मंगल'),
          context.tr('Wed', 'বুধ', 'बुध'),
          context.tr('Thu', 'বৃহঃ', 'गुरु'),
          context.tr('Today', 'আজ', 'आज'),
          context.tr('Sat', 'শনি', 'शनि')
        ];
        return ModulePage(
            module: _m,
            live: live,
            showLang: true,
            icon: Icons.trending_up_rounded,
            title: context.tr('My progress', 'আমার অগ্রগতি', 'मेरी प्रगति'),
            stats: [
              HeroStat(context.n('${angles.isEmpty ? 0 : angles.last}°'), context.tr('knee bend', 'হাঁটুর ভাঁজ', 'घुटने का मोड़'),
                  icon: Icons.straighten_rounded),
              HeroStat(context.n('$done'), context.tr('days this week', 'দিন এই সপ্তাহে', 'दिन इस हफ़्ते'), icon: Icons.event_available_rounded)
            ],
            children: [
              EhCard(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(context.tr('Done on $done days this week', 'এই সপ্তাহে ${context.n(done)} দিন করেছেন', 'इस हफ़्ते $done दिन किया'), style: ehHeading(18)),
                Text(
                    context.tr(
                        "Do today's and it will be ${done + 1} days.", 'আজকেরটা করলে ${context.n(done + 1)} দিনই হবে।', 'आज का करें तो ${done + 1} दिन होंगे।'),
                    style: const TextStyle(color: EhColors.text3)),
                const SizedBox(height: 14),
                Row(children: [
                  for (final (i, ok) in days.indexed)
                    Expanded(
                        child: Column(children: [
                      Container(
                          width: 40,
                          height: 40,
                          decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              color: ok ? EhColors.green : (i == 4 ? Colors.white : EhColors.mist),
                              border: i == 4 ? Border.all(color: EhColors.green, width: 2.5) : null),
                          child: Icon(ok ? Icons.check_rounded : (i == 4 ? Icons.play_arrow_rounded : Icons.remove_rounded),
                              color: ok ? Colors.white : (i == 4 ? EhColors.green : EhColors.text3))),
                      const SizedBox(height: 4),
                      Text(dayNames[i], style: TextStyle(fontSize: 12.5, fontWeight: i == 4 ? FontWeight.w800 : FontWeight.w600, color: EhColors.text2))
                    ]))
                ])
              ])),
              EhCard(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(context.tr('Your knee bends further now', 'হাঁটু এখন বেশি ভাঁজ হচ্ছে', 'घुटना अब ज़्यादा मुड़ता है'), style: ehHeading(18)),
                Text(
                    context.tr(
                        'Week 1: ${angles.first}°. This week: ${angles.last}°.',
                        'প্রথম সপ্তাহে হত ${context.n(angles.first)}°। এই সপ্তাহে ${context.n(angles.last)}°।',
                        'पहले हफ़्ते ${angles.first}°। इस हफ़्ते ${angles.last}°।'),
                    style: const TextStyle(color: EhColors.text3)),
                const SizedBox(height: 16),
                SizedBox(
                    height: 190,
                    child: BarChart(BarChartData(
                        maxY: 150,
                        borderData: FlBorderData(show: false),
                        gridData: const FlGridData(show: false),
                        barTouchData: BarTouchData(
                            enabled: false,
                            touchTooltipData: BarTouchTooltipData(
                                getTooltipColor: (_) => Colors.transparent,
                                tooltipPadding: EdgeInsets.zero,
                                tooltipMargin: 4,
                                getTooltipItem: (g, _, rod, _) => BarTooltipItem(context.n('${rod.toY.round()}°'), ehHeading(15, color: EhColors.midnight)))),
                        extraLinesData: ExtraLinesData(horizontalLines: [
                          HorizontalLine(
                              y: (d['target'] as int).toDouble(),
                              color: EhColors.green,
                              strokeWidth: 2,
                              dashArray: [6, 4],
                              label: HorizontalLineLabel(
                                  show: true,
                                  alignment: Alignment.topLeft,
                                  style: const TextStyle(color: EhColors.good, fontWeight: FontWeight.w700, fontSize: 12),
                                  labelResolver: (l) => context.tr('Goal ${l.y.round()}°', 'লক্ষ্য ${context.n(l.y.round())}°', 'लक्ष्य ${l.y.round()}°')))
                        ]),
                        titlesData: FlTitlesData(
                            leftTitles: const AxisTitles(),
                            rightTitles: const AxisTitles(),
                            topTitles: const AxisTitles(),
                            bottomTitles: AxisTitles(
                                sideTitles: SideTitles(
                                    showTitles: true,
                                    reservedSize: 28,
                                    getTitlesWidget: (v, _) => Padding(
                                        padding: const EdgeInsets.only(top: 6),
                                        child: Text(
                                            v.toInt() == angles.length - 1
                                                ? context.tr('This week', 'এই সপ্তাহ', 'यह हफ़्ता')
                                                : context.tr('Week ${v.toInt() + 1}', 'সপ্তাহ ${context.n(v.toInt() + 1)}', 'हफ़्ता ${v.toInt() + 1}'),
                                            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: EhColors.text2)))))),
                        barGroups: [
                          for (final (i, a) in angles.indexed)
                            BarChartGroupData(x: i, showingTooltipIndicators: [
                              0
                            ], barRods: [
                              BarChartRodData(
                                  toY: a.toDouble(),
                                  width: 34,
                                  borderRadius: const BorderRadius.vertical(top: Radius.circular(4)),
                                  color: i == angles.length - 1 ? EhColors.cobalt : const Color(0xFFB9C3F5))
                            ])
                        ])))
              ])),
              EhCard(
                  color: EhColors.cobaltTint,
                  child: Row(children: [
                    const IconTile(Icons.event_note_rounded, color: EhColors.cobalt, size: 46),
                    const SizedBox(width: 12),
                    Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(
                          context.tr('Debjani Mitra reviews every ${context.txt(d['review_day'])}', 'দেবযানী মিত্র প্রতি ${context.txt(d['review_day'])} দেখেন',
                              'देबजानी मित्रा हर ${context.txt(d['review_day'])} देखती हैं'),
                          style: ehHeading(15)),
                      Text('${context.tr('Next', 'পরের বার', 'अगली बार')} ${context.date(d['next_review'], year: false)}',
                          style: const TextStyle(color: EhColors.text2))
                    ]))
                  ]))
            ]);
      });
}

// ============================================================================ A08 message from your physiotherapist
class PhysioMessageScreen extends StatefulWidget {
  const PhysioMessageScreen({super.key, this.repo});
  final PhysioRepository? repo;

  @override
  State<PhysioMessageScreen> createState() => _PhysioMessageScreenState();
}

class _PhysioMessageScreenState extends State<PhysioMessageScreen> {
  bool marked = false;

  @override
  Widget build(BuildContext context) {
    final r = widget.repo ?? repos.physio;
    return Loader<Json>(
        load: r.latestMessage,
        builder: (context, d, live, _) {
          if (!marked) {
            marked = true;
            r.markRead('${d['id']}');
          }
          final changes = (d['changes'] as List).cast<Json>();
          return ModulePage(
              module: _m,
              live: live,
              showLang: true,
              icon: Icons.mark_email_unread_rounded,
              title: context.tr('Message from your physiotherapist', 'ফিজিওথেরাপিস্টের বার্তা', 'फ़िज़ियोथेरेपिस्ट का संदेश'),
              heroBottom: StatusChip(context.tr('New message', 'নতুন বার্তা', 'नया संदेश'), tone: Tone.good, icon: Icons.fiber_new_rounded, big: true),
              bottom: Row(children: [
                Expanded(
                    child: OutlinedButton.icon(
                        onPressed: () => callNumber(context, '${d['phone']}'),
                        icon: const Icon(Icons.call_rounded),
                        label: Text(context.tr('Call clinic', 'ক্লিনিকে ফোন', 'क्लिनिक को फ़ोन')))),
                const SizedBox(width: 10),
                Expanded(
                    flex: 2,
                    child: FilledButton.icon(
                        onPressed: () => context.go('/physio/today'),
                        icon: const Icon(Icons.fitness_center_rounded),
                        label: Text(context.tr("Today's exercises", 'আজকের ব্যায়াম দেখুন', 'आज के व्यायाम'))))
              ]),
              children: [
                EhCard(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    InitialsAvatar('DM', color: _m.color, size: 52),
                    const SizedBox(width: 12),
                    Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text('${d['from']}', style: ehHeading(17)),
                      Text(context.tr('Your physiotherapist', 'আপনার ফিজিওথেরাপিস্ট', 'आपकी फ़िज़ियोथेरेपिस्ट'), style: const TextStyle(color: EhColors.text3))
                    ]))
                  ]),
                  const SizedBox(height: 14),
                  Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                          color: _m.tint,
                          borderRadius:
                              const BorderRadius.only(topRight: Radius.circular(18), bottomLeft: Radius.circular(18), bottomRight: Radius.circular(18))),
                      child: Text(context.txt(d['body']),
                          style: const TextStyle(fontSize: 18, height: 1.5, fontWeight: FontWeight.w500, color: EhColors.midnight))),
                  const SizedBox(height: 10),
                  Row(children: [
                    ListenButton(color: _m.color, label: context.tr('Read aloud', 'পড়ে শোনান', 'पढ़कर सुनाएँ'), duration: '0:12'),
                    const Spacer(),
                    Text(context.txt(d['sent_at']), style: const TextStyle(color: EhColors.text3, fontSize: 13))
                  ])
                ])),
                SectionTitle(context.tr('What changed in your exercises', 'ব্যায়ামে যা বদলেছে', 'व्यायाम में क्या बदला'),
                    icon: Icons.published_with_changes_rounded, color: _m.color),
                for (final (i, c) in changes.indexed)
                  EhCard(
                      padding: const EdgeInsets.all(12),
                      child: Row(children: [
                        IconTile(exerciseIcons[(i + 2) % exerciseIcons.length], color: exerciseColors[(i + 2) % exerciseColors.length], size: 44),
                        const SizedBox(width: 12),
                        Expanded(
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(context.txt(c['name']), style: ehHeading(16)),
                          const SizedBox(height: 4),
                          StatusChip(context.txt(c['change']), tone: Tone.watch)
                        ]))
                      ])),
                Text(context.tr('The other exercises stay the same.', 'বাকি ব্যায়াম আগের মতোই আছে।', 'बाकी व्यायाम पहले जैसे हैं।'),
                    style: const TextStyle(color: EhColors.text2))
              ]);
        });
  }
}
