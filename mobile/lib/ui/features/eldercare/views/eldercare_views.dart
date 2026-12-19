import 'package:fl_chart/fl_chart.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/eldercare_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

const _m = EhModule.eldercare;

EldercareRepository get _repo => repos.eldercare;

Widget _notice(BuildContext context) => Row(children: [
      const Icon(Icons.videocam_off_rounded, color: EhColors.text3, size: 18),
      const SizedBox(width: 6),
      Expanded(
          child: Text(
              context.tr('No cameras in the home. Sensors only notice movement.', 'ঘরে কোনো ক্যামেরা নেই। সেন্সর শুধু নড়াচড়া বোঝে।',
                  'घर में कोई कैमरा नहीं। सेंसर सिर्फ़ हलचल पहचानते हैं।'),
              style: const TextStyle(color: EhColors.text3, fontSize: 13)))
    ]);

Widget _callDadu(BuildContext context, String phone, {bool outlined = false}) {
  final label = Text(context.tr('Call Dadu', 'দাদুকে ফোন করুন', 'दादू को फ़ोन करें'));
  return outlined
      ? OutlinedButton.icon(onPressed: () => callNumber(context, phone), icon: const Icon(Icons.call_rounded), label: label)
      : FilledButton.icon(
          style: FilledButton.styleFrom(backgroundColor: _m.color),
          onPressed: () => callNumber(context, phone),
          icon: const Icon(Icons.call_rounded),
          label: label);
}

