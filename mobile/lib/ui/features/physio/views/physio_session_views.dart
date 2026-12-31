import 'dart:async';

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/physio_repository.dart';
import '../../../../data/services/locator.dart';
import '../../../../device/pose.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/camera_stage.dart';
import '../../../core/widgets/eh_widgets.dart';
import '../../../core/widgets/pose_camera.dart';
import 'physio_figure.dart';

const _m = EhModule.physio;

String _onPhone(BuildContext c) =>
    c.tr('Runs on this phone. No video is stored.', 'এই ফোনেই চলে। ভিডিও জমা হয় না।', 'इसी फ़ोन पर चलता है। वीडियो सेव नहीं होता।');

/// Dark full-screen frame used by the camera screens.
class _DarkFrame extends StatelessWidget {
  const _DarkFrame({required this.title, required this.child, this.bottom, this.onClose});
  final String title;
  final Widget child;
  final Widget? bottom;
  final VoidCallback? onClose;

  @override
  Widget build(BuildContext context) => Scaffold(
      backgroundColor: EhColors.midnight,
      body: SafeArea(
          child: Column(children: [
        Padding(
            padding: const EdgeInsets.fromLTRB(4, 4, 12, 4),
            child: Row(children: [
              IconButton(
                  tooltip: context.tr('Close', 'বন্ধ করুন', 'बंद करें'),
                  onPressed: onClose ?? () => context.canPop() ? context.pop() : context.go('/physio/today'),
                  icon: const Icon(Icons.close_rounded, color: Colors.white)),
              Expanded(child: Text(title, style: ehHeading(18, color: Colors.white), overflow: TextOverflow.ellipsis)),
              const LangSwitch(light: true)
            ])),
        Expanded(child: Padding(padding: const EdgeInsets.symmetric(horizontal: 16), child: child)),
        if (bottom != null) Padding(padding: const EdgeInsets.fromLTRB(16, 10, 16, 16), child: bottom)
      ])));
}

ButtonStyle _bigGreen() =>
    FilledButton.styleFrom(minimumSize: const Size.fromHeight(56), textStyle: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600, fontFamily: 'Hind Siliguri'));

// ============================================================================ A02 set up your phone
class PhoneSetupScreen extends StatelessWidget {
  const PhoneSetupScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final e = repos.physio.ensureSession().current;
    return ModulePage(
          module: _m,
          showLang: true,
          icon: Icons.phone_android_rounded,
          title: context.tr('Set up your phone', 'ফোনটা বসান', 'फ़ोन रखें'),
          bottom: Column(mainAxisSize: MainAxisSize.min, children: [
            FilledButton.icon(
                style: _bigGreen(),
                onPressed: () => context.pushReplacement('/physio/session/in-view'),
                icon: const Icon(Icons.check_rounded, size: 28),
                label: Text(context.tr('The phone is set up', 'ফোন বসিয়েছি', 'फ़ोन रख दिया')))
          ]),
          children: [
            _HowToCard(e: e),
            const CameraStage(mode: StageMode.setup, height: 220),
            StepRow(
                n: 1,
                color: EhColors.sky,
                icon: Icons.stay_current_portrait_rounded,
                text: context.tr('Lean the phone upright against something on a table.', 'ফোনটা টেবিলে কিছুতে হেলান দিয়ে দাঁড় করান।',
                    'फ़ोन को मेज़ पर किसी चीज़ से टिकाकर खड़ा करें।')),
            StepRow(
                n: 2,
                color: EhColors.violet,
                icon: Icons.open_with_rounded,
                text: e.camera.isNotEmpty
                    ? context.tr('Camera position: ${e.camera}. Your whole body must fit in the picture.', 'ক্যামেরার জায়গা: ${e.camera}। পুরো শরীর ছবিতে আসতে হবে।',
                        'कैमरे की जगह: ${e.camera}। पूरा शरीर तस्वीर में आना चाहिए।')
                    : context.tr('Step back about 2 metres, so your whole body fits in the picture.', 'ফোন থেকে প্রায় ২ মিটার পিছিয়ে যান, যাতে পুরো শরীর ছবিতে আসে।',
                        'फ़ोन से लगभग 2 मीटर पीछे हटें, ताकि पूरा शरीर तस्वीर में आए।')),
            StepRow(
                n: 3,
                color: EhColors.amber,
                icon: Icons.lightbulb_rounded,
                text: context.tr('Switch on the room light.', 'ঘরের আলো জ্বালিয়ে নিন।', 'कमरे की बत्ती जलाएँ।')),
            ListenButton(color: _m.color, label: context.tr('Hear the steps', 'নির্দেশ শুনুন', 'निर्देश सुनें'), duration: '0:15')
          ]);
  }
}

