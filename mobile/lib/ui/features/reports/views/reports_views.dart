import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../../../../data/repositories/reports_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

const _m = EhModule.reports;

Tone flagTone(String f) => switch (f) {
  'low' || 'high' => Tone.watch,
  'critical_low' || 'critical_high' => Tone.critical,
  'normal' => Tone.good,
  _ => Tone.neutral
};

String flagWord(BuildContext c, String f) => switch (f) {
  'low' => c.tr('Below range', 'সীমার নিচে', 'सीमा से नीचे'),
  'high' => c.tr('Above range', 'সীমার উপরে', 'सीमा से ऊपर'),
  'critical_low' => c.tr('Below critical limit', 'বিপজ্জনক রকম কম', 'बहुत कम'),
  'critical_high' => c.tr('Above critical limit', 'বিপজ্জনক রকম বেশি', 'बहुत ज़्यादा'),
  'normal' => c.tr('In range', 'স্বাভাবিক', 'सामान्य'),
  _ => c.tr('No range', 'সীমা নেই', 'सीमा नहीं')
};

IconData flagIcon(String f) => f.contains('low') ? Icons.south_rounded : (f.contains('high') ? Icons.north_rounded : Icons.check_rounded);

// ============================================================================ A01 / A08
class MyReportsScreen extends StatefulWidget {
  const MyReportsScreen({super.key, this.forceEmpty = false, ReportsRepository? repo}) : _repo = repo;
  final bool forceEmpty;
  final ReportsRepository? _repo;
  ReportsRepository get repo => _repo ?? repos.reports;

  @override
  State<MyReportsScreen> createState() => _MyReportsScreenState();
}

class _MyReportsScreenState extends State<MyReportsScreen> {
  @override
  Widget build(BuildContext context) => Loader<Json>(
    key: ValueKey(context.lang),
    load: () => widget.repo.reports(lang: context.lang),
    builder: (context, d, live, reload) {
      final reports = widget.forceEmpty ? const <Json>[] : (d['reports'] as List).cast<Json>();
      final name = '${(d['patient'] as Json?)?['name'] ?? appState.user?.name ?? ''}';
      final outside = reports.isEmpty ? 0 : (reports.first['outside'] as num).toInt();
      return ModulePage(
        module: _m,
        back: false,
        live: live,
        showLang: true,
        title: context.tr('My reports', 'আমার রিপোর্ট', 'मेरी रिपोर्ट'),
        subtitle: context.tr('Meghna Diagnostics', 'মেঘনা ডায়াগনস্টিকস', 'मेघना डायग्नोस्टिक्स'),
        onRefresh: () async => reload(),
        heroBottom: Row(
          children: [
            ActionChip(
              avatar: InitialsAvatar(name.isEmpty ? '?' : name.substring(0, 1), color: EhColors.pink, size: 28),
              label: Text(name, style: const TextStyle(fontWeight: FontWeight.w700)),
              backgroundColor: Colors.white,
              side: const BorderSide(color: EhColors.lineStrong),
              onPressed: () => context.push('/family')
            ),
            const SizedBox(width: 8),
            TextButton.icon(
              onPressed: () => context.push('/family'),
              icon: const Icon(Icons.swap_horiz_rounded),
              label: Text(context.tr('Change', 'বদলান', 'बदलें'))
            )
          ]
        ),
        stats: reports.isEmpty
            ? const []
            : [
                HeroStat(context.n(reports.length), context.tr('reports', 'রিপোর্ট', 'रिपोर्ट'), icon: Icons.description_rounded),
                HeroStat(context.n(outside), context.tr('to see', 'দেখার', 'देखें'), icon: Icons.flag_rounded)
              ],
        children: reports.isEmpty ? _empty(context, name) : [_newest(context, reports.first), ..._earlier(context, reports.skip(1).toList())]
      );
    }
  );

