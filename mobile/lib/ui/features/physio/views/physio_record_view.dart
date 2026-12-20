import 'dart:async';

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/physio_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../../device/pose.dart';
import '../../../../device/recording.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';
import '../../../core/widgets/exercise_figure.dart';
import '../../../core/widgets/pose_camera.dart';
import 'physio_figure.dart';

const _m = EhModule.physio;

/// Physiotherapist: record a new exercise with the phone camera. The pose model
/// on the phone turns each camera frame into body points; only those points are
/// kept, and only the finished stick figure and numbers are sent. The exercise
/// arrives on the web portal as a draft that a physiotherapist approves.
class RecordExerciseScreen extends StatefulWidget {
  const RecordExerciseScreen({super.key, this.repo, this.minSeconds = 3, this.maxSeconds = 15});
  final PhysioRepository? repo;
  final int minSeconds, maxSeconds;

  @override
  State<RecordExerciseScreen> createState() => _RecordExerciseScreenState();
}

enum _Phase { ready, countdown, recording, review, saved }

const _joints = ['knee', 'hip', 'shoulder', 'elbow', 'ankle', 'wrist', 'spine', 'neck'];
const _categories = ['rom', 'strength', 'stretch', 'balance', 'breathing', 'functional', 'neuro'];

String _categoryLabel(BuildContext c, String k) => switch (k) {
      'rom' => c.tr('Range of movement', 'নড়াচড়ার পরিধি', 'गति की सीमा'),
      'strength' => c.tr('Strength', 'শক্তি', 'ताक़त'),
      'stretch' => c.tr('Stretch', 'স্ট্রেচ', 'खिंचाव'),
      'balance' => c.tr('Balance', 'ভারসাম্য', 'संतुलन'),
      'breathing' => c.tr('Breathing', 'শ্বাস', 'साँस'),
      'functional' => c.tr('Daily task', 'দৈনন্দিন কাজ', 'रोज़ का काम'),
      _ => c.tr('Nerves', 'স্নায়ু', 'नसें'),
    };

class _RecordExerciseScreenState extends State<RecordExerciseScreen> {
  PhysioRepository get repo => widget.repo ?? repos.physio;
  _Phase phase = _Phase.ready;
  /// Time since the count-down or the recording started, kept by [ticker] (so tests can run it on fake time).
  Duration elapsed = Duration.zero;
  static const _tick = Duration(milliseconds: 50);
  Timer? ticker;
  final frames = <TimedPose?>[];
  BodyPose? lastPose;
  String? problem;
  RecordedExercise? rec;
  Json? saved;
  bool saving = false;

  final name = TextEditingController(), nameBn = TextEditingController(), nameHi = TextEditingController();
  final region = TextEditingController(), camera = TextEditingController(), steps = TextEditingController(), cue = TextEditingController();
  final angleMin = TextEditingController(), angleMax = TextEditingController();
  String category = 'rom', joint = 'knee';
  int hold = 2;

  @override
  void dispose() {
    ticker?.cancel();
    for (final c in [name, nameBn, nameHi, region, camera, steps, cue, angleMin, angleMax]) {
      c.dispose();
    }
    super.dispose();
  }

  double get seconds => elapsed.inMilliseconds / 1000;

  void _start() {
    setState(() {
      phase = _Phase.countdown;
      problem = null;
      frames.clear();
    });
    elapsed = Duration.zero;
    ticker?.cancel();
    ticker = Timer.periodic(_tick, (_) {
      if (!mounted) return;
      elapsed += _tick;
      if (phase == _Phase.countdown && seconds >= 3) {
        elapsed = Duration.zero;
        setState(() => phase = _Phase.recording);
      } else if (phase == _Phase.recording && seconds >= widget.maxSeconds) {
        _stop();
      } else if (elapsed.inMilliseconds % 200 == 0) {
        setState(() {});
      }
    });
  }

  void _onPose(BodyPose? p) {
    lastPose = p;
    if (phase == _Phase.recording) frames.add(p == null ? null : TimedPose(elapsed, p));
  }