// ============================================================================ A01 home today / A07 paused / A09 offline
class ElderHomeScreen extends StatelessWidget {
  const ElderHomeScreen({super.key, this.state});
  final String? state;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      key: ValueKey(state),
      load: () => _repo.home(state),
      builder: (context, d, live, reload) => switch ('${d['state']}') {
            'paused' => _paused(context, d, live),
            'offline' => _offline(context, d, live, reload),
            _ => _today(context, d, live, reload)
          });

  List<Widget> _tiles(BuildContext context) => [
        GridView.count(
            crossAxisCount: 4,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 8,
            crossAxisSpacing: 8,
            childAspectRatio: 0.78,
            children: [
              BigTile(
                  icon: Icons.insights_rounded,
                  label: context.tr('Summary', 'সারাংশ', 'सारांश'),
                  color: EhColors.violet,
                  onTap: () => context.push('/eldercare/summary/yesterday')),
              BigTile(
                  icon: Icons.medication_rounded,
                  label: context.tr('Medicines', 'ওষুধ', 'दवाएँ'),
                  color: EhColors.pink,
                  onTap: () => context.push('/eldercare/medicines')),
              BigTile(
                  icon: Icons.contact_phone_rounded,
                  label: context.tr('Contacts', 'যোগাযোগ', 'संपर्क'),
                  color: EhColors.amber,
                  onTap: () => context.push('/eldercare/contacts')),
              BigTile(
                  icon: Icons.sensors_rounded,
                  label: context.tr('Sensors', 'সেন্সর', 'सेंसर'),
                  color: EhColors.teal,
                  onTap: () => context.push('/eldercare/sensors'))
            ])
      ];

  Widget _today(BuildContext context, Json d, bool live, VoidCallback reload) {
    final alertId = d['open_alert'] as String?;
    final taken = d['meds_taken'] as int, total = d['meds_total'] as int;
    final activity = (d['activity'] as List).cast<int>();
    return ModulePage(
        module: _m,
        live: live,
        showLang: true,
        back: false,
        icon: Icons.home_rounded,
        title: context.tr("Dadu's home today", 'আজ দাদুর বাড়ি', 'आज दादू का घर'),
        subtitle: '${d['resident']}, ${d['address']}',
        onRefresh: () async => reload(),
        heroBottom: Row(children: [
          Container(
              width: 56,
              height: 56,
              decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle),
              child: Icon(alertId != null ? Icons.warning_rounded : Icons.check_rounded, color: alertId != null ? EhColors.critical : EhColors.good, size: 34)),
          const SizedBox(width: 12),
          Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(
                alertId != null
                    ? context.tr('Needs you now', 'এখনই দেখুন', 'अभी देखें')
                    : context.tr('Up and moving about', 'উঠেছেন, চলাফেরা করছেন', 'उठे हैं, चल-फिर रहे हैं'),
                style: ehHeading(19, color: Colors.white)),
            const SizedBox(height: 4),
            StatusChip(
                alertId != null ? context.tr('Possible fall', 'সম্ভাব্য পড়ে যাওয়া', 'संभावित गिरना') : context.tr('All well', 'সব ঠিক আছে', 'सब ठीक है'),
                tone: alertId != null ? Tone.critical : Tone.good,
                big: true)
          ]))
        ]),
        bottom: _callDadu(context, '${d['phone']}'),
        children: [
          if (alertId != null)
            EhCard(
                color: EhColors.criticalTint,
                border: EhColors.critical,
                onTap: () => context.push('/eldercare/alert/$alertId'),
                child: Row(children: [
                  const IconTile(Icons.personal_injury_rounded, color: EhColors.critical, size: 48),
                  const SizedBox(width: 12),
                  Expanded(
                      child: Text(context.tr('Dadu may have fallen. Open now.', 'দাদু হয়তো পড়ে গেছেন। এখনই খুলুন।', 'दादू शायद गिर गए। अभी खोलें।'),
                          style: ehHeading(17, color: EhColors.critical))),
                  const Icon(Icons.chevron_right_rounded, color: EhColors.critical)
                ])),
          EhCard(
              child: Row(children: [
            const IconTile(Icons.weekend_rounded, color: EhColors.sky, size: 52),
            const SizedBox(width: 12),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(
                  context.tr('Last movement: ${context.txt(d['last_room'])}', 'শেষ নড়াচড়া: ${context.txt(d['last_room'])}',
                      'आख़िरी हलचल: ${context.txt(d['last_room'])}'),
                  style: ehHeading(17)),
              Text(
                  context.tr(
                      '${d['last_mins']} min ago. Woke at ${d['woke']} am.',
                      '${context.n(d['last_mins'])} মিনিট আগে। আজ সকাল ${context.n(d['woke'])}-এ উঠেছেন।',
                      '${d['last_mins']} मिनट पहले। सुबह ${d['woke']} बजे उठे।'),
                  style: const TextStyle(color: EhColors.text3))
            ]))
          ])),
          EhCard(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text(context.tr('Movement today', 'আজকের চলাফেরা', 'आज की हलचल'), style: ehHeading(15))),
              Text(context.tr('from midnight', 'রাত ১২টা থেকে', 'आधी रात से'), style: const TextStyle(color: EhColors.text3, fontSize: 12.5))
            ]),
            const SizedBox(height: 10),
            SizedBox(
                height: 46,
                child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
                  for (final (h, v) in activity.indexed)
                    Expanded(
                        child: Container(
                            margin: const EdgeInsets.symmetric(horizontal: 1),
                            height: v == 0 ? 6 : 8 + v * 2.0,
                            decoration: BoxDecoration(
                                color: h < 6 ? EhColors.violet.withValues(alpha: 0.35) : (v == 0 ? EhColors.line : EhColors.sky),
                                borderRadius: BorderRadius.circular(4))))
                ])),
            const SizedBox(height: 6),
            Row(children: [
              ColorChip(context.tr('Sleep', 'ঘুম', 'नींद'), color: EhColors.violet, icon: Icons.bedtime_rounded),
              const SizedBox(width: 6),
              ColorChip(context.tr('Moving', 'চলাফেরা', 'हलचल'), color: EhColors.sky, icon: Icons.directions_walk_rounded)
            ])
          ])),
          Row(children: [
            Expanded(
                child: _MiniStat(
                    icon: Icons.bedtime_rounded,
                    color: EhColors.violet,
                    label: context.tr("Last night's sleep", 'কাল রাতের ঘুম', 'कल रात की नींद'),
                    value: context.n('${d['sleep']}').replaceAll('h', context.tr('h', 'ঘ', 'घं')).replaceAll('m', context.tr('m', 'মি', 'मि')),
                    sub: context.tr('Up once at night', 'রাতে একবার উঠেছিলেন', 'रात में एक बार उठे'))),
            const SizedBox(width: 10),
            Expanded(
                child: _MiniStat(
                    icon: Icons.medication_rounded,
                    color: EhColors.pink,
                    label: context.tr("Today's medicines", 'আজকের ওষুধ', 'आज की दवाएँ'),
                    value: '${context.n(taken)}/${context.n(total)}',
                    sub: context.tr('Next at ${d['next_med']} pm', 'পরেরটি দুপুর ${context.n(d['next_med'])}-এ', 'अगली दोपहर ${d['next_med']} बजे'),
                    ring: total == 0 ? 0 : taken / total))
          ]),
          EhCard(
              color: _m.tint,
              onTap: () => context.push('/eldercare/summary/yesterday'),
              child: Row(children: [
                IconTile(Icons.mark_email_read_rounded, color: _m.color, size: 44),
                const SizedBox(width: 12),
                Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(context.tr("Yesterday's summary is here", 'গতকালের সারাংশ এসেছে', 'कल का सारांश आ गया'), style: ehHeading(15)),
                  Text(context.tr('Like a usual day for Dadu', 'দাদুর স্বাভাবিক দিনের মতোই ছিল', 'दादू के आम दिन जैसा'),
                      style: const TextStyle(color: EhColors.text2))
                ])),
                const Icon(Icons.chevron_right_rounded)
              ])),
          ..._tiles(context),
          if (alertId == null)
            Row(children: [
              const Icon(Icons.notifications_off_rounded, color: EhColors.good, size: 20),
              const SizedBox(width: 6),
              Expanded(
                  child: Text(context.tr('No alerts today', 'আজ কোনো সতর্কবার্তা নেই', 'आज कोई अलर्ट नहीं'),
                      style: const TextStyle(color: EhColors.good, fontWeight: FontWeight.w700))),
              TextButton(
                  onPressed: () => context.push('/eldercare/alert/al-1/timeline'), child: Text(context.tr('Past alerts', 'আগের সতর্কবার্তা', 'पुराने अलर्ट')))
            ]),
          _notice(context)
        ]);
  }

  Widget _paused(BuildContext context, Json d, bool live) => ModulePage(
          module: _m,
          live: live,
          showLang: true,
          back: false,
          icon: Icons.pause_circle_rounded,
          title: context.tr('Monitoring is paused', 'নজর রাখা বন্ধ আছে', 'निगरानी रुकी है'),
          subtitle: '${d['resident']}, ${d['address']}',
          gradient: const LinearGradient(colors: [Color(0xFF475569), Color(0xFF64748B), EhColors.sky]),
          heroBottom: Text(
              context.tr('Dadu is taking a break until ${d['pause_until']} pm', 'দাদু সন্ধ্যা ${context.n(d['pause_until'])}টা পর্যন্ত বিরতি নিয়েছেন',
                  'दादू शाम ${d['pause_until']} बजे तक विराम पर हैं'),
              style: ehHeading(19, color: Colors.white)),
          bottom: _callDadu(context, '${d['phone']}'),
          children: [
            EhCard(
                child: Column(children: [
              Row(children: [
                Text(context.n('${d['pause_since']}'), style: ehHeading(16)),
                const SizedBox(width: 8),
                Expanded(
                    child: ClipRRect(
                        borderRadius: BorderRadius.circular(99),
                        child: const LinearProgressIndicator(value: 0.48, minHeight: 12, color: EhColors.sky, backgroundColor: EhColors.mist))),
                const SizedBox(width: 8),
                Text(context.n('${d['pause_until']}'), style: ehHeading(16))
              ]),
              const SizedBox(height: 8),
              StatusChip(context.txt(d['pause_left']), tone: Tone.info, icon: Icons.timelapse_rounded, big: true),
              const SizedBox(height: 8),
              Text(
                  context.tr(
                      'Dadu paused it himself at ${d['pause_since']} am by asking the home box. It starts again on its own.',
                      'দাদু নিজে সকাল ${context.n(d['pause_since'])}-এ বাক্সকে বলে এটা থামিয়েছেন। নির্দিষ্ট সময়ে নিজে থেকেই আবার চালু হবে।',
                      'दादू ने ख़ुद सुबह ${d['pause_since']} बजे बॉक्स से कहकर रोका। अपने-आप फिर चालू होगा।'),
                  style: const TextStyle(color: EhColors.text2))
            ])),
            _StillOn(
                icon: Icons.emergency_share_rounded,
                on: true,
                text: context.tr('Help button is on. You are told if he presses it.', 'সাহায্যের বোতাম চালু আছে। টিপলেই আপনাকে জানানো হবে।',
                    'मदद बटन चालू है। दबाने पर आपको बताया जाएगा।')),
            _StillOn(
                icon: Icons.medication_rounded, on: true, text: context.tr('Medicine reminders carry on', 'ওষুধ মনে করানো চলছে', 'दवा याद दिलाना जारी है')),
            _StillOn(
                icon: Icons.sensors_off_rounded,
                on: false,
                text: context.tr('Room sensors are not watching now', 'ঘরের সেন্সর এখন কিছু দেখছে না', 'कमरे के सेंसर अभी नहीं देख रहे')),
            _StillOn(
                icon: Icons.personal_injury_rounded,
                on: false,
                text: context.tr('No fall alerts during this time', 'পড়ে যাওয়ার সতর্কবার্তা এই সময়ে আসবে না', 'इस दौरान गिरने का अलर्ट नहीं आएगा')),
            Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(color: EhColors.cobaltTint, borderRadius: BorderRadius.circular(14)),
                child: Text(
                    context.tr(
                        "This is Dadu's own choice. Only he can end the break; it cannot be switched on from here.",
                        'এটা দাদুর নিজের সিদ্ধান্ত। বিরতি শুধু দাদুই শেষ করতে পারেন, এখান থেকে চালু করা যায় না।',
                        'यह दादू का अपना फ़ैसला है। विराम सिर्फ़ वही ख़त्म कर सकते हैं।'),
                    style: const TextStyle(color: EhColors.cobaltText, fontWeight: FontWeight.w600)))
          ]);

  Widget _offline(BuildContext context, Json d, bool live, VoidCallback reload) => ModulePage(
          module: _m,
          live: live,
          showLang: true,
          back: false,
          icon: Icons.wifi_off_rounded,
          title: context.tr('No internet at the home', 'বাড়িতে ইন্টারনেট নেই', 'घर पर इंटरनेट नहीं'),
          subtitle: '${d['resident']}, ${d['address']}',
          gradient: const LinearGradient(colors: [Color(0xFF92400E), EhColors.amber, Color(0xFFFCD34D)]),
          heroBottom: StatusChip(
              context.tr(
                  'Offline since ${d['offline_since']} am', 'অফলাইন, আজ সকাল ${context.n(d['offline_since'])} থেকে', 'ऑफ़लाइन, सुबह ${d['offline_since']} से'),
              tone: Tone.watch,
              icon: Icons.cloud_off_rounded,
              big: true),
          bottom: Row(children: [
            Expanded(child: _callDadu(context, '${d['phone']}', outlined: true)),
            const SizedBox(width: 10),
            Expanded(
                child: FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: _m.color),
                    onPressed: () {
                      reload();
                      toast(context, context.tr('Still offline', 'এখনও অফলাইন', 'अभी भी ऑफ़लाइन'), icon: Icons.cloud_off_rounded, color: EhColors.amber);
                    },
                    icon: const Icon(Icons.refresh_rounded),
                    label: Text(context.tr('Try again', 'আবার চেষ্টা', 'फिर कोशिश'))))
          ]),
          children: [
            Text(
                context.tr(
                    "The home box is still working; only this app is not getting news. Alerts will come by SMS now.",
                    'বাড়ির বাক্স ঠিকই কাজ করছে, শুধু এই অ্যাপে খবর আসছে না। সতর্কবার্তা এখন এসএমএসে আসবে।',
                    'घर का बॉक्स काम कर रहा है, बस ऐप में ख़बर नहीं आ रही। अलर्ट अब SMS से आएँगे।'),
                style: const TextStyle(fontSize: 16, height: 1.45, color: EhColors.midnight)),
            EhCard(
                child: Row(children: [
              const IconTile(Icons.sms_rounded, color: EhColors.green, size: 48),
              const SizedBox(width: 12),
              Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(context.tr('SMS will come to this number', 'এসএমএস আসবে আপনার এই নম্বরে', 'SMS इस नंबर पर आएगा'),
                    style: const TextStyle(color: EhColors.text3)),
                Text('[PHONE]', style: ehHeading(18))
              ]))
            ])),
            _StillOn(
                icon: Icons.personal_injury_rounded,
                on: true,
                text: context.tr('Fall checks are running', 'পড়ে যাওয়ার পরীক্ষা চলছে', 'गिरने की जाँच चल रही है')),
            _StillOn(
                icon: Icons.emergency_share_rounded,
                on: true,
                text: context.tr('Help button and medicine reminders work', 'সাহায্যের বোতাম ও ওষুধ মনে করানো চলছে', 'मदद बटन और दवा याद दिलाना चालू')),
            EhCard(
                color: EhColors.mist,
                child: Row(children: [
                  const Icon(Icons.history_rounded, color: EhColors.text2),
                  const SizedBox(width: 10),
                  Expanded(
                      child: Text(
                          context.tr(
                              'App data up to ${d['offline_last']} am. Last news: movement in the kitchen.',
                              'অ্যাপের তথ্য সকাল ${context.n(d['offline_last'])} পর্যন্ত। শেষ খবর: রান্নাঘরে নড়াচড়া।',
                              'ऐप डेटा सुबह ${d['offline_last']} तक। आख़िरी ख़बर: रसोई में हलचल।'),
                          style: const TextStyle(color: EhColors.text2)))
                ]))
          ]);
}