  Widget _newest(BuildContext context, Json r) {
    final outside = (r['outside'] as num).toInt(), tests = (r['tests'] as num).toInt();
    return Container(
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(EhSpace.radius),
        border: Border.all(color: EhColors.line)
      ),
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              if (r['is_new'] == true) StatusChip(context.tr('New', 'নতুন', 'नया'), tone: Tone.info, icon: Icons.fiber_new_rounded),
              const Spacer(),
              const Icon(Icons.event_rounded, size: 18, color: EhColors.text3),
              const SizedBox(width: 4),
              Text(
                context.date(r['date']),
                style: const TextStyle(fontWeight: FontWeight.w600, color: EhColors.text2)
              )
            ]
          ),
          const SizedBox(height: 8),
          Text(context.txt(r['panel']), style: ehHeading(22)),
          Text('${context.n(tests)} ${context.tr('tests', 'টি পরীক্ষা', 'जाँच')}', style: const TextStyle(color: EhColors.text3)),
          const SizedBox(height: 14),
          Row(
            children: [
              Expanded(child: _countBubble(context, outside, context.tr('outside range', 'সীমার বাইরে', 'सीमा से बाहर'), EhColors.critical, Icons.flag_outlined)),
              const SizedBox(width: 10),
              Expanded(
                child: _countBubble(context, tests - outside, context.tr('in range', 'স্বাভাবিক', 'सामान्य'), EhColors.good, Icons.check_circle_outline_rounded)
              )
            ]
          ),
          const SizedBox(height: 14),
          Row(
            children: [
              Expanded(
                child: FilledButton.icon(
                  onPressed: () => context.push('/reports/${r['id']}'),
                  icon: const Icon(Icons.auto_stories_rounded),
                  label: Text(context.tr('See explanation', 'ব্যাখ্যা দেখুন', 'व्याख्या देखें'))
                )
              ),
              const SizedBox(width: 10),
              IconButton.filledTonal(
                iconSize: 28,
                style: IconButton.styleFrom(minimumSize: const Size(52, 52), backgroundColor: Colors.white, foregroundColor: EhColors.midnight, side: const BorderSide(color: EhColors.lineStrong)),
                tooltip: context.tr('Listen', 'শুনুন', 'सुनें'),
                onPressed: () => context.push('/reports/${r['id']}'),
                icon: const Icon(Icons.volume_up_rounded)
              )
            ]
          )
        ]
      )
    );
  }

  Widget _countBubble(BuildContext context, int n, String label, Color color, IconData icon) => Container(
    padding: const EdgeInsets.all(12),
    decoration: BoxDecoration(color: EhColors.surface2, border: Border.all(color: EhColors.line), borderRadius: BorderRadius.circular(10)),
    child: Row(
      children: [
        Icon(icon, color: color, size: 22),
        const SizedBox(width: 8),
        Text(
          context.n(n),
          style: ehHeading(26, color: color, weight: FontWeight.w700)
        ),
        const SizedBox(width: 6),
        Expanded(
          child: Text(
            label,
            style: const TextStyle(fontWeight: FontWeight.w600, color: EhColors.text2)
          )
        )
      ]
    )
  );

  List<Widget> _earlier(BuildContext context, List<Json> rs) => [
    if (rs.isNotEmpty) SectionTitle(context.tr('Earlier reports', 'আগের রিপোর্ট', 'पहले की रिपोर्ट'), icon: Icons.history_rounded),
    for (final r in rs)
      EhCard(
        onTap: () => context.push('/reports/${r['id']}'),
        child: Row(
          children: [
            IconTile(Icons.description_rounded, color: _m.color, size: 44, soft: true),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(context.txt(r['panel']), style: ehHeading(16)),
                  Text(context.date(r['date']), style: const TextStyle(color: EhColors.text3, fontSize: 13.5)),
                  const SizedBox(height: 4),
                  (r['outside'] as num) > 0
                      ? StatusChip(
                          '${context.n(r['outside'])} ${context.tr('outside range', 'টি সীমার বাইরে', 'सीमा से बाहर')}',
                          tone: Tone.watch,
                          icon: Icons.flag_rounded
                        )
                      : StatusChip(context.tr('All in range', 'সব স্বাভাবিক', 'सब सामान्य'), tone: Tone.good)
                ]
              )
            ),
            const Icon(Icons.chevron_right_rounded, color: EhColors.text3)
          ]
        )
      )
  ];

  List<Widget> _empty(BuildContext context, String name) => [
    EmptyState(
      icon: Icons.science_rounded,
      color: _m.color,
      title: context.tr('No reports yet', 'এখনও কোনো রিপোর্ট আসেনি', 'अभी कोई रिपोर्ट नहीं'),
      body: context.tr(
        'When the lab finishes, the report shows here with a simple explanation to read and hear.',
        'ল্যাব রিপোর্ট তৈরি করলেই এখানে দেখা যাবে। সঙ্গে থাকবে সহজ ভাষায় ব্যাখ্যা, পড়তে ও শুনতে।',
        'रिपोर्ट बनते ही यहाँ दिखेगी, आसान व्याख्या के साथ।'
      )
    ),
    Row(
      children: [
        for (final f in [
          (Icons.description_rounded, EhColors.violet, context.tr('Report', 'রিপোর্ট', 'रिपोर्ट')),
          (Icons.translate_rounded, EhColors.pink, context.tr('Explained', 'ব্যাখ্যা', 'व्याख्या')),
          (Icons.volume_up_rounded, EhColors.teal, context.tr('Listen', 'শুনুন', 'सुनें'))
        ])
          Expanded(
            child: Column(
              children: [
                IconTile(f.$1, color: f.$2, size: 48),
                const SizedBox(height: 6),
                Text(f.$3, style: const TextStyle(fontWeight: FontWeight.w700))
              ]
            )
          )
      ]
    ),
    EhCard(
      child: Row(
        children: [
          const IconTile(Icons.notifications_active_rounded, color: EhColors.amber, size: 44),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              context.tr('You will get a message on this phone.', 'রিপোর্ট এলে এই ফোনে খবর পাবেন।', 'रिपोर्ट आने पर इसी फ़ोन पर खबर मिलेगी।'),
              style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w600)
            )
          )
        ]
      )
    ),
    FilledButton.icon(
      onPressed: () => context.push('/family'),
      icon: const Icon(Icons.group_add_rounded),
      label: Text(context.tr('Add a family member', 'পরিবারের সদস্য যোগ করুন', 'परिवार जोड़ें'))
    ),
    Text(
      context.tr('Wrong phone number? Tell the lab: [PHONE]', 'ফোন নম্বর ভুল থাকলে ল্যাবে জানান: [PHONE]', 'नंबर गलत हो तो लैब को बताएँ: [PHONE]'),
      textAlign: TextAlign.center,
      style: Theme.of(context).textTheme.bodySmall
    )
  ];
}

// ============================================================================ A02 report explained
class ReportExplainedScreen extends StatefulWidget {
  const ReportExplainedScreen({super.key, required this.reportId, ReportsRepository? repo}) : _repo = repo;
  final String reportId;
  final ReportsRepository? _repo;
  ReportsRepository get repo => _repo ?? repos.reports;

  @override
  State<ReportExplainedScreen> createState() => _ReportExplainedScreenState();
}

class _ReportExplainedScreenState extends State<ReportExplainedScreen> {
  bool showInRange = false;