  void _stop() {
    ticker?.cancel();
    try {
      final r = processRecording(frames, minSeconds: widget.minSeconds.toDouble());
      rec = r;
      joint = r.joint.key;
      angleMin.text = '${r.angleMin}';
      angleMax.text = '${r.angleMax}';
      hold = r.holdSeconds.clamp(0, 30);
      if (region.text.isEmpty) region.text = joint[0].toUpperCase() + joint.substring(1);
      if (camera.text.isEmpty) {
        camera.text = r.view == 'side' ? 'Side view, phone at hip height, about 2 m away' : 'Front view, phone at hip height, about 2 m away';
      }
      setState(() => phase = _Phase.review);
    } on RecordingProblem catch (e) {
      setState(() {
        phase = _Phase.ready;
        problem = e.reason;
      });
    }
  }

  void _pickJoint(String j) {
    setState(() => joint = j);
    final r = rec;
    final measured = Joint.byName(j);
    if (r != null && measured != null) {
      final (lo, hi) = r.limitsFor(measured);
      angleMin.text = '$lo';
      angleMax.text = '$hi';
    }
  }

  Future<void> _save() async {
    final r = rec;
    if (r == null || name.text.trim().length < 2) return;
    setState(() => saving = true);
    String? t(TextEditingController c) => c.text.trim().isEmpty ? null : c.text.trim();
    final body = <String, dynamic>{
      'name': name.text.trim(),
      'name_bn': t(nameBn),
      'name_hi': t(nameHi),
      'body_region': t(region),
      'category': category,
      'joint': joint,
      'angle_min': num.tryParse(angleMin.text.trim()),
      'angle_max': num.tryParse(angleMax.text.trim()),
      'hold_seconds': hold,
      'camera_position': t(camera),
      'steps': {
        'en': [for (final l in steps.text.split('\n')) if (l.trim().isNotEmpty) l.trim()]
      },
      'cues': [
        if (t(cue) != null) {'cue_key': 'hold', 'text_en': t(cue)}
      ],
      'figure': r.figure.toJson(),
      'recording': {'seconds': double.parse(r.seconds.toStringAsFixed(1)), 'frames': r.framesSeen, 'kept_frames': r.framesKept, 'view': r.view},
    };
    final res = await repo.saveRecorded(body);
    if (!mounted) return;
    setState(() {
      saving = false;
      saved = res ?? {'queued': true};
      phase = _Phase.saved;
    });
  }

  String _problemText(BuildContext c, String reason) => switch (reason) {
        'too_short' => c.tr('Too short. Record at least ${widget.minSeconds} seconds.', 'খুব ছোট। অন্তত ${widget.minSeconds} সেকেন্ড রেকর্ড করুন।',
            'बहुत छोटा। कम से कम ${widget.minSeconds} सेकंड रिकॉर्ड करें।'),
        'no_movement' => c.tr('No clear movement seen. Do the whole movement 2 or 3 times.', 'স্পষ্ট নড়াচড়া দেখা যায়নি। পুরো নড়াচড়া ২-৩ বার করুন।',
            'साफ़ हलचल नहीं दिखी। पूरी हलचल 2-3 बार करें।'),
        _ => c.tr('The camera could not see a whole person. Step back so the whole body is in view.', 'পুরো শরীর দেখা যায়নি। পিছিয়ে দাঁড়ান।',
            'पूरा शरीर नहीं दिखा। पीछे हटकर खड़े हों।'),
      };

  @override
  Widget build(BuildContext context) => switch (phase) {
        _Phase.review => _review(context),
        _Phase.saved => _saved(context),
        _ => _camera(context),
      };