class _MiniStat extends StatelessWidget {
  const _MiniStat({required this.icon, required this.color, required this.label, required this.value, required this.sub, this.ring});
  final IconData icon;
  final Color color;
  final String label, value, sub;
  final double? ring;

  @override
  Widget build(BuildContext context) => EhCard(
      padding: const EdgeInsets.all(14),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          IconTile(icon, color: color, size: 36, soft: true),
          const Spacer(),
          if (ring != null) ProgressRing(value: ring!, color: color, size: 36, stroke: 5)
        ]),
        const SizedBox(height: 8),
        Text(label, style: const TextStyle(color: EhColors.text3, fontSize: 12.5, fontWeight: FontWeight.w600)),
        Text(value, style: ehHeading(22, weight: FontWeight.w700)),
        Text(sub, style: const TextStyle(color: EhColors.text2, fontSize: 12.5))
      ]));
}

class _StillOn extends StatelessWidget {
  const _StillOn({required this.icon, required this.on, required this.text});
  final IconData icon;
  final bool on;
  final String text;

  @override
  Widget build(BuildContext context) => Row(children: [
        IconTile(icon, color: on ? EhColors.green : EhColors.text3, size: 42, soft: !on),
        const SizedBox(width: 12),
        Expanded(child: Text(text, style: TextStyle(fontWeight: FontWeight.w600, color: on ? EhColors.midnight : EhColors.text3))),
        Icon(on ? Icons.check_circle_rounded : Icons.pause_circle_rounded, color: on ? EhColors.good : EhColors.text3)
      ]);
}