  @override
  Widget build(BuildContext context) => Loader<Json>(
    key: ValueKey(context.lang),
    load: () => widget.repo.report(widget.reportId, context.lang),
    builder: (context, d, live, _) {
      final flagged = (d['flagged'] as List).cast<Json>();
      final inRange = (d['in_range'] as List).cast<Json>();
      final total = flagged.length + inRange.length;
      final secs = (d['voice_seconds'] as num?)?.toInt() ?? 84;
      return ModulePage(
        module: _m,
        live: live,
        showLang: true,
        title: context.tr('Report explained', 'রিপোর্টের ব্যাখ্যা', 'रिपोर्ट की व्याख्या'),
        subtitle: '${context.txt(d['panel'])} · ${context.date(d['date'])}',
        bottom: Row(
          children: [
            Expanded(
              child: OutlinedButton.icon(
                onPressed: () =>
                    toast(context, context.tr('Opening the original PDF', 'মূল রিপোর্ট খুলছে', 'मूल रिपोर्ट खुल रही है'), icon: Icons.picture_as_pdf_rounded),
                icon: const Icon(Icons.picture_as_pdf_rounded),
                label: Text(context.tr('Original', 'মূল রিপোর্ট', 'मूल'))
              )
            ),
            const SizedBox(width: 10),
            Expanded(
              child: FilledButton.icon(
                onPressed: () => context.push('/reports/${widget.reportId}/share'),
                icon: const Icon(Icons.qr_code_2_rounded),
                label: Text(context.tr('Show doctor', 'ডাক্তারকে দেখান', 'डॉक्टर को दिखाएँ'))
              )
            )
          ]
        ),
        children: [
          ListenButton(
            color: _m.color,
            label: context.tr('Listen to the explanation', 'ব্যাখ্যা শুনুন', 'व्याख्या सुनें'),
            duration: '${secs ~/ 60}:${(secs % 60).toString().padLeft(2, '0')}'
          ),
          EhCard(
            child: Row(
              children: [
                ProgressRing(
                  value: total == 0 ? 0 : inRange.length / total,
                  color: EhColors.good,
                  track: const Color(0xFFF0C8CD),
                  size: 80,
                  stroke: 8,
                  center: Text('${context.n(inRange.length)}/${context.n(total)}', style: ehHeading(17, weight: FontWeight.w700))
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Text(
                    context.txt(d['summary']),
                    style: const TextStyle(fontSize: 16.5, height: 1.4, fontWeight: FontWeight.w600, color: EhColors.midnight)
                  )
                )
              ]
            )
          ),
          if (flagged.isNotEmpty)
            SectionTitle(
              context.tr('Outside range: see these first', 'সীমার বাইরে, আগে এগুলো দেখুন', 'सीमा से बाहर: पहले ये देखें'),
              icon: Icons.flag_outlined,
              color: EhColors.critical
            ),
          for (final t in flagged) _flaggedCard(context, t),
          EhCard(
            onTap: () => setState(() => showInRange = !showInRange),
            child: Column(
              children: [
                Row(
                  children: [
                    const IconTile(Icons.check_circle_outline_rounded, color: EhColors.good, size: 40),
                    const SizedBox(width: 12),
                    Expanded(child: Text('${context.tr('In range', 'স্বাভাবিক সীমার মধ্যে', 'सामान्य')} ${context.n(inRange.length)}', style: ehHeading(17))),
                    AnimatedRotation(
                      turns: showInRange ? 0.5 : 0,
                      duration: const Duration(milliseconds: 200),
                      child: const Icon(Icons.expand_more_rounded, size: 26, color: EhColors.text3)
                    )
                  ]
                ),
                if (showInRange)
                  for (final t in inRange)
                    Padding(
                      padding: const EdgeInsets.only(top: 10),
                      child: Row(
                        children: [
                          const Icon(Icons.check_rounded, color: EhColors.good, size: 20),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(context.txt(t['test']), style: const TextStyle(fontWeight: FontWeight.w600))
                          ),
                          Text('${context.n(t['value'])} ${t['unit']}', style: const TextStyle(color: EhColors.text2))
                        ]
                      )
                    )
              ]
            )
          ),
          Row(
            children: [
              const Icon(Icons.info_outline_rounded, color: EhColors.text3, size: 18),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  context.tr(
                    'Not a diagnosis or medicine advice. Talk to your doctor.',
                    'এটি রোগ নির্ণয় বা ওষুধের পরামর্শ নয়। ডাক্তারের সঙ্গে কথা বলুন।',
                    'यह निदान या दवा की सलाह नहीं है।'
                  ),
                  style: Theme.of(context).textTheme.bodySmall
                )
              )
            ]
          )
        ]
      );
    }
  );

  Widget _flaggedCard(BuildContext context, Json t) {
    final flag = '${t['flag']}';
    final tone = flagTone(flag);
    return EhCard(
      strip: tone.fg,
      onTap: () => context.push('/reports/${widget.reportId}/tests/${t['id']}?lab_test_id=${t['lab_test_id'] ?? ''}'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(child: Text(context.txt(t['test']), style: ehHeading(18))),
              StatusChip(flagWord(context, flag), tone: tone, icon: flagIcon(flag))
            ]
          ),
          const SizedBox(height: 6),
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(
                context.n(t['value']),
                style: ehHeading(32, color: tone.fg, weight: FontWeight.w700)
              ),
              const SizedBox(width: 6),
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Text(
                  '${t['unit']}',
                  style: const TextStyle(color: EhColors.text2, fontWeight: FontWeight.w600)
                )
              ),
              const Spacer(),
              const Icon(Icons.chevron_right_rounded, color: EhColors.text3)
            ]
          ),
          if (t['range_low'] != null && t['range_high'] != null)
            RangeBar(
              value: double.tryParse('${t['value']}'.replaceAll(',', '')) ?? 0,
              low: (t['range_low'] as num).toDouble(),
              high: (t['range_high'] as num).toDouble(),
              color: tone.fg
            )
        ]
      )
    );
  }
}