/// The exercise to do next, moving, so the whole movement is clear before the camera starts.
class _HowToCard extends StatelessWidget {
  const _HowToCard({required this.e});
  final PhysioExercise e;

  @override
  Widget build(BuildContext context) => EhCard(
      color: const Color(0xFFF0FDF4),
      child: Column(children: [
        Row(children: [
          const Icon(Icons.play_circle_fill_rounded, color: EhColors.green),
          const SizedBox(width: 8),
          Expanded(child: Text(context.tr('Watch how to do it', 'কীভাবে করবেন দেখুন', 'कैसे करें, देखें'), style: ehHeading(16))),
        ]),
        const SizedBox(height: 8),
        PhysioFigure(e: e, size: 200, animate: true),
        const SizedBox(height: 6),
        Text(e.name.of(context), style: ehHeading(17), textAlign: TextAlign.center),
        Text(context.tr('Tap the picture to stop or start it', 'থামাতে বা চালাতে ছবিতে ছোঁবেন', 'रोकने या चलाने के लिए तस्वीर छुएँ'),
            style: const TextStyle(color: EhColors.text3, fontSize: 13)),
        FigureGifButton(e: e),
      ]));
}

// ============================================================================ A03 check you are in view
/// Words for where the person is in the frame.
String _viewText(BuildContext c, ViewState v) => switch (v) {
      ViewState.ok => c.tr('Whole body in view', 'পুরো শরীর দেখা যাচ্ছে', 'पूरा शरीर दिख रहा है'),
      ViewState.feetOut => c.tr('Feet not in view', 'পা দেখা যাচ্ছে না', 'पैर नहीं दिख रहे'),
      ViewState.partOut => c.tr('Part of you is out of view', 'শরীরের কিছুটা দেখা যাচ্ছে না', 'शरीर का कुछ हिस्सा नहीं दिख रहा'),
      ViewState.nobody => c.tr('Looking for you…', 'আপনাকে খুঁজছে…', 'आपको ढूँढ रहा है…')
    };

Widget _viewPill(BuildContext c, ViewState v) => StagePill(
    text: _viewText(c, v),
    icon: v == ViewState.ok ? Icons.check_circle_rounded : Icons.warning_rounded,
    color: v == ViewState.ok ? const Color(0xFF4ADE80) : EhColors.amber,
    big: true);

class InViewScreen extends StatefulWidget {
  const InViewScreen({super.key});

  @override
  State<InViewScreen> createState() => _InViewScreenState();
}

class _InViewScreenState extends State<InViewScreen> {
  ViewState view = ViewState.nobody;

  @override
  Widget build(BuildContext context) => _DarkFrame(
      title: context.tr('Are you in view?', 'ক্যামেরায় দেখা যাচ্ছে কি না', 'क्या आप दिख रहे हैं?'),
      bottom: Column(mainAxisSize: MainAxisSize.min, children: [
        LocalAIBadge(dark: true, text: _onPhone(context)),
        const SizedBox(height: 10),
        FilledButton.icon(
            style: _bigGreen(),
            onPressed: view == ViewState.ok ? () => context.pushReplacement('/physio/session/exercise') : null,
            icon: const Icon(Icons.play_arrow_rounded, size: 30),
            label: Text(context.tr('Start the exercise', 'ব্যায়াম শুরু করুন', 'व्यायाम शुरू करें'))),
        TextButton(
            onPressed: () => context.push('/physio/session/camera-problem'),
            child: Text(context.tr('The camera cannot see me', 'ক্যামেরা আমাকে দেখছে না', 'कैमरा मुझे नहीं देख रहा'),
                style: const TextStyle(color: Colors.white70)))
      ]),
      child: PoseCamera(
          joint: Joint.knee,
          onPose: (p) {
            final v = viewState(p, wholeBody);
            if (v != view) setState(() => view = v);
          },
          onUnavailable: () => context.pushReplacement('/physio/session/camera-problem'),
          children: [
            Positioned(top: 14, left: 14, right: 14, child: Center(child: _viewPill(context, view))),
            Positioned(
                bottom: 14,
                left: 14,
                right: 14,
                child: Text(
                    context.tr('Stay in view. Do not move the phone during the exercise.', 'ক্যামেরার সামনে থাকুন। ব্যায়ামের সময় ফোন নাড়াবেন না।',
                        'कैमरे के सामने रहें। व्यायाम के समय फ़ोन न हिलाएँ।'),
                    textAlign: TextAlign.center,
                    style: const TextStyle(color: Colors.white, fontSize: 15, fontWeight: FontWeight.w600)))
          ]));
}

