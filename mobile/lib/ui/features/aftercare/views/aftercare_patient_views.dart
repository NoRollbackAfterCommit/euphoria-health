import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/aftercare_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

const _m = EhModule.aftercare;

IconData _answerIcon(String key) => switch (key) {
      'yes' => Icons.thumb_up_alt_rounded,
      'no' => Icons.thumb_down_alt_rounded,
      'walking' || 'some' => Icons.directions_walk_rounded,
      _ => Icons.circle_outlined
    };

Color _answerColor(String key, int i) =>
    switch (key) { 'yes' => EhColors.green, 'no' => EhColors.rose, _ => [EhColors.amber, EhColors.sky, EhColors.violet][i % 3] };

// ============================================================================ A04 today's check-in
class CheckinScreen extends StatefulWidget {
  const CheckinScreen({super.key, required this.callId, required this.n, AftercareRepository? repo}) : _repo = repo;
  final String callId;
  final int n;
  final AftercareRepository? _repo;
  AftercareRepository get repo => _repo ?? repos.aftercare;

  @override
  State<CheckinScreen> createState() => _CheckinScreenState();
}

class _CheckinScreenState extends State<CheckinScreen> {
  String? chosen;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      key: ValueKey(context.lang),
      load: () => widget.repo.checkin(context.lang),
      builder: (context, d, live, _) {
        final qs = (d['questions'] as List).cast<Json>();
        final total = qs.length;
        final n = widget.n.clamp(1, total);
        final q = qs[n - 1];
        final answers = (q['answers'] as List).cast<Json>();
        final callId = '${d['call_id']}';
        return ModulePage(
            module: _m,
            live: live,
            showLang: true,
            icon: Icons.mark_chat_unread_rounded,
            title: context.tr("Today's check-in", 'আজকের খোঁজখবর', 'आज का हालचाल'),
            subtitle: context.tr('Meghna Hospital', 'মেঘনা হাসপাতাল', 'मेघना अस्पताल'),
            back: true,
            heroBottom: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('${context.tr('Question', 'প্রশ্ন', 'प्रश्न')} ${context.n(n)} / ${context.n(total)}',
                  style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 16)),
              const SizedBox(height: 8),
              Row(children: [
                for (var i = 1; i <= total; i++)
                  Expanded(
                      child: Container(
                          height: 8,
                          margin: const EdgeInsets.only(right: 5),
                          decoration:
                              BoxDecoration(color: i <= n ? Colors.white : Colors.white.withValues(alpha: 0.3), borderRadius: BorderRadius.circular(999))))
              ])
            ]),
            bottom: EmergencyButton(number: '${d['emergency']}'),
            children: [
              EhCard(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(context.txt(q['text']), style: ehHeading(24)),
                const SizedBox(height: 12),
                ListenButton(color: _m.color, label: context.tr('Hear the question', 'প্রশ্নটি শুনুন', 'प्रश्न सुनें'), duration: '0:08')
              ])),
              for (final (i, a) in answers.indexed)
                _AnswerButton(
                    label: context.txt(a['label']),
                    icon: _answerIcon('${a['key']}'),
                    color: _answerColor('${a['key']}', i),
                    selected: chosen == a['id'],
                    onTap: () async {
                      setState(() => chosen = '${a['id']}');
                      final r = await widget.repo.answer(callId, '${q['id']}', '${a['id']}');
                      if (!context.mounted) return;
                      if (r['is_red_flag'] == true) {
                        toast(context, context.tr('A nurse will call you soon.', 'একজন নার্স শিগগির ফোন করবেন।', 'नर्स जल्द कॉल करेंगी।'),
                            icon: Icons.support_agent_rounded, color: EhColors.amber);
                      }
                      await Future<void>.delayed(const Duration(milliseconds: 250));
                      if (!context.mounted) return;
                      if (n >= total) {
                        context.pushReplacement('/patient/checkin/$callId/done');
                      } else {
                        context.pushReplacement('/patient/checkin/$callId/question/${n + 1}');
                      }
                    }),
              Row(children: [
                if (n > 1)
                  Expanded(
                      child: OutlinedButton.icon(
                          onPressed: () => context.pushReplacement('/patient/checkin/$callId/question/${n - 1}'),
                          icon: const Icon(Icons.arrow_back_rounded),
                          label: Text(context.tr('Previous', 'আগের প্রশ্ন', 'पिछला')))),
                if (n > 1) const SizedBox(width: 10),
                Expanded(
                    child: OutlinedButton.icon(
                        onPressed: () => context.canPop() ? context.pop() : context.go('/family/home'),
                        icon: const Icon(Icons.schedule_rounded),
                        label: Text(context.tr('Answer later', 'পরে উত্তর দেব', 'बाद में'))))
              ]),
              Text(context.tr('If it is very bad, do not wait.', 'খুব কষ্ট হলে অপেক্ষা করবেন না।', 'बहुत तकलीफ़ हो तो इंतज़ार न करें।'),
                  textAlign: TextAlign.center, style: const TextStyle(color: EhColors.critical, fontWeight: FontWeight.w700, fontSize: 15.5))
            ]);
      });
}