/// Coloured bar with the normal band in green and a marker for the value.
///
/// Three rows that never share space: the value label sits above the marker,
/// the bar in the middle, and the two limit labels under the bar at the band's
/// ends. Every label is measured and clamped inside the bar's width; if the two
/// limit labels would touch they are pushed apart, and as a last resort the
/// high one is hidden (the legend below still says what the band means).
class RangeBar extends StatelessWidget {
  const RangeBar({super.key, required this.value, required this.low, required this.high, required this.color, this.big = false});
  final double value, low, high;
  final Color color;
  final bool big;

  static const valueKey = ValueKey('range-value'), lowKey = ValueKey('range-low'), highKey = ValueKey('range-high');
  static const _gap = 6.0;

  @override
  Widget build(BuildContext context) {
    final span = (high - low).abs() < 1e-9 ? 1.0 : high - low;
    final min = low - span * 0.6, max = high + span * 0.6;
    double pos(double v) => ((v - min) / (max - min)).clamp(0.02, 0.98);
    final scaler = MediaQuery.textScalerOf(context);
    final dir = Directionality.of(context);
    const limitStyle = TextStyle(fontSize: 12.5, color: EhColors.text2, fontWeight: FontWeight.w700);
    final valueStyle = TextStyle(fontSize: big ? 14 : 12.5, fontWeight: FontWeight.w700, color: color);
    final lowText = context.n(_fmt(low)), highText = context.n(_fmt(high)), valueText = context.n(_fmt(value));
    Size measure(String s, TextStyle st) {
      final tp = TextPainter(text: TextSpan(text: s, style: DefaultTextStyle.of(context).style.merge(st)), textDirection: dir, textScaler: scaler, maxLines: 1)
        ..layout();
      final size = tp.size;
      tp.dispose();
      return size;
    }

    final lowSize = measure(lowText, limitStyle), highSize = measure(highText, limitStyle), valueSize = measure(valueText, valueStyle);

    final barH = big ? 18.0 : 12.0, marker = big ? 26.0 : 20.0;
    const valueTop = 0.0;
    final markerTop = valueSize.height + 2;
    final barTop = markerTop + (marker - barH) / 2;
    final limitTop = markerTop + marker + 4;
    final height = limitTop + math.max(lowSize.height, highSize.height);

    return Padding(
      padding: const EdgeInsets.only(top: 10, bottom: 4),
      child: LayoutBuilder(
        builder: (context, c) {
          final w = c.maxWidth;
          double centred(double x, double width) => (x - width / 2).clamp(0.0, math.max(0.0, w - width)).toDouble();
          // Limit labels: centred on the band's ends, kept inside, pushed apart if they meet.
          var lowLeft = centred(w * pos(low), lowSize.width);
          var highLeft = centred(w * pos(high), highSize.width);
          var showHigh = true;
          final overlap = lowLeft + lowSize.width + _gap - highLeft;
          if (overlap > 0) {
            lowLeft = math.max(0.0, lowLeft - overlap / 2);
            highLeft = math.min(w - highSize.width, lowLeft + lowSize.width + _gap);
            if (highLeft < lowLeft + lowSize.width + _gap) showHigh = false;
          }
          final valueLeft = centred(w * pos(value), valueSize.width);
          final markerLeft = (w * pos(value) - marker / 2).clamp(0.0, math.max(0.0, w - marker)).toDouble();
          return SizedBox(
            height: height,
            child: Stack(
              clipBehavior: Clip.none,
              children: [
                Positioned(
                  top: barTop,
                  left: 0,
                  right: 0,
                  child: Container(
                    height: barH,
                    decoration: BoxDecoration(borderRadius: BorderRadius.circular(999), color: const Color(0xFFE9EBF0))
                  )
                ),
                Positioned(
                  top: barTop,
                  left: w * pos(low),
                  width: w * (pos(high) - pos(low)),
                  child: Container(
                    height: barH,
                    decoration: BoxDecoration(color: const Color(0xFFBFE3CF), borderRadius: BorderRadius.circular(2))
                  )
                ),
                Positioned(
                  top: limitTop,
                  left: lowLeft,
                  child: Text(lowText, key: lowKey, maxLines: 1, softWrap: false, style: limitStyle)
                ),
                if (showHigh)
                  Positioned(
                    top: limitTop,
                    left: highLeft,
                    child: Text(highText, key: highKey, maxLines: 1, softWrap: false, style: limitStyle)
                  ),
                Positioned(
                  top: markerTop,
                  left: markerLeft,
                  child: Container(
                    width: marker,
                    height: marker,
                    decoration: BoxDecoration(color: color, shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 3))
                  )
                ),
                Positioned(
                  top: valueTop,
                  left: valueLeft,
                  child: Text(valueText, key: valueKey, maxLines: 1, softWrap: false, style: valueStyle)
                )
              ]
            )
          );
        }
      )
    );
  }

  static String _fmt(double v) => v == v.roundToDouble() ? v.toStringAsFixed(0) : v.toStringAsFixed(1);
}

// ============================================================================ A03 one test
class TestDetailScreen extends StatelessWidget {
  const TestDetailScreen({super.key, required this.reportId, required this.testId, ReportsRepository? repo}) : _repo = repo;
  final String reportId, testId;
  final ReportsRepository? _repo;
  ReportsRepository get repo => _repo ?? repos.reports;