// ============================================================================ A04 exercise in progress
/// What the big number measures, per joint.
String _jointLabel(BuildContext c, Joint j) => switch (j) {
      Joint.knee => c.tr('knee bend', 'হাঁটুর ভাঁজ', 'घुटने का मोड़'),
      Joint.hip => c.tr('leg lift', 'পা তোলা', 'पैर उठाना'),
      Joint.shoulder => c.tr('arm lift', 'হাত তোলা', 'हाथ उठाना'),
      Joint.elbow => c.tr('elbow bend', 'কনুইয়ের ভাঁজ', 'कोहनी का मोड़'),
      Joint.ankle => c.tr('ankle move', 'গোড়ালির নড়া', 'टखने की हलचल')
    };

class ExerciseScreen extends StatefulWidget {
  const ExerciseScreen({super.key});

  @override
  State<ExerciseScreen> createState() => _ExerciseScreenState();
}

class _ExerciseScreenState extends State<ExerciseScreen> {
  final s = repos.physio.ensureSession();
  late final e = s.current;
  late final joint = e.joint;
  late final counter = RepCounter(target: e.target.toDouble());
  final clock = Stopwatch()..start();
  bool paused = false, finishing = false;
  ViewState view = ViewState.ok;
  Duration? outSince;

  /// Counting stops and A09 opens after this long out of view.
  static const outOfView = Duration(seconds: 3);

  void _onPose(BodyPose? p) {
    if (paused || finishing) return;
    final v = viewState(p, joint.points(p == null ? true : joint.leftSide(p, e.side)));
    if (v != ViewState.ok) {
      final since = outSince ??= clock.elapsed;
      if (view != v) setState(() => view = v);
      if (clock.elapsed - since >= outOfView) {
        setState(() => paused = true);
        context.push('/physio/session/camera-problem');
      }
      return;
    }
    outSince = null;
    final rep = counter.add(joint.measure(p!, side: e.side)!, clock.elapsed);
    setState(() => view = v);
    if (rep != null && counter.reps.length >= e.reps) _finishSet();
  }

  Future<void> _finishSet() async {
    finishing = true;
    await repos.physio.uploadSet(counter.reps);
    if (!mounted) return;
    final more = repos.physio.advance();
    context.pushReplacement(more ? '/physio/session/rest' : '/physio/session/done');
  }