// ============================================================================ A02 possible fall
class FallAlertScreen extends StatefulWidget {
  const FallAlertScreen({super.key, required this.id});
  final String id;

  @override
  State<FallAlertScreen> createState() => _FallAlertScreenState();
}

class _FallAlertScreenState extends State<FallAlertScreen> {
  String? answered;

  Future<void> _respond(BuildContext context, String r, String done) async {
    setState(() => answered = r);
    final ok = await _repo.respond(widget.id, r);
    if (context.mounted) actionResult(context, ok, done);
  }

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => _repo.alert(widget.id),
      builder: (context, a, live, _) {
        final next = a['next'] as Json?;
        return ModulePage(
            module: _m,
            live: live,
            showLang: true,
            icon: Icons.personal_injury_rounded,
            title: context.tr('Dadu may have fallen', 'দাদু হয়তো পড়ে গেছেন', 'दादू शायद गिर गए'),
            subtitle: context.tr('${context.txt(a['room'])}, at ${a['time']} am', '${context.txt(a['room'])}, সকাল ${context.n(a['time'])}-এ',
                '${context.txt(a['room'])}, सुबह ${a['time']} बजे'),
            gradient: const LinearGradient(colors: [Color(0xFF9F1239), EhColors.rose, Color(0xFFFB7185)]),
            heroBottom: StatusChip(context.tr('Alert', 'সতর্কবার্তা', 'अलर्ट'), tone: Tone.critical, icon: Icons.warning_rounded, big: true),
            actions: [
              HeroAction(Icons.timeline_rounded,
                  tooltip: context.tr('Timeline', 'সময়রেখা', 'समयरेखा'), onTap: () => context.push('/eldercare/alert/${widget.id}/timeline'))
            ],
            bottom: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: EhColors.rose, minimumSize: const Size.fromHeight(58)),
                  onPressed: () => callNumber(context, '[PHONE]'),
                  icon: const Icon(Icons.call_rounded, size: 26),
                  label: Text(context.tr('Call Dadu', 'দাদুকে ফোন করুন', 'दादू को फ़ोन करें'), style: const TextStyle(fontSize: 18))),
              const SizedBox(height: 8),
              Row(children: [
                Expanded(
                    child: FilledButton.tonalIcon(
                        style: FilledButton.styleFrom(backgroundColor: answered == 'going' ? EhColors.goodTint : null),
                        onPressed: () =>
                            _respond(context, 'going', context.tr('Everyone knows you are going', 'সবাই জানল আপনি যাচ্ছেন', 'सबको पता है आप जा रहे हैं')),
                        icon: Icon(answered == 'going' ? Icons.check_rounded : Icons.directions_run_rounded),
                        label: Text(context.tr("I'm going", 'আমি যাচ্ছি', 'मैं जा रहा हूँ')))),
                const SizedBox(width: 8),
                Expanded(
                    child: OutlinedButton.icon(
                        onPressed: () =>
                            _respond(context, 'passed_on', context.tr('Passed to the next person', 'পরের জনকে জানানো হল', 'अगले व्यक्ति को बताया')),
                        icon: const Icon(Icons.forward_rounded),
                        label: Text(context.tr('Tell next', 'পরের জনকে', 'अगले को'))))
              ]),
              const SizedBox(height: 6),
              EmergencyButton(label: context.tr('Emergency number', 'জরুরি নম্বর', 'आपातकालीन नंबर'))
            ]),
            children: [
              EhCard(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  const IconTile(Icons.bathtub_rounded, color: EhColors.rose, size: 52),
                  const SizedBox(width: 12),
                  Expanded(
                      child: Text(
                          context.tr(
                              'The bathroom sensor saw Dadu drop close to the floor. Very little movement since.',
                              'বাথরুমের সেন্সর দেখেছে, দাদু হঠাৎ মেঝের কাছে নেমে গেছেন। তারপর থেকে নড়াচড়া খুব কম।',
                              'बाथरूम सेंसर ने देखा कि दादू अचानक फ़र्श के पास आ गए। तब से हलचल बहुत कम।'),
                          style: const TextStyle(fontSize: 16, height: 1.4)))
                ]),
                const Divider(height: 24),
                Row(children: [
                  const IconTile(Icons.record_voice_over_rounded, color: EhColors.amber, size: 52),
                  const SizedBox(width: 12),
                  Expanded(
                      child: Text(
                          context.tr('The box asked twice, “Are you all right?” No answer came.',
                              'বাক্স দু’বার জিজ্ঞেস করেছে, “আপনি ঠিক আছেন?” কোনো উত্তর আসেনি।', 'बॉक्स ने दो बार पूछा, “आप ठीक हैं?” कोई जवाब नहीं।'),
                          style: const TextStyle(fontSize: 16, height: 1.4)))
                ])
              ])),
              if (next != null)
                EhCard(
                    padding: const EdgeInsets.all(12),
                    child: Row(children: [
                      InitialsAvatar('${next['name']}'.split(' ').map((s) => s.isEmpty ? '' : s[0]).take(2).join(), color: EhColors.amber),
                      const SizedBox(width: 12),
                      Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(context.tr('Next to be told', 'এরপর জানানো হবে', 'इसके बाद बताया जाएगा'),
                            style: const TextStyle(color: EhColors.text3, fontSize: 12.5)),
                        Text('${next['name']}, ${next['relation']}', style: ehHeading(16))
                      ]))
                    ])),
              Row(children: [
                const Icon(Icons.videocam_off_rounded, color: EhColors.text3, size: 18),
                const SizedBox(width: 6),
                Expanded(
                    child: Text(
                        context.tr('No camera in the home. The home box worked this out itself.', 'ঘরে ক্যামেরা নেই। বাড়ির বাক্স নিজেই এটা বুঝেছে।',
                            'घर में कैमरा नहीं। बॉक्स ने ख़ुद समझा।'),
                        style: const TextStyle(color: EhColors.text3, fontSize: 13)))
              ]),
              Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(color: EhColors.watchTint, borderRadius: BorderRadius.circular(14)),
                  child: Text(
                      context.tr(
                          'This is not an emergency service. If Dadu seems badly hurt, call the emergency number now.',
                          'এটি জরুরি পরিষেবা নয়। দাদুর বড় চোট লেগেছে মনে হলে এখনই জরুরি নম্বরে ফোন করুন।',
                          'यह आपातकालीन सेवा नहीं है। गंभीर चोट लगे तो तुरंत आपातकालीन नंबर पर फ़ोन करें।'),
                      style: const TextStyle(color: EhColors.watch, fontWeight: FontWeight.w600)))
            ]);
      });
}