  @override
  Widget build(BuildContext context) => Loader<Json>(
    key: ValueKey(context.lang),
    load: () => repo.test(reportId, testId, context.lang),
    builder: (context, d, live, _) {
      final flag = '${d['flag']}';
      final tone = flagTone(flag);
      final trend = (d['trend'] as List).cast<Json>();
      final low = (d['low'] as num?)?.toDouble(), high = (d['high'] as num?)?.toDouble();
      final falling = d['trend_word'] == 'falling';
      return ModulePage(
        module: _m,
        live: live,
        showLang: true,
        title: context.txt(d['test']),
        subtitle: context.tr('Health check-up, 19 Dec 2026', 'হেলথ চেকআপ, ১৯ ডিসেম্বর ২০২৬', 'हेल्थ चेकअप, 19 दिसंबर 2026'),
        bottom: FilledButton.icon(
          onPressed: () => context.push('/reports/$reportId/tests/$testId/questions?lab_test_id=${d['lab_test_id'] ?? testId}'),
          icon: const Icon(Icons.quiz_rounded),
          label: Text(context.tr('Questions and answers', 'প্রশ্ন ও উত্তর দেখুন', 'सवाल और जवाब'))
        ),
        children: [
          EhCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.end,
                  children: [
                    Text(
                      context.n(d['value']),
                      style: ehHeading(48, color: tone.fg, weight: FontWeight.w700)
                    ),
                    const SizedBox(width: 8),
                    Padding(
                      padding: const EdgeInsets.only(bottom: 10),
                      child: Text(
                        '${d['unit']}',
                        style: const TextStyle(fontSize: 17, color: EhColors.text2, fontWeight: FontWeight.w600)
                      )
                    ),
                    const Spacer(),
                    StatusChip(flagWord(context, flag), tone: tone, icon: flagIcon(flag), big: true)
                  ]
                ),
                if (low != null && high != null) RangeBar(value: (d['value_num'] as num).toDouble(), low: low, high: high, color: tone.fg, big: true),
                Row(
                  children: [
                    Container(
                      width: 14,
                      height: 14,
                      decoration: BoxDecoration(color: const Color(0xFFBFE3CF), borderRadius: BorderRadius.circular(2))
                    ),
                    const SizedBox(width: 6),
                    Text(
                      context.tr('Normal range', 'স্বাভাবিক সীমা', 'सामान्य सीमा'),
                      style: const TextStyle(fontWeight: FontWeight.w600, color: EhColors.text2)
                    )
                  ]
                )
              ]
            )
          ),
          EhCard(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const IconTile(Icons.lightbulb_outline_rounded, color: EhColors.watch, size: 40),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(context.txt(d['meaning']), style: const TextStyle(fontSize: 16, height: 1.45, color: EhColors.midnight))
                )
              ]
            )
          ),
          if (trend.length > 1)
            EhCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(falling ? Icons.trending_down_rounded : Icons.trending_up_rounded, color: tone.fg, size: 28),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          falling
                              ? context.tr(
                                  'Falling over the last ${trend.length} reports',
                                  'গত ${context.n(trend.length)}টি রিপোর্টে মান কমেছে',
                                  'पिछली ${trend.length} रिपोर्ट में घटा'
                                )
                              : context.tr(
                                  'Changing over the last ${trend.length} reports',
                                  'গত ${context.n(trend.length)}টি রিপোর্টে মান বদলেছে',
                                  'पिछली ${trend.length} रिपोर्ट में बदला'
                                ),
                          style: ehHeading(16)
                        )
                      )
                    ]
                  ),
                  const SizedBox(height: 14),
                  SizedBox(
                    height: 180,
                    child: _TrendChart(trend: trend, low: low, high: high, color: _m.color)
                  )
                ]
              )
            ),
          SectionTitle(
            context.tr('You can ask your doctor', 'ডাক্তারকে যা জিজ্ঞেস করতে পারেন', 'डॉक्टर से पूछें'),
            icon: Icons.record_voice_over_rounded,
            color: _m.color
          ),
          for (final q in (d['questions'] as List))
            EhCard(
              padding: const EdgeInsets.all(14),
              child: Row(
                children: [
                  const Icon(Icons.help_outline_rounded, color: EhColors.text3, size: 24),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      context.txt(q),
                      style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: EhColors.midnight)
                    )
                  )
                ]
              )
            )
        ]
      );
    }
  );
}