  @override
  Widget build(BuildContext context) {
    final angle = counter.value;
    final reps = counter.reps.length;
    final near = counter.progress(angle) >= counter.reach;
    return _DarkFrame(
        title: e.name.of(context),
        onClose: () => context.go('/physio/today'),
        bottom: Row(children: [
          Expanded(
              child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                      foregroundColor: Colors.white, side: const BorderSide(color: Colors.white38), minimumSize: const Size.fromHeight(56)),
                  onPressed: () => setState(() {
                        paused = !paused;
                        outSince = null;
                      }),
                  icon: Icon(paused ? Icons.play_arrow_rounded : Icons.pause_rounded),
                  label: Text(paused ? context.tr('Go on', 'আবার শুরু', 'फिर शुरू') : context.tr('Pause', 'একটু থামি', 'रुकें')))),
          const SizedBox(width: 10),
          IconButton.filled(
              style: IconButton.styleFrom(backgroundColor: Colors.white12, minimumSize: const Size(56, 56)),
              tooltip: context.tr('Camera cannot see me', 'ক্যামেরা দেখছে না', 'कैमरा नहीं देख रहा'),
              onPressed: () {
                setState(() => paused = true);
                context.push('/physio/session/camera-problem');
              },
              icon: const Icon(Icons.videocam_off_rounded, color: Colors.white))
        ]),
        child: Column(children: [
          Text(
              context.tr(
                  'Set ${s.setNo} of ${e.sets}',
                  '${context.n(e.sets)}টি সেটের মধ্যে ${s.setNo == 1 ? 'প্রথম' : s.setNo == 2 ? 'দ্বিতীয়' : 'তৃতীয়'} সেট',
                  'सेट ${s.setNo} / ${e.sets}'),
              style: const TextStyle(color: Colors.white70, fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          Expanded(
              child: PoseCamera(
                  joint: joint,
                  target: e.target.toDouble(),
                  side: e.side,
                  onPose: _onPose,
                  onUnavailable: () => context.pushReplacement('/physio/session/camera-problem'),
                  children: [
                Positioned(
                    top: 12,
                    left: 12,
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(context.n('${angle.round()}°'), style: ehHeading(46, color: EhColors.aqua, weight: FontWeight.w700)),
                      Text(_jointLabel(context, joint), style: const TextStyle(color: Colors.white70, fontWeight: FontWeight.w600))
                    ])),
                Positioned(top: 14, right: 12, child: LocalAIBadge(dark: true, text: context.tr('On this phone', 'এই ফোনেই', 'इसी फ़ोन पर'))),
                // The movement to copy, playing while the camera counts.
                Positioned(
                    top: 52,
                    right: 12,
                    child: ClipRRect(borderRadius: BorderRadius.circular(18), child: PhysioFigure(e: e, size: 96, animate: !paused))),
                Positioned(
                    bottom: 14,
                    left: 14,
                    right: 14,
                    child: Center(
                        child: paused
                            ? StagePill(text: context.tr('Paused', 'থামানো আছে', 'रुका है'), icon: Icons.pause_rounded, color: EhColors.amber, big: true)
                            : view != ViewState.ok
                                ? _viewPill(context, view)
                                : StagePill(
                                    text: near
                                        ? context.tr('Good, hold it', 'ভালো, ধরে রাখুন', 'अच्छा, रोककर रखें')
                                        : context.tr('A little more', 'আর একটু', 'थोड़ा और'),
                                    icon: near ? Icons.thumb_up_alt_rounded : Icons.south_east_rounded,
                                    color: near ? const Color(0xFF4ADE80) : EhColors.amber,
                                    big: true)))
              ])),
          const SizedBox(height: 14),
          Row(children: [
            ProgressRing(
                value: reps / e.reps,
                color: EhColors.green,
                track: Colors.white12,
                size: 84,
                stroke: 10,
                center: Text(context.n(reps), style: ehHeading(30, color: Colors.white, weight: FontWeight.w700))),
            const SizedBox(width: 14),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(context.tr('times done', 'বার হয়েছে', 'बार हुआ'), style: ehHeading(18, color: Colors.white)),
              Text(context.tr('${e.reps} in all', 'মোট ${context.n(e.reps)} বার করতে হবে', 'कुल ${e.reps} बार'), style: const TextStyle(color: Colors.white70))
            ]))
          ])
        ]));
  }
}

// ============================================================================ A05 rest
class RestScreen extends StatefulWidget {
  const RestScreen({super.key, this.seconds = 20});
  final int seconds;

  @override
  State<RestScreen> createState() => _RestScreenState();
}

class _RestScreenState extends State<RestScreen> {
  late int left = widget.seconds;
  late final Timer timer = Timer.periodic(const Duration(seconds: 1), (_) {
    if (!mounted) return;
    setState(() => left--);
    if (left <= 0) _go();
  });
  bool gone = false;

  @override
  void initState() {
    super.initState();
    timer;
  }

  void _go() {
    if (gone) return;
    gone = true;
    timer.cancel();
    context.pushReplacement('/physio/session/exercise');
  }