// ============================================================================ A03 alert timeline
class AlertTimelineScreen extends StatelessWidget {
  const AlertTimelineScreen({super.key, required this.id});
  final String id;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => _repo.timeline(id),
      builder: (context, t, live, _) {
        final events = (t['events'] as List).cast<Json>();
        final closed = t['status'] == 'closed';
        return ModulePage(
            module: _m,
            live: live,
            showLang: true,
            icon: Icons.timeline_rounded,
            title: context.tr('Alert timeline', 'সতর্কবার্তার সময়রেখা', 'अलर्ट समयरेखा'),
            subtitle: context.tr('Today ${t['time']} am, bathroom', 'আজ সকাল ${context.n(t['time'])}, বাথরুম', 'आज सुबह ${t['time']}, बाथरूम'),
            children: [
              EhCard(
                  strip: closed ? EhColors.green : EhColors.amber,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Text(context.tr('What happened', 'কী হয়েছিল', 'क्या हुआ था'), style: ehHeading(17)),
                      const Spacer(),
                      StatusChip(
                          t['outcome'] == 'false'
                              ? context.tr('False alarm', 'ভুল সতর্কবার্তা', 'ग़लत अलर्ट')
                              : context.tr('Real event', 'সত্যি ঘটনা', 'असली घटना'),
                          tone: Tone.watch)
                    ]),
                    const SizedBox(height: 8),
                    Text(context.txt(t['note']), style: const TextStyle(fontSize: 15.5, height: 1.45)),
                    if (closed) ...[
                      const SizedBox(height: 8),
                      StatusChip(context.tr('Closed at ${t['closed']}', '${context.n(t['closed'])}-এ বন্ধ হয়েছে', '${t['closed']} पर बंद'),
                          tone: Tone.good, icon: Icons.check_circle_rounded)
                    ]
                  ])),
              SectionTitle(context.tr('Who was told, and when', 'কাকে কখন জানানো হয়েছে', 'किसे कब बताया गया'), icon: Icons.groups_rounded, color: _m.color),
              EhCard(
                  child: Column(children: [
                for (final (i, e) in events.indexed)
                  TimelineRow(
                      time: context.n('${e['time']}'),
                      title: context.txt(e['title']),
                      sub: e['sub'] == null ? null : context.txt(e['sub']),
                      last: i == events.length - 1,
                      color: switch ('${e['kind']}') {
                        'raised' => EhColors.rose,
                        'closed' || 'arrived' => EhColors.green,
                        'desk' => EhColors.violet,
                        _ => EhColors.sky
                      },
                      icon: switch ('${e['kind']}') {
                        'raised' => Icons.sensors_rounded,
                        'voice_check' => Icons.record_voice_over_rounded,
                        'closed' => Icons.check_rounded,
                        'arrived' => Icons.directions_walk_rounded,
                        'desk' => Icons.support_agent_rounded,
                        _ => Icons.notifications_rounded
                      })
              ]))
            ]);
      });
}

// ============================================================================ A04 yesterday's summary
class YesterdayScreen extends StatelessWidget {
  const YesterdayScreen({super.key});

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: _repo.yesterday,
      builder: (context, y, live, _) {
        final hourly = (y['hourly'] as List).cast<int>();
        final maxV = hourly.fold<int>(1, (a, b) => b > a ? b : a);
        String hmL(String s) => context.n(s).replaceAll('h', context.tr('h', ' ঘ', 'घं')).replaceAll('m', context.tr('m', ' মি', 'मि'));
        return ModulePage(
            module: _m,
            live: live,
            showLang: true,
            icon: Icons.insights_rounded,
            title: context.tr("Yesterday's summary", 'গতকালের সারাংশ', 'कल का सारांश'),
            subtitle: context.date(y['day']),
            heroBottom: StatusChip(
                y['normal'] == true ? context.tr('A usual day', 'স্বাভাবিক দিন', 'सामान्य दिन') : context.tr('Some alerts', 'কিছু সতর্কবার্তা', 'कुछ अलर्ट'),
                tone: y['normal'] == true ? Tone.good : Tone.watch,
                icon: Icons.wb_sunny_rounded,
                big: true),
            children: [
              Text(
                  context.tr('Dadu woke on time, moved about all day and took all three medicines.',
                      'দাদু সময়মতো উঠেছেন, সারাদিন চলাফেরা করেছেন আর তিনবারই ওষুধ নিয়েছেন।', 'दादू समय पर उठे, दिन भर चले-फिरे और तीनों दवाएँ लीं।'),
                  style: const TextStyle(fontSize: 16, height: 1.45)),
              GridView.count(
                  crossAxisCount: 2,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  mainAxisSpacing: 10,
                  crossAxisSpacing: 10,
                  childAspectRatio: 1.25,
                  children: [
                    _MiniStat(
                        icon: Icons.directions_walk_rounded,
                        color: EhColors.sky,
                        label: context.tr('Moving', 'চলাফেরা', 'हलचल'),
                        value: hmL('${y['active']}'),
                        sub: context.tr('As usual', 'রোজকার মতোই', 'रोज़ की तरह')),
                    _MiniStat(
                        icon: Icons.bedtime_rounded,
                        color: EhColors.violet,
                        label: context.tr('Sleep', 'ঘুম', 'नींद'),
                        value: hmL('${y['sleep']}'),
                        sub: context.tr('Up once at night', 'রাতে একবার উঠেছিলেন', 'रात में एक बार उठे')),
                    _MiniStat(
                        icon: Icons.medication_rounded,
                        color: EhColors.pink,
                        label: context.tr('Medicines', 'ওষুধ', 'दवाएँ'),
                        value: context.n('${y['meds']}'),
                        sub: context.tr('All on time', 'সব সময়মতো', 'सब समय पर')),
                    _MiniStat(
                        icon: Icons.notifications_none_rounded,
                        color: EhColors.green,
                        label: context.tr('Alerts', 'সতর্কবার্তা', 'अलर्ट'),
                        value: y['alerts'] == 0 ? context.tr('None', 'একটিও নেই', 'कोई नहीं') : context.n('${y['alerts']}'),
                        sub: context.tr('Help button not pressed', 'বোতাম টেপেননি', 'बटन नहीं दबाया'))
                  ]),
              EhCard(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(context.tr('Movement through the day', 'কখন কতটা চলাফেরা', 'दिन भर की हलचल'), style: ehHeading(16)),
                Text(context.tr('minutes each hour', 'প্রতি ঘণ্টায় মিনিট', 'हर घंटे मिनट'), style: const TextStyle(color: EhColors.text3, fontSize: 12.5)),
                const SizedBox(height: 12),
                SizedBox(
                    height: 170,
                    child: BarChart(BarChartData(
                        maxY: maxV * 1.15,
                        borderData: FlBorderData(show: false),
                        gridData: FlGridData(
                            show: true,
                            drawVerticalLine: false,
                            horizontalInterval: (maxV / 2).ceilToDouble().clamp(1, 999),
                            getDrawingHorizontalLine: (_) => const FlLine(color: EhColors.line, strokeWidth: 1)),
                        barTouchData: const BarTouchData(enabled: false),
                        titlesData: FlTitlesData(
                            leftTitles: const AxisTitles(),
                            rightTitles: const AxisTitles(),
                            topTitles: const AxisTitles(),
                            bottomTitles: AxisTitles(
                                sideTitles: SideTitles(
                                    showTitles: true,
                                    reservedSize: 24,
                                    getTitlesWidget: (v, _) {
                                      final h = v.toInt();
                                      if (h % 6 != 0) return const SizedBox.shrink();
                                      final label = switch (h) {
                                        0 => context.tr('12 am', 'রাত ১২', 'रात 12'),
                                        6 => context.tr('6 am', 'সকাল ৬', 'सुबह 6'),
                                        12 => context.tr('noon', 'দুপুর ১২', 'दोपहर 12'),
                                        _ => context.tr('6 pm', 'সন্ধ্যা ৬', 'शाम 6')
                                      };
                                      return Padding(
                                          padding: const EdgeInsets.only(top: 6),
                                          child: Text(label, style: const TextStyle(fontSize: 11.5, color: EhColors.text2, fontWeight: FontWeight.w600)));
                                    }))),
                        barGroups: [
                          for (final (h, v) in hourly.indexed)
                            BarChartGroupData(x: h, barRods: [
                              BarChartRodData(
                                  toY: v.toDouble(),
                                  width: 9,
                                  borderRadius: BorderRadius.circular(3),
                                  color: h < 6 || h >= 22 ? EhColors.violet.withValues(alpha: 0.6) : EhColors.sky)
                            ])
                        ])))
              ]))
            ]);
      });
}