class _TrendChart extends StatelessWidget {
  const _TrendChart({required this.trend, required this.low, required this.high, required this.color});
  final List<Json> trend;
  final double? low, high;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final vals = [for (final p in trend) (p['value'] as num).toDouble()];
    var minY = [...vals, ?low].reduce((a, b) => a < b ? a : b);
    var maxY = [...vals, ?high].reduce((a, b) => a > b ? a : b);
    final pad = (maxY - minY) * 0.25 + 0.5;
    minY -= pad;
    maxY += pad;
    return LineChart(
      LineChartData(
        minY: minY,
        maxY: maxY,
        gridData: FlGridData(
          drawVerticalLine: false,
          getDrawingHorizontalLine: (_) => const FlLine(color: EhColors.line, strokeWidth: 1)
        ),
        borderData: FlBorderData(show: false),
        rangeAnnotations: low != null && high != null
            ? RangeAnnotations(
                horizontalRangeAnnotations: [HorizontalRangeAnnotation(y1: low!, y2: high!, color: const Color(0xFFBFE3CF).withValues(alpha: 0.5))]
              )
            : null,
        titlesData: FlTitlesData(
          topTitles: const AxisTitles(),
          rightTitles: const AxisTitles(),
          leftTitles: const AxisTitles(),
          bottomTitles: AxisTitles(
            sideTitles: SideTitles(
              showTitles: true,
              reservedSize: 26,
              interval: 1,
              getTitlesWidget: (v, _) {
                final i = v.round();
                if (i < 0 || i >= trend.length || v != i.toDouble()) return const SizedBox.shrink();
                return Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text(context.txt(trend[i]['label']), style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600))
                );
              }
            )
          )
        ),
        lineTouchData: const LineTouchData(enabled: false),
        lineBarsData: [
          LineChartBarData(
            spots: [for (var i = 0; i < vals.length; i++) FlSpot(i.toDouble(), vals[i])],
            isCurved: false,
            color: color,
            barWidth: 2.5,
            dotData: FlDotData(
              getDotPainter: (s, _, _, i) => FlDotCirclePainter(
                radius: i == vals.length - 1 ? 5.5 : 4,
                color: i == vals.length - 1 ? EhColors.critical : color,
                strokeColor: Colors.white,
                strokeWidth: 2
              )
            ),
            belowBarData: BarAreaData(show: false)
          )
        ],
        showingTooltipIndicators: const [],
        extraLinesData: const ExtraLinesData(horizontalLines: [])
      )
    );
  }
}

// ============================================================================ A04 Q&A
class QuestionsScreen extends StatefulWidget {
  const QuestionsScreen({super.key, required this.reportId, required this.testId, this.labTestId, ReportsRepository? repo}) : _repo = repo;
  final String reportId, testId;
  final String? labTestId;
  final ReportsRepository? _repo;
  ReportsRepository get repo => _repo ?? repos.reports;

  @override
  State<QuestionsScreen> createState() => _QuestionsScreenState();
}

class _QuestionsScreenState extends State<QuestionsScreen> {
  int open = 0;

  @override
  Widget build(BuildContext context) => Loader<Json>(
    key: ValueKey(context.lang),
    load: () => widget.repo.questions((widget.labTestId ?? '').isEmpty ? widget.testId : widget.labTestId!, context.lang),
    builder: (context, d, live, _) {
      final items = (d['items'] as List).cast<Json>();
      return ModulePage(
        module: _m,
        live: live,
        showLang: true,
        title: context.tr('Questions and answers', 'প্রশ্ন ও উত্তর', 'सवाल और जवाब'),
        subtitle: context.txt(ReportsRepository.hb),
        bottom: FilledButton.icon(
          onPressed: () => callNumber(context, '${d['lab_phone']}'),
          icon: const Icon(Icons.call_rounded),
          label: Text(context.tr('Call the lab', 'ল্যাবে ফোন করুন', 'लैब को कॉल करें'))
        ),
        children: [
          Row(
            children: [
              Icon(Icons.verified_rounded, color: _m.color),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  context.tr(
                    "Answers from the lab's approved list. Nothing new is written here.",
                    'উত্তরগুলো প্যাথলজিস্টের অনুমোদিত তালিকা থেকে। এখানে নতুন কিছু লেখা হয় না।',
                    'उत्तर लैब की स्वीकृत सूची से हैं।'
                  ),
                  style: Theme.of(context).textTheme.bodySmall
                )
              )
            ]
          ),
          for (var i = 0; i < items.length; i++) _qa(context, items[i], i, d),
          Text(
            context.tr(
              'Other questions? Ask your doctor or call the lab.',
              'অন্য প্রশ্ন থাকলে ডাক্তারকে জিজ্ঞেস করুন, অথবা ল্যাবে ফোন করুন।',
              'और सवाल? डॉक्टर से पूछें या लैब को कॉल करें।'
            ),
            textAlign: TextAlign.center
          )
        ]
      );
    }
  );

  Widget _qa(BuildContext context, Json x, int i, Json d) {
    final on = i == open;
    final colors = [EhColors.violet, EhColors.pink, EhColors.amber, EhColors.teal, EhColors.sky];
    final c = colors[i % colors.length];
    return EhCard(
      onTap: () => setState(() => open = on ? -1 : i),
      border: on ? c : null,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              IconTile(Icons.help_rounded, color: c, size: 40),
              const SizedBox(width: 12),
              Expanded(child: Text(context.txt(x['q']), style: ehHeading(17))),
              Icon(on ? Icons.expand_less_rounded : Icons.expand_more_rounded, size: 28)
            ]
          ),
          if (on) ...[
            const SizedBox(height: 10),
            Text(context.txt(x['a']), style: const TextStyle(fontSize: 16, height: 1.45, color: EhColors.midnight)),
            const SizedBox(height: 10),
            Row(
              children: [
                FilledButton.tonalIcon(
                  style: FilledButton.styleFrom(
                    minimumSize: const Size(44, 44),
                    backgroundColor: EhColors.cobaltTint,
                    foregroundColor: EhColors.cobaltText
                  ),
                  onPressed: () => toast(context, context.tr('Playing the answer', 'উত্তর শোনানো হচ্ছে', 'उत्तर चल रहा है'), icon: Icons.volume_up_rounded),
                  icon: const Icon(Icons.volume_up_rounded),
                  label: Text(context.tr('Listen', 'শুনুন', 'सुनें'))
                ),
                const SizedBox(width: 8),
                Expanded(child: SourceChip(context.txt(d['approver']), icon: Icons.verified_user_rounded))
              ]
            )
          ]
        ]
      )
    );
  }
}

// ============================================================================ A05 family members
class FamilyMembersScreen extends StatefulWidget {
  const FamilyMembersScreen({super.key, ReportsRepository? repo}) : _repo = repo;
  final ReportsRepository? _repo;
  ReportsRepository get repo => _repo ?? repos.reports;