class _AnswerButton extends StatelessWidget {
  const _AnswerButton({required this.label, required this.icon, required this.color, required this.selected, required this.onTap});
  final String label;
  final IconData icon;
  final Color color;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Material(
      color: selected ? color : Colors.white,
      borderRadius: BorderRadius.circular(22),
      child: InkWell(
          borderRadius: BorderRadius.circular(22),
          onTap: onTap,
          child: Container(
              constraints: const BoxConstraints(minHeight: 76),
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              decoration: BoxDecoration(borderRadius: BorderRadius.circular(22), border: Border.all(color: color, width: 2.4)),
              child: Row(children: [
                Container(
                    width: 52,
                    height: 52,
                    decoration: BoxDecoration(color: selected ? Colors.white.withValues(alpha: 0.25) : color.withValues(alpha: 0.14), shape: BoxShape.circle),
                    child: Icon(icon, size: 30, color: selected ? Colors.white : color)),
                const SizedBox(width: 14),
                Expanded(child: Text(label, style: ehHeading(22, color: selected ? Colors.white : EhColors.midnight))),
                if (selected) const Icon(Icons.check_circle_rounded, color: Colors.white, size: 30)
              ]))));
}

// ============================================================================ A07 all answers received
class CheckinDoneScreen extends StatelessWidget {
  const CheckinDoneScreen({super.key, required this.callId, AftercareRepository? repo}) : _repo = repo;
  final String callId;
  final AftercareRepository? _repo;
  AftercareRepository get repo => _repo ?? repos.aftercare;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => repo.checkinDone(callId),
      builder: (context, d, live, _) => ModulePage(
              module: _m,
              live: live,
              showLang: true,
              back: false,
              icon: Icons.mark_chat_read_rounded,
              title: context.tr('All answers received, thank you', 'সব উত্তর পেয়েছি, ধন্যবাদ', 'सभी उत्तर मिल गए, धन्यवाद'),
              subtitle: context.tr("Today's check-in", 'আজকের খোঁজখবর', 'आज का हालचाल'),
              gradient: const LinearGradient(colors: [Color(0xFF0C7A4D), EhColors.green, EhColors.teal]),
              bottom: EmergencyButton(number: '${d['emergency']}'),
              children: [
                Center(
                    child: Container(
                        width: 130,
                        height: 130,
                        decoration: BoxDecoration(shape: BoxShape.circle, color: EhColors.goodTint, border: Border.all(color: EhColors.green, width: 4)),
                        child: const Icon(Icons.favorite_rounded, color: EhColors.pink, size: 70))),
                Text(
                    context.tr('A nurse at Meghna Hospital will read your answers.', 'আপনার উত্তর মেঘনা হাসপাতালের একজন নার্স দেখবেন।',
                        'मेघना अस्पताल की नर्स आपके उत्तर देखेंगी।'),
                    textAlign: TextAlign.center,
                    style: ehHeading(18)),
                SectionTitle(context.tr('What happens next', 'এরপর কী হবে', 'आगे क्या होगा'), icon: Icons.route_rounded, color: _m.color),
                EhCard(
                    child: Column(children: [
                  TimelineRow(
                      time: '',
                      title: context.tr('If needed, someone calls you today', 'দরকার হলে আজই হাসপাতাল থেকে ফোন আসবে', 'ज़रूरत हो तो आज कॉल आएगी'),
                      icon: Icons.call_rounded,
                      color: EhColors.green),
                  TimelineRow(
                      time: '',
                      title: context.tr('Next check-in', 'পরের খোঁজ', 'अगला हालचाल'),
                      sub: context.date(d['next_call']),
                      icon: Icons.mark_chat_unread_rounded,
                      color: EhColors.amber),
                  TimelineRow(
                      time: '',
                      title: context.tr('Doctor visit', 'ডাক্তার দেখানো', 'डॉक्टर से मिलना'),
                      sub: context.date(d['visit']),
                      icon: Icons.medical_services_rounded,
                      color: EhColors.violet,
                      last: true)
                ])),
                FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: _m.color),
                    onPressed: () => context.go('/patient/plan'),
                    icon: const Icon(Icons.favorite_rounded),
                    label: Text(context.tr('See my plan', 'আমার প্ল্যান দেখুন', 'मेरी योजना देखें')))
              ]));
}