  // ------------------------------------------------------------------ camera
  Widget _camera(BuildContext context) {
    final recording = phase == _Phase.recording;
    final left = (3 - seconds).ceil().clamp(1, 3);
    return Scaffold(
        backgroundColor: EhColors.midnight,
        body: SafeArea(
            child: Column(children: [
          Padding(
              padding: const EdgeInsets.fromLTRB(4, 4, 12, 4),
              child: Row(children: [
                IconButton(
                    tooltip: context.tr('Close', 'বন্ধ করুন', 'बंद करें'),
                    onPressed: () => context.canPop() ? context.pop() : context.go('/staff/work'),
                    icon: const Icon(Icons.close_rounded, color: Colors.white)),
                Expanded(child: Text(context.tr('Record an exercise', 'ব্যায়াম রেকর্ড করুন', 'व्यायाम रिकॉर्ड करें'), style: ehHeading(18, color: Colors.white))),
                const LangSwitch(light: true)
              ])),
          Expanded(
              child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: PoseCamera(joint: Joint.knee, onPose: _onPose, children: [
                    Positioned(
                        top: 14,
                        left: 14,
                        right: 14,
                        child: Center(
                            child: switch (phase) {
                          _Phase.countdown => StagePillText(context.n(left), big: true),
                          _Phase.recording => StagePillText(
                              '● ${context.n(seconds.floor())} / ${context.n(widget.maxSeconds)} s',
                              color: const Color(0xFFF87171)),
                          _ => StagePillText(context.tr('Whole body in view, then press Record', 'পুরো শরীর ক্যামেরায় রেখে রেকর্ড চাপুন',
                              'पूरा शरीर कैमरे में रखकर रिकॉर्ड दबाएँ')),
                        })),
                    if (problem != null)
                      Positioned(
                          bottom: 14,
                          left: 14,
                          right: 14,
                          child: Container(
                              padding: const EdgeInsets.all(12),
                              decoration: BoxDecoration(color: EhColors.amber, borderRadius: BorderRadius.circular(14)),
                              child: Text(_problemText(context, problem!), style: const TextStyle(fontWeight: FontWeight.w700, color: EhColors.midnight)))),
                  ]))),
          Padding(
              padding: const EdgeInsets.fromLTRB(16, 10, 16, 16),
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                LocalAIBadge(
                    dark: true,
                    text: context.tr('Only body points are kept. No video is stored or sent.', 'শুধু শরীরের বিন্দু রাখা হয়। ভিডিও জমা বা পাঠানো হয় না।',
                        'सिर्फ़ शरीर के बिंदु रखे जाते हैं। वीडियो न सेव होता है, न भेजा जाता है।')),
                const SizedBox(height: 10),
                if (recording)
                  FilledButton.icon(
                      style: FilledButton.styleFrom(backgroundColor: const Color(0xFFDC2626), minimumSize: const Size.fromHeight(58)),
                      onPressed: seconds >= widget.minSeconds ? _stop : null,
                      icon: const Icon(Icons.stop_rounded, size: 30),
                      label: Text(seconds >= widget.minSeconds
                          ? context.tr('Stop', 'থামান', 'रोकें')
                          : context.tr('Keep going…', 'চালিয়ে যান…', 'जारी रखें…')))
                else
                  FilledButton.icon(
                      style: FilledButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size.fromHeight(58)),
                      onPressed: phase == _Phase.ready ? _start : null,
                      icon: const Icon(Icons.fiber_manual_record_rounded, size: 26),
                      label: Text(context.tr('Record (3–15 s)', 'রেকর্ড (৩–১৫ সে)', 'रिकॉर्ड (3–15 से)'))),
              ]))
        ])));
  }

  // ------------------------------------------------------------------ review and save
  Widget _review(BuildContext context) {
    final r = rec!;
    final measured = Joint.byName(joint) != null;
    InputDecoration dec(String label, [String? hint]) => InputDecoration(labelText: label, hintText: hint, border: const OutlineInputBorder());
    return ModulePage(
        module: _m,
        icon: Icons.video_camera_front_rounded,
        title: context.tr('Check the recording', 'রেকর্ডিং দেখে নিন', 'रिकॉर्डिंग जाँचें'),
        subtitle: context.tr('A draft until a physiotherapist approves it', 'ফিজিওথেরাপিস্ট অনুমোদন না করা পর্যন্ত খসড়া', 'फ़िज़ियोथेरेपिस्ट की मंज़ूरी तक मसौदा'),
        bottom: Row(children: [
          Expanded(
              child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(56)),
                  onPressed: () => setState(() => phase = _Phase.ready),
                  icon: const Icon(Icons.replay_rounded),
                  label: Text(context.tr('Record again', 'আবার রেকর্ড', 'फिर से रिकॉर्ड')))),
          const SizedBox(width: 10),
          Expanded(
              child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size.fromHeight(56)),
                  onPressed: saving || name.text.trim().length < 2 ? null : _save,
                  icon: const Icon(Icons.cloud_upload_rounded),
                  label: Text(context.tr('Save draft', 'খসড়া রাখুন', 'मसौदा सहेजें')))),
        ]),
        children: [
          EhCard(
              child: Column(children: [
            Center(child: ExerciseFigure(figure: r.figure, size: 220, animate: true)),
            const SizedBox(height: 8),
            Wrap(spacing: 6, runSpacing: 6, alignment: WrapAlignment.center, children: [
              ColorChip('${context.n(r.seconds.toStringAsFixed(1))} s', color: _m.color, icon: Icons.timer_rounded),
              ColorChip(context.tr('${r.figure.frames.length} key poses', '${context.n(r.figure.frames.length)}টি মূল ভঙ্গি', '${r.figure.frames.length} मुख्य मुद्राएँ'),
                  color: _m.color, icon: Icons.burst_mode_rounded),
              ColorChip(r.view == 'side' ? context.tr('Side view', 'পাশ থেকে', 'बगल से') : context.tr('Front view', 'সামনে থেকে', 'सामने से'),
                  color: _m.color, icon: Icons.videocam_rounded),
            ]),
          ])),
          SectionTitle(context.tr('Name', 'নাম', 'नाम'), icon: Icons.badge_rounded),
          TextField(controller: name, decoration: dec('English *'), onChanged: (_) => setState(() {})),
          TextField(controller: nameBn, decoration: dec('বাংলা')),
          TextField(controller: nameHi, decoration: dec('हिंदी')),
          SectionTitle(context.tr('What it works on', 'কী নিয়ে কাজ', 'किस पर काम'), icon: Icons.accessibility_new_rounded),
          TextField(controller: region, decoration: dec(context.tr('Body region', 'শরীরের অংশ', 'शरीर का हिस्सा'))),
          FilterChips(
              options: [for (final c in _categories) _categoryLabel(context, c)],
              selected: _categories.indexOf(category),
              color: _m.color,
              onSelected: (i) => setState(() => category = _categories[i])),
          SectionTitle(context.tr('Joint measured', 'যে জয়েন্ট মাপা হবে', 'मापा जाने वाला जोड़'), icon: Icons.straighten_rounded,
              trailing: ColorChip(context.tr('Suggested: ${r.joint.key}', 'প্রস্তাব: ${r.joint.key}', 'सुझाव: ${r.joint.key}'), color: _m.color, icon: Icons.auto_awesome_rounded)),
          FilterChips(options: _joints, selected: _joints.indexOf(joint), color: _m.color, onSelected: (i) => _pickJoint(_joints[i])),
          Row(children: [
            Expanded(child: TextField(controller: angleMin, keyboardType: TextInputType.number, decoration: dec(context.tr('Lowest °', 'সর্বনিম্ন °', 'न्यूनतम °')))),
            const SizedBox(width: 10),
            Expanded(child: TextField(controller: angleMax, keyboardType: TextInputType.number, decoration: dec(context.tr('Highest °', 'সর্বোচ্চ °', 'अधिकतम °')))),
          ]),
          Text(
              measured
                  ? context.tr('Filled in from the angles seen in the recording. Change them if needed.', 'রেকর্ডিংয়ে দেখা কোণ থেকে বসানো। দরকার হলে বদলান।',
                      'रिकॉर्डिंग में दिखे कोण से भरा गया। ज़रूरत हो तो बदलें।')
                  : context.tr('The camera does not measure this joint: set the limits by hand.', 'ক্যামেরা এই জয়েন্ট মাপে না: সীমা নিজে বসান।',
                      'कैमरा यह जोड़ नहीं मापता: सीमा ख़ुद भरें।'),
              style: const TextStyle(color: EhColors.text3, fontSize: 13)),
          Row(children: [
            Expanded(child: Text(context.tr('Hold at the top', 'উপরে ধরে রাখা', 'ऊपर रोकना'), style: ehHeading(16))),
            IconButton.outlined(onPressed: hold > 0 ? () => setState(() => hold--) : null, icon: const Icon(Icons.remove_rounded)),
            SizedBox(width: 64, child: Text('${context.n(hold)} s', textAlign: TextAlign.center, style: ehHeading(20))),
            IconButton.outlined(onPressed: hold < 60 ? () => setState(() => hold++) : null, icon: const Icon(Icons.add_rounded)),
          ]),
          SectionTitle(context.tr('Camera and steps', 'ক্যামেরা ও ধাপ', 'कैमरा और चरण'), icon: Icons.videocam_rounded),
          TextField(controller: camera, decoration: dec(context.tr('Camera position', 'ক্যামেরার জায়গা', 'कैमरे की जगह'))),
          TextField(
              controller: steps,
              minLines: 3,
              maxLines: 6,
              decoration: dec(context.tr('Steps (optional, one per line)', 'ধাপ (ইচ্ছা হলে, প্রতি লাইনে একটি)', 'चरण (चाहें तो, हर पंक्ति में एक)'))),
          TextField(controller: cue, decoration: dec(context.tr('Spoken cue at the top (optional)', 'উপরে বলার কথা (ইচ্ছা হলে)', 'ऊपर बोलने का संकेत (चाहें तो)'), 'Hold it there.')),
        ]);
  }

  Widget _saved(BuildContext context) {
    final queued = saved?['queued'] == true;
    return ModulePage(
        module: _m,
        icon: Icons.check_circle_rounded,
        title: queued ? context.tr('Saved on this phone', 'এই ফোনে রাখা হলো', 'इस फ़ोन पर सहेजा') : context.tr('Draft saved', 'খসড়া রাখা হলো', 'मसौदा सहेजा'),
        bottom: FilledButton.icon(
            style: FilledButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size.fromHeight(56)),
            onPressed: () => setState(() {
                  phase = _Phase.ready;
                  rec = null;
                  saved = null;
                  for (final c in [name, nameBn, nameHi, region, camera, steps, cue]) {
                    c.clear();
                  }
                }),
            icon: const Icon(Icons.fiber_manual_record_rounded),
            label: Text(context.tr('Record another', 'আরেকটি রেকর্ড', 'एक और रिकॉर्ड'))),
        children: [
          if (rec != null) Center(child: ExerciseFigure(figure: rec!.figure, size: 180, animate: true)),
          EhCard(
              color: EhColors.goodTint,
              child: Text(
                  queued
                      ? context.tr('It will be sent when the phone is online.', 'ফোন অনলাইনে এলে পাঠানো হবে।', 'फ़ोन ऑनलाइन होने पर भेजा जाएगा।')
                      : context.tr('"${name.text}" is in the exercise library as a recorded draft. A physiotherapist approves it on the web portal before it can be prescribed.',
                          '"${name.text}" ব্যায়াম তালিকায় খসড়া হিসেবে আছে। প্রেসক্রাইব করার আগে ফিজিওথেরাপিস্ট ওয়েব পোর্টালে অনুমোদন করবেন।',
                          '"${name.text}" व्यायाम सूची में मसौदे के रूप में है। लिखने से पहले फ़िज़ियोथेरेपिस्ट वेब पोर्टल पर मंज़ूरी देंगे।'),
                  style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w600))),
          if (!queued && saved?['gif_url'] != null)
            Builder(
                builder: (context) => TextButton.icon(
                    onPressed: () => shareGif(context, url: repo.absoluteUrl('${saved!['gif_url']}'), name: name.text, repo: repo),
                    icon: const Icon(Icons.share_rounded),
                    label: Text(context.tr('Share the moving picture (GIF)', 'চলমান ছবি (GIF) পাঠান', 'चलती तस्वीर (GIF) भेजें')))),
        ]);
  }
}

/// A dark pill on the camera picture.
class StagePillText extends StatelessWidget {
  const StagePillText(this.text, {super.key, this.big = false, this.color = Colors.white});
  final String text;
  final bool big;
  final Color color;

  @override
  Widget build(BuildContext context) => Container(
      padding: EdgeInsets.symmetric(horizontal: big ? 22 : 14, vertical: big ? 10 : 8),
      decoration: BoxDecoration(color: Colors.black.withValues(alpha: 0.5), borderRadius: BorderRadius.circular(999)),
      child: Text(text, textAlign: TextAlign.center, style: TextStyle(color: color, fontWeight: FontWeight.w700, fontSize: big ? 40 : 15)));
}