// ============================================================================ A05 medicine reminders
class ElderMedicinesScreen extends StatelessWidget {
  const ElderMedicinesScreen({super.key});

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: _repo.medicines,
      builder: (context, d, live, _) {
        final today = (d['today'] as List).cast<Json>();
        final week = (d['week'] as List).cast<Json>();
        final taken = week.fold<int>(0, (a, w) => a + (w['taken'] as int));
        final total = week.fold<int>(0, (a, w) => a + (w['total'] as int));
        return ModulePage(
            module: _m,
            live: live,
            showLang: true,
            icon: Icons.medication_rounded,
            title: context.tr("Today's medicines", 'আজকের ওষুধ', 'आज की दवाएँ'),
            subtitle: context.tr(
                'The box reminds out loud. A “yes” or a button press counts as taken.',
                'বাক্স মুখে বলে মনে করায়। দাদু “হ্যাঁ” বললে বা বোতাম টিপলে নেওয়া ধরা হয়।',
                'बॉक्स बोलकर याद दिलाता है। “हाँ” या बटन दबाना लिया माना जाता है।'),
            children: [
              for (final (i, r) in today.indexed) _dose(context, r, i),
              EhCard(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  Text(context.tr('Last 7 days', 'গত ৭ দিন', 'पिछले 7 दिन'), style: ehHeading(16)),
                  const Spacer(),
                  StatusChip(context.tr('$taken of $total taken', '${context.n(total)}টির মধ্যে ${context.n(taken)}টি নেওয়া', '$total में से $taken ली'),
                      tone: taken == total ? Tone.good : Tone.watch)
                ]),
                const SizedBox(height: 14),
                Row(children: [
                  for (final w in week)
                    Expanded(
                        child: Column(children: [
                      ProgressRing(
                          value: (w['total'] as int) == 0 ? 0 : (w['taken'] as int) / (w['total'] as int),
                          color: w['taken'] == w['total'] ? EhColors.green : EhColors.amber,
                          size: 38,
                          stroke: 5,
                          center: Text(context.n('${w['taken']}'), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 13))),
                      const SizedBox(height: 4),
                      Text(_weekday(context, '${w['day']}'), style: const TextStyle(fontSize: 11.5, color: EhColors.text2, fontWeight: FontWeight.w600))
                    ]))
                ])
              ]))
            ]);
      });

  static String _weekday(BuildContext c, String iso) {
    final d = DateTime.tryParse(iso);
    if (d == null) return '';
    const en = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    const bn = ['সোম', 'মঙ্গল', 'বুধ', 'বৃহ', 'শুক্র', 'শনি', 'রবি'];
    const hi = ['सोम', 'मंगल', 'बुध', 'गुरु', 'शुक्र', 'शनि', 'रवि'];
    return c.tr(en[d.weekday - 1], bn[d.weekday - 1], hi[d.weekday - 1]);
  }

  Widget _dose(BuildContext context, Json r, int i) {
    final s = '${r['status']}';
    final (tone, word, icon) = switch (s) {
      'taken' => (Tone.good, context.tr('Taken', 'নেওয়া হয়েছে', 'ली गई'), Icons.check_circle_rounded),
      'missed' => (Tone.critical, context.tr('Missed', 'বাদ পড়েছে', 'छूट गई'), Icons.cancel_rounded),
      _ => (Tone.info, context.tr('Still to come', 'বাকি আছে', 'बाकी है'), Icons.schedule_rounded)
    };
    final part = [context.tr('Morning', 'সকাল', 'सुबह'), context.tr('Afternoon', 'দুপুর', 'दोपहर'), context.tr('Night', 'রাত', 'रात')][i.clamp(0, 2)];
    final partIcon = [Icons.wb_twilight_rounded, Icons.wb_sunny_rounded, Icons.nightlight_round][i.clamp(0, 2)];
    final partColor = [EhColors.amber, EhColors.sky, EhColors.violet][i.clamp(0, 2)];
    return EhCard(
        strip: tone.fg,
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            IconTile(partIcon, color: partColor, size: 48),
            const SizedBox(width: 12),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('$part  ${context.n(r['time'])}', style: ehHeading(17)),
              Text(context.txt(r['label']), style: const TextStyle(color: EhColors.text2))
            ])),
            StatusChip(word, tone: tone, icon: icon)
          ]),
          if (r['note'] != null) ...[const SizedBox(height: 6), Text(context.txt(r['note']), style: const TextStyle(color: EhColors.text3, fontSize: 13.5))],
          if (s == 'missed') ...[
            const SizedBox(height: 10),
            FilledButton.tonalIcon(
                style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(46)),
                onPressed: () => callNumber(context, '[PHONE]'),
                icon: const Icon(Icons.call_rounded),
                label: Text(context.tr('Call Dadu to remind him', 'দাদুকে ফোন করে মনে করান', 'दादू को फ़ोन करके याद दिलाएँ')))
          ]
        ]));
  }
}