// ============================================================================ A05 my recovery plan
class RecoveryPlanScreen extends StatefulWidget {
  const RecoveryPlanScreen({super.key, AftercareRepository? repo}) : _repo = repo;
  final AftercareRepository? _repo;
  AftercareRepository get repo => _repo ?? repos.aftercare;

  @override
  State<RecoveryPlanScreen> createState() => _RecoveryPlanScreenState();
}

class _RecoveryPlanScreenState extends State<RecoveryPlanScreen> {
  final taken = <String>{};

  @override
  Widget build(BuildContext context) => Loader<Json>(
      key: ValueKey(context.lang),
      load: () => widget.repo.plan(context.lang),
      builder: (context, d, live, _) {
        final meds = (d['medicines'] as List).cast<Json>();
        final appt = d['appointment'] as Json?;
        final doneCount = meds.where((m) => m['status'] == 'taken' || taken.contains(m['key'])).length;
        return ModulePage(
            module: _m,
            live: live,
            back: false,
            showLang: true,
            title: context.tr('My recovery plan', 'আমার সেরে ওঠার প্ল্যান', 'मेरी रिकवरी योजना'),
            subtitle: context.txt(d['day']),
            stats: [
              HeroStat('${context.n(doneCount)}/${context.n(meds.length)}', context.tr('medicines', 'ওষুধ', 'दवा'), icon: Icons.medication_rounded)
            ],
            actions: [
              HeroAction(Icons.phone_missed_rounded, tooltip: 'Missed call', onTap: () => context.push('/patient/missed-call'))
            ],
            children: [
              SectionTitle(context.tr("Today's medicines", 'আজকের ওষুধ', 'आज की दवाएँ'), icon: Icons.medication_rounded, color: _m.color),
              Row(children: [for (final m in meds) Expanded(child: _medTile(context, m))]),
              Text(
                  context.tr('How much to take is written on your discharge paper.', 'কতটা খাবেন তা ছুটির কাগজে লেখা আছে।',
                      'कितनी लेनी है, छुट्टी के कागज़ पर लिखा है।'),
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodySmall),
              if (appt != null)
                EhCard(
                    strip: EhColors.violet,
                    onTap: () => toast(context, context.txt(appt['place']), icon: Icons.event_rounded),
                    child: Row(children: [
                      _dateBlock(context, '${appt['date']}'),
                      const SizedBox(width: 14),
                      Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(context.tr('Next doctor visit', 'পরের ডাক্তার দেখানো', 'अगली डॉक्टर विज़िट'),
                            style: const TextStyle(color: EhColors.text3, fontWeight: FontWeight.w600)),
                        Text(context.txt(appt['time']), style: ehHeading(18)),
                        Text(context.txt(appt['place']), style: const TextStyle(color: EhColors.text2)),
                        const SizedBox(height: 4),
                        StatusChip(context.tr('Confirmed', 'নিশ্চিত', 'पक्का'), tone: Tone.good)
                      ]))
                    ])),
              SectionTitle(context.tr('Do not wait if you have', 'এগুলো হলে দেরি করবেন না', 'ये हों तो देर न करें'),
                  icon: Icons.warning_rounded, color: EhColors.critical),
              GridView.count(
                  crossAxisCount: 2,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  mainAxisSpacing: 10,
                  crossAxisSpacing: 10,
                  childAspectRatio: 1.6,
                  children: [
                    for (final (i, s) in (d['signs'] as List).indexed)
                      Container(
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                              color: EhColors.criticalTint,
                              borderRadius: BorderRadius.circular(18),
                              border: Border.all(color: EhColors.rose.withValues(alpha: 0.4))),
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Icon([Icons.air_rounded, Icons.thermostat_rounded, Icons.monitor_heart_rounded, Icons.healing_rounded][i % 4],
                                color: EhColors.critical, size: 30),
                            const Spacer(),
                            Text(context.txt(s),
                                maxLines: 2,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15.5, color: EhColors.midnight))
                          ]))
                  ]),
              EmergencyButton(number: '${d['emergency']}', label: context.tr('Call emergency', 'জরুরি ফোন করুন', 'आपात कॉल करें'))
            ]);
      });

  Widget _medTile(BuildContext context, Json m) {
    final st = taken.contains(m['key']) ? 'taken' : '${m['status']}';
    final (tone, word, color) = switch (st) {
      'taken' => (Tone.good, context.tr('Taken', 'খাওয়া হয়েছে', 'ले ली'), EhColors.green),
      'due_now' => (Tone.watch, context.tr('Due now', 'এখন খান', 'अभी लें'), EhColors.amber),
      _ => (Tone.neutral, context.tr('Later', 'বাকি', 'बाद में'), EhColors.sky)
    };
    final icon = switch ('${m['key']}') { 'morning' => Icons.wb_sunny_rounded, 'afternoon' => Icons.wb_twilight_rounded, _ => Icons.nightlight_round };
    return Padding(
        padding: const EdgeInsets.only(right: 8),
        child: Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: st == 'due_now' ? EhColors.amber : EhColors.line, width: st == 'due_now' ? 2.2 : 1)),
            child: Column(children: [
              IconTile(icon, color: color, size: 46),
              const SizedBox(height: 6),
              Text(context.txt(m['when']), style: ehHeading(16)),
              Text('${context.n((m['names'] as List).length)} ${context.tr('pills', 'টি', 'गोली')}',
                  style: const TextStyle(color: EhColors.text3, fontSize: 13)),
              const SizedBox(height: 6),
              if (st == 'due_now')
                SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                        style: FilledButton.styleFrom(backgroundColor: EhColors.amber, minimumSize: const Size(44, 44), padding: EdgeInsets.zero),
                        onPressed: () async {
                          setState(() => taken.add('${m['key']}'));
                          final ok = await widget.repo.medicineTaken('${m['key']}');
                          if (context.mounted) actionResult(context, ok, context.tr('Marked as taken', 'খেয়েছি', 'ले ली'));
                        },
                        child: Text(context.tr('Taken', 'খেয়েছি', 'ले ली'))))
              else
                StatusChip(word, tone: tone)
            ])));
  }

  Widget _dateBlock(BuildContext context, String iso) {
    final d = DateTime.tryParse(iso);
    return Container(
        width: 64,
        padding: const EdgeInsets.symmetric(vertical: 8),
        decoration: BoxDecoration(gradient: const LinearGradient(colors: [EhColors.violet, EhColors.pink]), borderRadius: BorderRadius.circular(16)),
        child: Column(children: [
          Text(context.n(d?.day ?? '-'), style: ehHeading(26, color: Colors.white, weight: FontWeight.w700)),
          Text(context.tr('Dec', 'ডিসে', 'दिसं'), style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700))
        ]));
  }
}