  @override
  void dispose() {
    timer.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = repos.physio.ensureSession();
    final e = s.current;
    final newExercise = s.setNo == 1;
    return ModulePage(
        module: _m,
        showLang: true,
        icon: Icons.spa_rounded,
        title: context.tr('Take a short rest', 'একটু বিশ্রাম নিন', 'थोड़ा आराम करें'),
        subtitle: context.tr('Set done. All reps counted.', 'সেট শেষ। সবগুলো বারই হয়েছে।', 'सेट पूरा। सब गिने गए।'),
        bottom: Column(mainAxisSize: MainAxisSize.min, children: [
          FilledButton.icon(
              style: _bigGreen(),
              onPressed: _go,
              icon: const Icon(Icons.play_arrow_rounded, size: 28),
              label: Text(context.tr('Start now', 'এখনই শুরু করি', 'अभी शुरू करें'))),
          TextButton(
              onPressed: () {
                timer.cancel();
                gone = true;
                context.pushReplacement('/physio/session/done?partial=1');
              },
              child: Text(context.tr("That's all for today", 'আজ এ পর্যন্তই', 'आज इतना ही')))
        ]),
        children: [
          Center(
              child: ProgressRing(
                  value: left / widget.seconds,
                  color: _m.color,
                  size: 220,
                  stroke: 16,
                  center: Column(mainAxisSize: MainAxisSize.min, children: [
                    Text(context.n(left.clamp(0, 999)), style: ehHeading(72, color: _m.deep, weight: FontWeight.w700)),
                    Text(context.tr('seconds left', 'সেকেন্ড বাকি', 'सेकंड बाकी'), style: const TextStyle(fontWeight: FontWeight.w700, color: EhColors.text2))
                  ]))),
          EhCard(
              color: _m.tint,
              child: Row(children: [
                Container(
                    width: 56,
                    height: 56,
                    decoration: BoxDecoration(color: EhColors.midnight, borderRadius: BorderRadius.circular(14)),
                    child: const Icon(Icons.accessibility_new_rounded, color: EhColors.aqua, size: 32)),
                const SizedBox(width: 12),
                Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(
                      newExercise
                          ? context.tr('Next: a new exercise', 'এরপর নতুন ব্যায়াম', 'अगला: नया व्यायाम')
                          : context.tr('Next: set ${s.setNo}, ${e.reps} times', 'এরপর ${s.setNo == 2 ? 'দ্বিতীয়' : 'তৃতীয়'} সেট, ${context.n(e.reps)} বার',
                              'अगला: सेट ${s.setNo}, ${e.reps} बार'),
                      style: const TextStyle(color: EhColors.text2, fontWeight: FontWeight.w600)),
                  Text(e.name.of(context), style: ehHeading(17))
                ]))
              ]))
        ]);
  }
}

// ============================================================================ A06 session done
class SessionDoneScreen extends StatefulWidget {
  const SessionDoneScreen({super.key, this.partial = false});

  /// Ended early ("Do it later" / "That's all for today" mid-way): sent as status partial.
  final bool partial;

  @override
  State<SessionDoneScreen> createState() => _SessionDoneScreenState();
}

class _SessionDoneScreenState extends State<SessionDoneScreen> {
  int? pain = 2;
  String feel = 'ok';
  final s = repos.physio.session;

  bool sending = false;

  Future<void> _send() async {
    setState(() => sending = true);
    final who = repos.physio.physio;
    final result = await repos.physio.finish(pain!, feel, status: widget.partial ? 'partial' : 'completed');
    if (!mounted) return;
    switch (result) {
      case Delivery.sent:
        toast(context, context.tr('Sent to $who', '$who-কে পাঠানো হয়েছে', '$who को भेजा'));
      case Delivery.queued:
        toast(context, context.tr('Saved on this phone. It is sent to $who when the internet is back.', 'ফোনে রাখা আছে। নেট এলে $who-কে যাবে।', 'फ़ोन में सेव है। नेट आने पर $who को जाएगा।'),
            icon: Icons.cloud_upload_rounded, color: EhColors.aqua);
      case Delivery.refused:
        toast(context, context.tr('The server did not accept this session. Please tell $who.', 'সার্ভার এই সেশন নেয়নি। $who-কে জানান।', 'सर्वर ने यह सेशन नहीं लिया। $who को बताएँ।'),
            icon: Icons.error_outline_rounded, color: EhColors.rose);
      case null:
        toast(context, context.tr('Practice finished. Nothing was sent.', 'অনুশীলন শেষ। কিছু পাঠানো হয়নি।', 'अभ्यास पूरा। कुछ नहीं भेजा गया।'),
            icon: Icons.info_outline_rounded, color: EhColors.amber);
    }
    context.go('/physio/progress');
  }