// ============================================================================ A06 people to alert
class ElderContactsScreen extends StatefulWidget {
  const ElderContactsScreen({super.key});

  @override
  State<ElderContactsScreen> createState() => _ElderContactsScreenState();
}

class _ElderContactsScreenState extends State<ElderContactsScreen> {
  List<Json>? items;
  Json? data;
  bool live = false;

  @override
  void initState() {
    super.initState();
    _repo.contacts().then((r) {
      if (!mounted) return;
      setState(() {
        data = r.data;
        live = r.live;
        items = (r.data['items'] as List).cast<Json>().toList();
      });
    });
  }

  @override
  Widget build(BuildContext context) {
    final list = items;
    final movable = list?.where((c) => c['desk'] != true).toList() ?? [];
    final desk = list?.where((c) => c['desk'] == true).toList() ?? [];
    const colors = [EhColors.sky, EhColors.pink, EhColors.amber, EhColors.violet, EhColors.teal];
    return ModulePage(
        module: _m,
        live: list == null ? null : live,
        showLang: true,
        icon: Icons.contact_phone_rounded,
        title: context.tr('People to alert', 'কাকে জানানো হবে', 'किसे बताया जाएगा'),
        subtitle: context.tr('Dadu chose this order. Hold and drag to change it.', 'দাদু নিজে এই ক্রম ঠিক করেছেন। ধরে টেনে বদলানো যায়।',
            'दादू ने यह क्रम चुना है। पकड़कर खींचें।'),
        bottom: OutlinedButton.icon(
            onPressed: () => toast(
                context,
                context.tr('The care desk adds new people after a call with Dadu', 'দাদুর সঙ্গে কথা বলে কেয়ার ডেস্ক নতুন কাউকে যোগ করবে',
                    'दादू से बात करके केयर डेस्क नया व्यक्ति जोड़ेगा'),
                icon: Icons.person_add_rounded),
            icon: const Icon(Icons.person_add_rounded),
            label: Text(context.tr('Add someone new', 'নতুন কাউকে যোগ করুন', 'नया व्यक्ति जोड़ें'))),
        children: [
          if (list == null)
            const Center(child: CircularProgressIndicator())
          else ...[
            ReorderableListView(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                buildDefaultDragHandles: false,
                onReorderItem: (a, b) {
                  setState(() {
                    final c = movable.removeAt(a);
                    movable.insert(b, c);
                    items = [...movable, ...desk];
                  });
                  _repo.reorder([for (final c in items!) '${c['id']}']);
                },
                children: [
                  for (final (i, c) in movable.indexed)
                    Padding(
                        key: ValueKey(c['id']),
                        padding: const EdgeInsets.only(bottom: 10),
                        child: _person(
                            context,
                            c,
                            i,
                            colors[i % colors.length],
                            ReorderableDragStartListener(
                                index: i, child: const Padding(padding: EdgeInsets.all(8), child: Icon(Icons.drag_indicator_rounded, color: EhColors.text3)))))
                ]),
            for (final c in desk)
              _person(context, c, movable.length, EhColors.cobalt,
                  const Padding(padding: EdgeInsets.all(8), child: Icon(Icons.lock_rounded, color: EhColors.text3))),
            if (data?['night_gap'] == true)
              Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(color: EhColors.watchTint, borderRadius: BorderRadius.circular(14)),
                  child: Row(children: [
                    const Icon(Icons.nights_stay_rounded, color: EhColors.watch),
                    const SizedBox(width: 10),
                    Expanded(
                        child: Text(
                            context.tr(
                                'From 11 pm to 6 am only you and the care desk can be reached. Add someone who lives nearby.',
                                'রাত ১১টা থেকে সকাল ৬টা শুধু আপনাকে আর কেয়ার ডেস্ককে পাওয়া যায়। কাছাকাছি থাকেন এমন কাউকে যোগ করুন।',
                                'रात 11 से सुबह 6 तक सिर्फ़ आप और केयर डेस्क उपलब्ध हैं। पास रहने वाले किसी को जोड़ें।'),
                            style: const TextStyle(color: EhColors.watch, fontWeight: FontWeight.w600)))
                  ]))
          ]
        ]);
  }

  Widget _person(BuildContext context, Json c, int i, Color color, Widget handle) => EhCard(
      padding: const EdgeInsets.fromLTRB(12, 10, 4, 10),
      child: Row(children: [
        Container(
            width: 34,
            height: 34,
            alignment: Alignment.center,
            decoration: BoxDecoration(color: color, shape: BoxShape.circle),
            child: Text(context.n(i + 1), style: ehHeading(16, color: Colors.white))),
        const SizedBox(width: 12),
        Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(c['desk'] == true ? context.tr('Meghna care desk', 'মেঘনা কেয়ার ডেস্ক', 'मेघना केयर डेस्क') : '${c['name']}', style: ehHeading(16)),
          Text(context.txt(c['relation']), style: const TextStyle(color: EhColors.text3, fontSize: 13)),
          const SizedBox(height: 4),
          Wrap(spacing: 6, children: [
            ColorChip(context.txt(c['hours']), color: color, icon: Icons.schedule_rounded),
            for (final r in '${c['reach']}'.split(', ').where((s) => s.isNotEmpty))
              Icon(switch (r) { 'app' => Icons.phone_iphone_rounded, 'sms' => Icons.sms_rounded, _ => Icons.call_rounded }, size: 18, color: EhColors.text2)
          ])
        ])),
        handle
      ]));
}

// ============================================================================ A08 sensors
class SensorsScreen extends StatelessWidget {
  const SensorsScreen({super.key});