  @override
  State<FamilyMembersScreen> createState() => _FamilyMembersScreenState();
}

class _FamilyMembersScreenState extends State<FamilyMembersScreen> {
  int viewing = 0;

  String _rel(BuildContext c, Json p, int i) {
    if (p['relation'] == 'self') return c.tr('Me', 'আমি', 'मैं');
    return c.tr('Family', 'পরিবার', 'परिवार');
  }

  @override
  Widget build(BuildContext context) => Loader<List<Json>>(
    load: widget.repo.profiles,
    builder: (context, list, live, reload) => ModulePage(
      module: _m,
      live: live,
      showLang: true,
      title: context.tr('Family', 'পরিবার', 'परिवार'),
      subtitle: context.tr('Whose reports to see', 'কার রিপোর্ট দেখবেন', 'किसकी रिपोर्ट देखें'),
      bottom: FilledButton.icon(
        onPressed: () => _add(context),
        icon: const Icon(Icons.group_add_rounded),
        label: Text(context.tr('Add a member', 'সদস্য যোগ করুন', 'सदस्य जोड़ें'))
      ),
      children: [
        for (var i = 0; i < list.length; i++)
          EhCard(
            border: i == viewing ? EhColors.cobalt : null,
            onTap: () {
              setState(() => viewing = i);
              context.go('/reports');
            },
            child: Row(
              children: [
                InitialsAvatar('${list[i]['name']}'.substring(0, 1), color: [EhColors.pink, EhColors.sky, EhColors.amber, EhColors.green][i % 4], size: 48),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('${list[i]['name']}', style: ehHeading(18)),
                      Text(
                        '${_rel(context, list[i], i)} · ${context.n(list[i]['age'])} ${context.tr('yrs', 'বছর', 'वर्ष')}',
                        style: const TextStyle(color: EhColors.text3)
                      ),
                      const SizedBox(height: 6),
                      if (i == viewing)
                        StatusChip(context.tr('Viewing now', 'এখন দেখছেন', 'अभी देख रहे हैं'), tone: Tone.info, icon: Icons.visibility_rounded)
                      else if ((list[i]['new_reports'] as num) > 0)
                        StatusChip(
                          '${context.n(list[i]['new_reports'])} ${context.tr('new', 'টি নতুন', 'नई')}',
                          tone: Tone.watch,
                          icon: Icons.fiber_new_rounded
                        )
                      else if ((list[i]['reports'] as num) == 0)
                        StatusChip(context.tr('No reports', 'রিপোর্ট নেই', 'रिपोर्ट नहीं'), tone: Tone.neutral)
                      else
                        StatusChip(
                          '${context.n(list[i]['reports'])} ${context.tr('reports', 'টি রিপোর্ট', 'रिपोर्ट')}',
                          tone: Tone.good,
                          icon: Icons.description_rounded
                        )
                    ]
                  )
                ),
                const Icon(Icons.chevron_right_rounded)
              ]
            )
          ),
        EhCard(
          color: EhColors.cobaltTint,
          child: Row(
            children: [
              const Icon(Icons.lock_rounded, color: EhColors.cobaltText),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  context.tr(
                    'A code goes to the new member’s phone. Their reports come only after they confirm.',
                    'নতুন সদস্যের ফোনে কোড যাবে। কোড দিলে তবেই তাঁর রিপোর্ট আসবে।',
                    'नए सदस्य के फ़ोन पर कोड जाएगा।'
                  )
                )
              )
            ]
          )
        )
      ]
    )
  );

  Future<void> _add(BuildContext context) => showEhSheet(context, _AddMemberSheet(repo: widget.repo));
}

class _AddMemberSheet extends StatefulWidget {
  const _AddMemberSheet({required this.repo});
  final ReportsRepository repo;

  @override
  State<_AddMemberSheet> createState() => _AddMemberSheetState();
}

class _AddMemberSheetState extends State<_AddMemberSheet> {
  final name = TextEditingController(), phone = TextEditingController(), code = TextEditingController();
  bool sent = false;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
    child: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            IconTile(Icons.group_add_rounded, color: _m.color, size: 44),
            const SizedBox(width: 10),
            Text(context.tr('Add a member', 'সদস্য যোগ করুন', 'सदस्य जोड़ें'), style: ehHeading(21))
          ]
        ),
        const SizedBox(height: 14),
        TextField(
          controller: name,
          decoration: InputDecoration(prefixIcon: const Icon(Icons.person_rounded), labelText: context.tr('Name', 'নাম', 'नाम'))
        ),
        const SizedBox(height: 10),
        TextField(
          controller: phone,
          keyboardType: TextInputType.phone,
          decoration: InputDecoration(prefixIcon: const Icon(Icons.phone_rounded), labelText: context.tr('Their phone', 'তাঁর ফোন নম্বর', 'उनका फ़ोन'))
        ),
        if (sent) ...[
          const SizedBox(height: 10),
          TextField(
            controller: code,
            keyboardType: TextInputType.number,
            maxLength: 6,
            decoration: InputDecoration(
              prefixIcon: const Icon(Icons.pin_rounded),
              labelText: context.tr('Code from their phone', 'তাঁর ফোনে আসা কোড', 'उनके फ़ोन का कोड')
            )
          )
        ],
        const SizedBox(height: 12),
        FilledButton(
          onPressed: () async {
            if (!sent) {
              await widget.repo.addFamily(name.text, phone.text);
              setState(() => sent = true);
            } else {
              final ok = await widget.repo.confirmFamily(phone.text, code.text);
              if (!context.mounted) return;
              Navigator.pop(context);
              actionResult(context, ok, context.tr('Member added', 'সদস্য যোগ হয়েছে', 'सदस्य जोड़ा गया'));
            }
          },
          child: Text(sent ? context.tr('Confirm', 'নিশ্চিত করুন', 'पुष्टि करें') : context.tr('Send code', 'কোড পাঠান', 'कोड भेजें'))
        )
      ]
    )
  );
}