  @override
  Widget build(BuildContext context) {
    final who = repos.physio.physio;
    final practice = s?.practice ?? true;
    final count = s?.exercises.where((e) => e.done).length ?? 0;
    final minutes = s?.minutes ?? 0;
    final best = s?.bestAngle ?? 0;
    final counted = s?.repsCounted ?? 0;
    final planned = s?.repsPlanned ?? 0;
    return ModulePage(
        module: _m,
        showLang: true,
        back: false,
        icon: Icons.emoji_events_rounded,
        title: context.tr('Exercises done', 'ব্যায়াম শেষ', 'व्यायाम पूरा'),
        subtitle: context.tr('You did $count exercises today, in $minutes minutes.',
            'আজ ${context.n(count)}টি ব্যায়াম করেছেন, ${context.n(minutes)} মিনিটে।', 'आज $count व्यायाम $minutes मिनट में किए।'),
        stats: [
          HeroStat(context.n('$best°'), context.tr('best angle', 'সেরা কোণ', 'सबसे अच्छा कोण'), icon: Icons.straighten_rounded),
          HeroStat('${context.n(counted)}/${context.n(planned)}', context.tr('reps counted', 'বার গোনা হয়েছে', 'बार गिने'), icon: Icons.repeat_rounded)
        ],
        bottom: FilledButton.icon(
            style: _bigGreen(),
            onPressed: pain == null || sending ? null : _send,
            icon: Icon(practice ? Icons.check_rounded : Icons.send_rounded),
            label: Text(practice
                ? context.tr('Finish practice', 'অনুশীলন শেষ', 'अभ्यास पूरा')
                : context.tr('Send to $who', '$who-কে পাঠান', '$who को भेजें'))),
        children: [
          if (practice)
            EhCard(
                color: EhColors.watchTint,
                child: Row(children: [
                  const Icon(Icons.info_outline_rounded, color: EhColors.amber),
                  const SizedBox(width: 10),
                  Expanded(
                      child: Text(
                          context.tr(
                              'Practice only: this account has no exercise plan, so nothing is sent. Sign in as the patient to record a session for the physiotherapist.',
                              'শুধু অনুশীলন: এই অ্যাকাউন্টে ব্যায়ামের পরিকল্পনা নেই, তাই কিছু পাঠানো হবে না। ফিজিওথেরাপিস্টের কাছে পাঠাতে রোগীর অ্যাকাউন্টে ঢুকুন।',
                              'सिर्फ़ अभ्यास: इस खाते में व्यायाम योजना नहीं है, इसलिए कुछ नहीं भेजा जाएगा। फ़िज़ियोथेरेपिस्ट को भेजने के लिए मरीज़ के खाते से लॉग इन करें।'),
                          style: const TextStyle(fontWeight: FontWeight.w600)))
                ])),
          EhCard(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(context.tr('How much pain now?', 'এখন ব্যথা কতটা?', 'अभी दर्द कितना है?'), style: ehHeading(19)),
            const SizedBox(height: 12),
            PainScale(value: pain, onChanged: (i) => setState(() => pain = i))
          ])),
          EhCard(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(context.tr('How did the exercises feel?', 'ব্যায়াম কেমন লাগল?', 'व्यायाम कैसा लगा?'), style: ehHeading(19)),
            const SizedBox(height: 12),
            Row(children: [
              for (final (k, label, icon, color) in [
                ('easy', context.tr('Easy', 'সহজ', 'आसान'), Icons.sentiment_very_satisfied_rounded, EhColors.green),
                ('ok', context.tr('Fine', 'ঠিকঠাক', 'ठीक'), Icons.sentiment_satisfied_rounded, EhColors.amber),
                ('hard', context.tr('Very hard', 'খুব কঠিন', 'बहुत कठिन'), Icons.sentiment_very_dissatisfied_rounded, EhColors.rose)
              ]) ...[
                Expanded(
                    child: InkWell(
                        borderRadius: BorderRadius.circular(EhSpace.radius),
                        onTap: () => setState(() => feel = k),
                        child: Container(
                            padding: const EdgeInsets.symmetric(vertical: 12),
                            decoration: BoxDecoration(
                                color: feel == k ? EhColors.cobaltTint : Colors.white,
                                borderRadius: BorderRadius.circular(EhSpace.radius),
                                border: Border.all(color: feel == k ? EhColors.cobalt : EhColors.line, width: feel == k ? 2 : 1)),
                            child: Column(children: [
                              Icon(icon, color: color, size: 40),
                              const SizedBox(height: 4),
                              Text(label, style: const TextStyle(fontWeight: FontWeight.w700))
                            ])))),
                if (k != 'hard') const SizedBox(width: 8)
              ]
            ])
          ])),
          Row(children: [
            const Icon(Icons.notifications_active_rounded, color: EhColors.text3, size: 18),
            const SizedBox(width: 6),
            Expanded(
                child: Text(
                    context.tr('If the pain is high, $who is told.', 'ব্যথা বেশি হলে $who খবর পাবেন।', 'दर्द ज़्यादा होने पर $who को खबर मिलेगी।'),
                    style: const TextStyle(color: EhColors.text2, fontSize: 13.5)))
          ])
        ]);
  }
}