// ============================================================================ A06 you missed our call
class MissedCallScreen extends StatefulWidget {
  const MissedCallScreen({super.key, AftercareRepository? repo}) : _repo = repo;
  final AftercareRepository? _repo;
  AftercareRepository get repo => _repo ?? repos.aftercare;

  @override
  State<MissedCallScreen> createState() => _MissedCallScreenState();
}

class _MissedCallScreenState extends State<MissedCallScreen> {
  int slot = 1;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: widget.repo.missedCall,
      builder: (context, d, live, _) {
        final slots = (d['slots'] as List).cast<Json>();
        return ModulePage(
            module: _m,
            live: live,
            showLang: true,
            icon: Icons.phone_missed_rounded,
            title: context.tr('We could not reach you today', 'আজ আপনাকে ফোনে পাইনি', 'आज आपसे बात नहीं हो पाई'),
            subtitle: '${context.tr('The hospital called at', 'হাসপাতাল থেকে ফোন করা হয়েছিল', 'अस्पताल ने कॉल किया')} ${context.txt(d['called_at'])}',
            gradient: const LinearGradient(colors: [Color(0xFFBE185D), EhColors.pink, EhColors.amber]),
            bottom: Column(mainAxisSize: MainAxisSize.min, children: [
              FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size.fromHeight(54)),
                  onPressed: () async {
                    final ok = await widget.repo.askForCall('${d['call_id']}', '${slots[slot]['key']}');
                    if (context.mounted) {
                      actionResult(context, ok, '${context.tr('We will call at', 'এই সময়ে ফোন আসবে', 'इस समय कॉल आएगी')}: ${context.txt(slots[slot]['label'])}');
                    }
                  },
                  icon: const Icon(Icons.phone_callback_rounded),
                  label: Text(context.tr('Call me at this time', 'এই সময়ে ফোন করুন', 'इस समय कॉल करें'))),
              const SizedBox(height: 8),
              OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(52)),
                  onPressed: () => context.push('/patient/checkin/${d['call_id']}/question/1'),
                  icon: const Icon(Icons.touch_app_rounded),
                  label: Text(context.tr('Answer now instead', 'ফোন নয়, এখনই উত্তর দেব', 'अभी उत्तर दूँगा')))
            ]),
            children: [
              SectionTitle(context.tr('Choose a time', 'একটা সময় বেছে নিন', 'समय चुनें'), icon: Icons.schedule_rounded, color: _m.color),
              GridView.count(
                  crossAxisCount: 2,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  mainAxisSpacing: 10,
                  crossAxisSpacing: 10,
                  childAspectRatio: 1.7,
                  children: [
                    for (var i = 0; i < slots.length; i++)
                      InkWell(
                          borderRadius: BorderRadius.circular(20),
                          onTap: () => setState(() => slot = i),
                          child: AnimatedContainer(
                              duration: const Duration(milliseconds: 180),
                              padding: const EdgeInsets.all(12),
                              decoration: BoxDecoration(
                                  color: slot == i ? _m.color : Colors.white,
                                  borderRadius: BorderRadius.circular(20),
                                  border: Border.all(color: slot == i ? _m.color : EhColors.line, width: 2)),
                              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                Icon([Icons.wb_sunny_rounded, Icons.wb_twilight_rounded, Icons.nights_stay_rounded, Icons.event_rounded][i % 4],
                                    color: slot == i ? Colors.white : _m.color, size: 28),
                                const Spacer(),
                                Text(context.txt(slots[i]['label']), style: ehHeading(17, color: slot == i ? Colors.white : EhColors.midnight))
                              ])))
                  ]),
              EhCard(
                  child: Row(children: [
                const IconTile(Icons.phone_in_talk_rounded, color: EhColors.green, size: 44),
                const SizedBox(width: 12),
                Expanded(
                    child: Text(context.tr('The call comes from [PHONE].', 'ফোন আসবে [PHONE] নম্বর থেকে।', 'कॉल [PHONE] से आएगी।'),
                        style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w600)))
              ]))
            ]);
      });
}