  static IconData _icon(String kind) => switch (kind) {
        'radar_fall' => Icons.radar_rounded,
        'motion' => Icons.motion_photos_on_rounded,
        'door' => Icons.door_front_door_rounded,
        'help_button' => Icons.emergency_share_rounded,
        'speaker' => Icons.speaker_rounded,
        _ => Icons.sensors_rounded
      };

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: _repo.sensors,
      builder: (context, d, live, _) {
        final items = (d['items'] as List).cast<Json>();
        final low = items.where((s) => s['status'] != 'ok').toList();
        final total = items.length + 1;
        final ok = total - low.length - (d['box_online'] == true ? 0 : 1);
        return ModulePage(
            module: _m,
            live: live,
            showLang: true,
            icon: Icons.sensors_rounded,
            title: context.tr('Sensors and box', 'সেন্সর ও বাক্স', 'सेंसर और बॉक्स'),
            heroBottom: Row(children: [
              ProgressRing(
                  value: ok / total,
                  color: Colors.white,
                  track: Colors.white24,
                  size: 60,
                  center: Text('${context.n(ok)}/${context.n(total)}', style: ehHeading(15, color: Colors.white))),
              const SizedBox(width: 12),
              Expanded(
                  child: Text(context.tr('$ok of $total working', '${context.n(total)}টির মধ্যে ${context.n(ok)}টি ঠিক আছে', '$total में से $ok ठीक'),
                      style: ehHeading(18, color: Colors.white)))
            ]),
            children: [
              for (final s in low)
                EhCard(
                    color: EhColors.watchTint,
                    border: EhColors.amber,
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Row(children: [
                        const IconTile(Icons.battery_alert_rounded, color: EhColors.amber, size: 48),
                        const SizedBox(width: 12),
                        Expanded(
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(
                              context.tr('Low battery: ${context.txt(s['room'])}', '${context.txt(s['room'])}র সেন্সরে ব্যাটারি কম',
                                  'बैटरी कम: ${context.txt(s['room'])}'),
                              style: ehHeading(16, color: EhColors.watch)),
                          Text(
                              context.tr('${s['battery']}% left. Change it within a few days.', '${context.n(s['battery'])}% বাকি। কয়েক দিনের মধ্যে বদলে দিন।',
                                  '${s['battery']}% बाकी। कुछ दिनों में बदलें।'),
                              style: const TextStyle(color: EhColors.watch))
                        ]))
                      ]),
                      const SizedBox(height: 8),
                      TextButton.icon(
                          onPressed: () => showEhSheet(
                              context,
                              Padding(
                                  padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
                                  child: Column(mainAxisSize: MainAxisSize.min, children: [
                                    StepRow(
                                        n: 1,
                                        color: EhColors.amber,
                                        icon: Icons.rotate_left_rounded,
                                        text: context.tr('Twist the back cover off', 'পিছনের ঢাকনা ঘুরিয়ে খুলুন', 'पीछे का ढक्कन घुमाकर खोलें')),
                                    const SizedBox(height: 10),
                                    StepRow(
                                        n: 2,
                                        color: EhColors.sky,
                                        icon: Icons.battery_full_rounded,
                                        text: context.tr('Put in two AA batteries', 'দুটি AA ব্যাটারি লাগান', 'दो AA बैटरी डालें')),
                                    const SizedBox(height: 10),
                                    StepRow(
                                        n: 3,
                                        color: EhColors.green,
                                        icon: Icons.lightbulb_rounded,
                                        text: context.tr(
                                            'Press the button; the light blinks green', 'বোতাম টিপুন; আলো সবুজ জ্বলবে', 'बटन दबाएँ; हरी बत्ती जलेगी'))
                                  ]))),
                          icon: const Icon(Icons.menu_book_rounded),
                          label: Text(context.tr('How to change the battery', 'ব্যাটারি বদলানোর নিয়ম দেখুন', 'बैटरी बदलने का तरीका')))
                    ])),
              EhCard(
                  child: Row(children: [
                const IconTile(Icons.router_rounded, color: EhColors.cobalt, size: 48),
                const SizedBox(width: 12),
                Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(context.tr('Home box', 'বাড়ির বাক্স', 'घर का बॉक्स'), style: ehHeading(16)),
                  Text(context.tr('Living room, internet on', 'বসার ঘরে, ইন্টারনেট আছে', 'बैठक में, इंटरनेट चालू'),
                      style: const TextStyle(color: EhColors.text3))
                ])),
                StatusChip(d['box_online'] == true ? context.tr('Online', 'অনলাইন', 'ऑनलाइन') : context.tr('Offline', 'অফলাইন', 'ऑफ़लाइन'),
                    tone: d['box_online'] == true ? Tone.good : Tone.watch)
              ])),
              GridView.count(
                  crossAxisCount: 2,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  mainAxisSpacing: 10,
                  crossAxisSpacing: 10,
                  childAspectRatio: 1.15,
                  children: [for (final (i, s) in items.where((s) => s['status'] == 'ok').indexed) _tile(context, s, i)]),
              _notice(context)
            ]);
      });

  Widget _tile(BuildContext context, Json s, int i) {
    const colors = [EhColors.violet, EhColors.sky, EhColors.teal, EhColors.pink, EhColors.amber, EhColors.green];
    final c = colors[i % colors.length];
    final kind = '${s['kind']}';
    final b = s['battery'] as int?;
    final what = switch (kind) {
      'radar_fall' => context.tr('Radar, not a camera', 'রাডার, ক্যামেরা নয়', 'रडार, कैमरा नहीं'),
      'motion' => context.tr('Movement sensor', 'নড়াচড়ার সেন্সর', 'हलचल सेंसर'),
      'door' => context.tr('Door sensor', 'দরজার সেন্সর', 'दरवाज़ा सेंसर'),
      'help_button' => context.tr('Help button', 'সাহায্যের বোতাম', 'मदद बटन'),
      _ => kind
    };
    return Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18), border: Border.all(color: EhColors.line)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [IconTile(_icon(kind), color: c, size: 40), const Spacer(), const Icon(Icons.check_circle_rounded, color: EhColors.good, size: 22)]),
          const Spacer(),
          Text(context.txt(s['room']), style: ehHeading(15)),
          Text(what, style: const TextStyle(color: EhColors.text3, fontSize: 12.5)),
          if (b != null) ...[
            const SizedBox(height: 6),
            Row(children: [
              Icon(b > 50 ? Icons.battery_5_bar_rounded : Icons.battery_3_bar_rounded, size: 16, color: b > 50 ? EhColors.good : EhColors.watch),
              const SizedBox(width: 4),
              Text(context.n('$b%'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5))
            ])
          ]
        ]));
  }
}