// ============================================================================ A09 camera cannot see you
class CameraProblemScreen extends StatelessWidget {
  const CameraProblemScreen({super.key});

  @override
  Widget build(BuildContext context) => _DarkFrame(
      title: context.tr('The camera cannot see you', 'ক্যামেরা আপনাকে দেখতে পাচ্ছে না', 'कैमरा आपको नहीं देख पा रहा'),
      bottom: Column(mainAxisSize: MainAxisSize.min, children: [
        FilledButton.icon(
            style: _bigGreen(),
            onPressed: () => context.canPop() ? context.pop() : context.go('/physio/session/in-view'),
            icon: const Icon(Icons.refresh_rounded),
            label: Text(context.tr('Look again', 'আবার দেখুন', 'फिर देखें'))),
        TextButton(
            // Sets already done are kept: finish the session as "partial" so the
            // physiotherapist gets the pain score; with nothing done, just leave.
            onPressed: () => (repos.physio.session?.repsCounted ?? 0) > 0
                ? context.go('/physio/session/done?partial=1')
                : context.go('/physio/today'),
            child: Text(context.tr('Do it later', 'পরে করব', 'बाद में करूँगा'), style: const TextStyle(color: Colors.white70)))
      ]),
      child: ListView(children: [
        CameraStage(
            mode: StageMode.legsOut,
            height: 250,
            children: [Positioned(bottom: 12, left: 12, right: 12, child: Center(child: _viewPill(context, ViewState.feetOut)))]),
        const SizedBox(height: 12),
        Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: Colors.white10, borderRadius: BorderRadius.circular(14)),
            child: Row(children: [
              const Icon(Icons.save_rounded, color: Color(0xFF4ADE80)),
              const SizedBox(width: 8),
              Expanded(
                  child: Text(
                      context.tr('Counting has stopped. What you have done is saved.', 'গোনা থেমে আছে। যতটা করেছেন, তা জমা আছে।',
                          'गिनती रुकी है। जितना किया, वह सेव है।'),
                      style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w600)))
            ])),
        const SizedBox(height: 12),
        for (final (icon, color, text) in [
          (
            Icons.open_with_rounded,
            EhColors.sky,
            context.tr('Step a little further from the phone', 'ফোন থেকে আরও একটু পিছিয়ে যান', 'फ़ोन से थोड़ा और पीछे हटें')
          ),
          (Icons.stay_current_portrait_rounded, EhColors.violet, context.tr('Stand the phone up straight', 'ফোনটা সোজা করে বসান', 'फ़ोन सीधा रखें')),
          (Icons.lightbulb_rounded, EhColors.amber, context.tr('Switch on the room light', 'ঘরের আলো জ্বালান', 'कमरे की बत्ती जलाएँ'))
        ])
          Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Row(children: [
                IconTile(icon, color: color, size: 48),
                const SizedBox(width: 12),
                Expanded(child: Text(text, style: const TextStyle(color: Colors.white, fontSize: 16.5, fontWeight: FontWeight.w600)))
              ]))
      ]));
}