// ============================================================================ A06 share with my doctor
class ShareScreen extends StatefulWidget {
  const ShareScreen({super.key, required this.reportId, ReportsRepository? repo}) : _repo = repo;
  final String reportId;
  final ReportsRepository? _repo;
  ReportsRepository get repo => _repo ?? repos.reports;

  @override
  State<ShareScreen> createState() => _ShareScreenState();
}

class _ShareScreenState extends State<ShareScreen> {
  bool closed = false;

  @override
  Widget build(BuildContext context) => Loader<Json>(
    load: () => widget.repo.createShare(widget.reportId),
    builder: (context, d, live, _) {
      final exp = DateTime.tryParse('${d['expires_at']}')?.toLocal();
      final opened = (d['opened'] as List).cast<Json>();
      return ModulePage(
        module: _m,
        live: live,
        showLang: true,
        icon: Icons.qr_code_2_rounded,
        title: context.tr('Show my doctor', 'ডাক্তারকে রিপোর্ট দেখান', 'डॉक्टर को दिखाएँ'),
        subtitle: context.tr('No app needed for the doctor', 'ডাক্তারের অ্যাপ লাগবে না', 'डॉक्टर को ऐप नहीं चाहिए'),
        bottom: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            FilledButton.icon(
              style: FilledButton.styleFrom(backgroundColor: const Color(0xFF128C4A), minimumSize: const Size.fromHeight(52)),
              onPressed: closed
                  ? null
                  : () => toast(context, context.tr('Opening WhatsApp', 'হোয়াটসঅ্যাপ খুলছে', 'व्हाट्सऐप खुल रहा है'), icon: Icons.send_rounded),
              icon: const Icon(Icons.chat_rounded),
              label: Text(context.tr('Send on WhatsApp', 'হোয়াটসঅ্যাপে পাঠান', 'व्हाट्सऐप पर भेजें'))
            ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              style: OutlinedButton.styleFrom(foregroundColor: EhColors.critical, minimumSize: const Size.fromHeight(52)),
              onPressed: closed
                  ? null
                  : () async {
                      setState(() => closed = true);
                      final ok = await widget.repo.closeShare('${d['id']}');
                      if (context.mounted) actionResult(context, ok, context.tr('Link closed', 'লিংক বন্ধ হয়েছে', 'लिंक बंद'));
                    },
              icon: const Icon(Icons.link_off_rounded),
              label: Text(context.tr('Close the link now', 'লিংক এখনই বন্ধ করুন', 'लिंक अभी बंद करें'))
            )
          ]
        ),
        children: [
          EhCard(
            child: Column(
              children: [
                Opacity(
                  opacity: closed ? 0.15 : 1,
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(EhSpace.radius),
                      border: Border.all(color: EhColors.line, width: 1)
                    ),
                    child: QrImageView(
                      data: '${d['url']}',
                      size: 190,
                      eyeStyle: const QrEyeStyle(color: EhColors.midnight, eyeShape: QrEyeShape.square),
                      dataModuleStyle: const QrDataModuleStyle(color: EhColors.midnight, dataModuleShape: QrDataModuleShape.square)
                    )
                  )
                ),
                const SizedBox(height: 12),
                closed
                    ? StatusChip(context.tr('Link closed', 'লিংক বন্ধ', 'लिंक बंद'), tone: Tone.neutral, icon: Icons.link_off_rounded, big: true)
                    : StatusChip(
                        '${context.tr('Open until', 'চালু থাকবে', 'चालू रहेगा')} ${exp == null ? '' : context.n('${exp.day}/${exp.month} ${exp.hour.toString().padLeft(2, '0')}:${exp.minute.toString().padLeft(2, '0')}')}',
                        tone: Tone.good,
                        icon: Icons.timer_rounded,
                        big: true
                      ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        '${d['url']}',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(color: EhColors.text2, fontWeight: FontWeight.w600)
                      )
                    ),
                    TextButton.icon(
                      onPressed: closed
                          ? null
                          : () {
                              Clipboard.setData(ClipboardData(text: '${d['url']}'));
                              toast(context, context.tr('Link copied', 'লিংক কপি হয়েছে', 'लिंक कॉपी'));
                            },
                      icon: const Icon(Icons.copy_rounded),
                      label: Text(context.tr('Copy', 'কপি', 'कॉपी'))
                    )
                  ]
                )
              ]
            )
          ),
          SectionTitle(context.tr('Who opened it', 'কে দেখেছেন', 'किसने देखा'), icon: Icons.visibility_rounded),
          if (opened.isEmpty) Text(context.tr('Nobody yet', 'এখনও কেউ না', 'अभी कोई नहीं'), style: Theme.of(context).textTheme.bodyMedium),
          for (final o in opened)
            EhCard(
              child: Row(
                children: [
                  const InitialsAvatar('SC', color: EhColors.teal),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('${o['name']}', style: ehHeading(16)),
                        Text(context.txt(o['time']), style: const TextStyle(color: EhColors.text3))
                      ]
                    )
                  ),
                  StatusChip(context.tr('Opened', 'খুলেছেন', 'खोला'), tone: Tone.good)
                ]
              )
            )
        ]
      );
    }
  );
}
