import 'dart:async';

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/repository.dart';
import '../../../../data/repositories/scribe_repository.dart';
import '../../../../data/services/locator.dart';
import '../../../../device/speech.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

const _m = EhModule.scribe;

(Tone, String, IconData, Color) stateStyle(String s) => switch (s) {
      'not_started' => (Tone.info, 'Next patient', Icons.person_add_alt_1_rounded, EhColors.cobalt),
      'recording' => (Tone.critical, 'Recording', Icons.fiber_manual_record_rounded, EhColors.rose),
      'needs_check' => (Tone.watch, 'To check', Icons.rule_rounded, EhColors.amber),
      'draft_ready' => (Tone.info, 'Draft ready', Icons.edit_document, EhColors.violet),
      'signed_not_sent' => (Tone.watch, 'Signed, not sent', Icons.cloud_off_rounded, EhColors.amber),
      _ => (Tone.good, 'Signed', Icons.verified_rounded, EhColors.green)
    };

// ============================================================================ A01 today
class ScribeTodayScreen extends StatefulWidget {
  const ScribeTodayScreen({super.key, ScribeRepository? repo}) : _repo = repo;
  final ScribeRepository? _repo;
  ScribeRepository get repo => _repo ?? repos.scribe;

  @override
  State<ScribeTodayScreen> createState() => _ScribeTodayScreenState();
}

class _ScribeTodayScreenState extends State<ScribeTodayScreen> {
  int filter = 0;
  static const filters = ['All', 'To check', 'Draft', 'Signed'];

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: widget.repo.today,
      builder: (context, d, live, reload) {
        final all = (d['items'] as List).cast<Json>();
        final items = all.where((i) {
          final s = '${i['state']}';
          return switch (filter) { 1 => s == 'needs_check', 2 => s == 'draft_ready', 3 => s.startsWith('signed'), _ => true };
        }).toList();
        final c = d['counts'] as Json;
        return ModulePage(
            module: _m,
            live: live,
            icon: Icons.mic_rounded,
            title: (c['to_check'] as num) > 0 ? '${c['to_check']} notes to check' : 'Today',
            subtitle: '${d['room']}',
            onRefresh: () async => reload(),
            actions: [
              HeroAction(Icons.notifications_rounded, badge: (d['unread'] as num) > 0, tooltip: 'Notifications', onTap: () => context.push('/staff/alerts'))
            ],
            stats: [
              HeroStat('${c['all']}', 'today', icon: Icons.people_alt_rounded),
              HeroStat('${c['to_check']}', 'to check', icon: Icons.rule_rounded),
              HeroStat('${c['signed']}', 'signed', icon: Icons.verified_rounded)
            ],
            children: [
              FilterChips(options: filters, selected: filter, onSelected: (i) => setState(() => filter = i), color: _m.color),
              for (final i in items) _card(context, i)
            ]);
      });

  Widget _card(BuildContext context, Json i) {
    final s = '${i['state']}';
    final (tone, word, icon, color) = stateStyle(s);
    final name = '${i['name']}';
    final (label, onTap) = switch (s) {
      'not_started' => ('Start consultation', () => context.push('/scribe/consult/${i['encounter_id']}/consent')),
      'needs_check' => ('Check the note', () => context.push('/scribe/note/${i['note_id']}/check')),
      'draft_ready' => ('Read and sign', () => context.push('/scribe/note/${i['note_id']}/sign')),
      _ => (null, null)
    };
    return TaskCard(
        color: color,
        icon: icon,
        leading: Column(children: [
          IconTile(icon, color: color, size: 46),
          const SizedBox(height: 4),
          Text('${i['time']}', style: const TextStyle(fontWeight: FontWeight.w800, color: EhColors.text2))
        ]),
        chip: StatusChip(word, tone: tone, icon: icon),
        title: name,
        subtitle: '${i['why']}',
        actionLabel: label,
        actionIcon: s == 'not_started' ? Icons.mic_rounded : Icons.arrow_forward_rounded,
        onTap: onTap);
  }
}

// ============================================================================ A02 ask for consent
class ConsentScreen extends StatefulWidget {
  const ConsentScreen({super.key, required this.visitId, ScribeRepository? repo}) : _repo = repo;
  final String visitId;
  final ScribeRepository? _repo;
  ScribeRepository get repo => _repo ?? repos.scribe;

  @override
  State<ConsentScreen> createState() => _ConsentScreenState();
}

class _ConsentScreenState extends State<ConsentScreen> {
  bool busy = false;

  Future<void> _answer(bool agreed) async {
    setState(() => busy = true);
    final id = await widget.repo.start(visitId: widget.visitId, agreed: agreed);
    if (!mounted) return;
    setState(() => busy = false);
    if (!agreed || id == null) {
      toast(context, 'Declined. Nothing was recorded. Write the note yourself.', icon: Icons.do_not_disturb_on_rounded, color: EhColors.amber);
      context.go('/scribe/today');
    } else {
      context.pushReplacement('/scribe/consult/$id/record');
    }
  }

  @override
  Widget build(BuildContext context) => ModulePage(
          module: _m,
          icon: Icons.record_voice_over_rounded,
          title: 'Ask before you record',
          subtitle: 'Read this to Sharmila Dutta. Recording starts only after she agrees.',
          heroBottom: const StatusChip('Waiting for the answer', tone: Tone.watch, icon: Icons.hourglass_top_rounded, big: true),
          bottom: Row(children: [
            Expanded(
                child: OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(foregroundColor: EhColors.critical, minimumSize: const Size.fromHeight(58)),
                    onPressed: busy ? null : () => _answer(false),
                    icon: const Icon(Icons.thumb_down_alt_rounded),
                    label: const Text('Declined'))),
            const SizedBox(width: 10),
            Expanded(
                child: FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: EhColors.green, minimumSize: const Size.fromHeight(58)),
                    onPressed: busy ? null : () => _answer(true),
                    icon: const Icon(Icons.thumb_up_alt_rounded),
                    label: const Text('Patient agreed')))
          ]),
          children: [
            _sentence(
                'Say this in Bengali',
                'আপনার অনুমতি থাকলে আমাদের কথাবার্তা রেকর্ড করে আমি নোট লিখব। রেকর্ডিং এই ক্লিনিকের ভেতরেই থাকবে, আর আমি সই করার পরে মুছে ফেলা হবে। আপনি কি রাজি?',
                EhColors.pink,
                'বাং'),
            _sentence(
                'Or in English',
                'With your permission, I will record our conversation to write my notes. The recording stays inside this clinic and is deleted after I sign. Do you agree?',
                EhColors.cobalt,
                'EN'),
            Row(children: [
              const Icon(Icons.info_outline_rounded, color: EhColors.text3, size: 18),
              const SizedBox(width: 6),
              Expanded(
                  child: Text('If the patient declines, nothing is recorded and you write the note yourself.', style: Theme.of(context).textTheme.bodySmall))
            ])
          ]);

  Widget _sentence(String label, String text, Color color, String tag) => EhCard(
      strip: color,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(8)),
              child: Text(tag, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w800))),
          const SizedBox(width: 8),
          Expanded(child: Text(label, style: const TextStyle(fontWeight: FontWeight.w700, color: EhColors.text2))),
          IconButton.filledTonal(
              tooltip: 'Play the sentence aloud',
              onPressed: () => toast(context, 'Playing the sentence', icon: Icons.volume_up_rounded),
              icon: const Icon(Icons.volume_up_rounded))
        ]),
        const SizedBox(height: 8),
        Text(text, style: const TextStyle(fontSize: 17, height: 1.5, color: EhColors.midnight, fontWeight: FontWeight.w500))
      ]));
}

// ============================================================================ A03 recording
const _languages = {'bn': 'Bengali', 'en': 'English', 'hi': 'Hindi'};

class RecordingScreen extends StatefulWidget {
  const RecordingScreen({super.key, required this.visitId, ScribeRepository? repo}) : _repo = repo;
  final String visitId;
  final ScribeRepository? _repo;
  ScribeRepository get repo => _repo ?? repos.scribe;

  @override
  State<RecordingScreen> createState() => _RecordingScreenState();
}

class _RecordingScreenState extends State<RecordingScreen> {
  /// Ticks every second; only the clock listens, the rest of the screen does not rebuild.
  final seconds = ValueNotifier(0);
  bool paused = false, stopping = false;
  String language = 'bn';
  String caption = '';
  String? error;
  final heard = <HeardSegment>[];
  late final speech = devices.speech([for (final h in ScribeRepository.demoHeard) (h.$2, h.$3)]);
  final subs = <StreamSubscription<Object>>[];
  late final Timer timer = Timer.periodic(const Duration(seconds: 1), (_) {
    if (!paused && mounted) seconds.value++;
  });

  @override
  void initState() {
    super.initState();
    timer;
    subs
      ..add(speech.caption.listen((c) => setState(() => caption = c)))
      ..add(speech.segments.listen((h) => setState(() => heard.add(h))));
    _listen();
  }

  Future<void> _listen() async {
    final e = await speech.start(language);
    if (mounted) setState(() => error = e);
  }

  Future<void> _setLanguage(String l) async {
    setState(() => language = l);
    await speech.stop();
    await _listen();
  }

  @override
  void dispose() {
    timer.cancel();
    seconds.dispose();
    for (final s in subs) {
      s.cancel();
    }
    speech.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final last = heard.isEmpty ? null : heard.last;
    final top = MediaQuery.paddingOf(context).top;
    return Scaffold(
        backgroundColor: EhColors.midnight,
        body: Container(
            decoration: const BoxDecoration(
                gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [Color(0xFF0F3D3A), EhColors.midnight])),
            padding: EdgeInsets.fromLTRB(16, top + 8, 16, 16),
            child: Column(children: [
              Row(children: [
                IconButton(tooltip: 'Back', onPressed: () => context.pop(), icon: const Icon(Icons.arrow_back_rounded, color: Colors.white)),
                const Spacer(),
                const LocalAIBadge(dark: true)
              ]),
              const SizedBox(height: 10),
              const Text('Sharmila Dutta, 38', style: TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w700)),
              const Text('Patient agreed at 11:42', style: TextStyle(color: Colors.white60)),
              const Spacer(),
              Container(
                  width: 220,
                  height: 220,
                  decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      gradient: RadialGradient(colors: [(paused ? EhColors.amber : EhColors.teal).withValues(alpha: 0.5), Colors.transparent])),
                  alignment: Alignment.center,
                  child: Column(mainAxisSize: MainAxisSize.min, children: [
                    ValueListenableBuilder<int>(
                        valueListenable: seconds,
                        builder: (_, s, _) => Text('${(s ~/ 60).toString().padLeft(2, '0')}:${(s % 60).toString().padLeft(2, '0')}',
                            style: ehHeading(56, color: Colors.white, weight: FontWeight.w700))),
                    StatusChip(paused ? 'Paused' : 'Listening',
                        tone: paused ? Tone.watch : Tone.good, icon: paused ? Icons.pause_rounded : Icons.graphic_eq_rounded, big: true)
                  ])),
              const SizedBox(height: 16),
              Waveform(color: paused ? EhColors.amber : EhColors.aqua, active: !paused, height: 64, bars: 40),
              const Spacer(),
              SpeakerToggle(speaker: speech.speaker, onChanged: (s) => setState(() => speech.speaker = s)),
              const SizedBox(height: 10),
              Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.08), borderRadius: BorderRadius.circular(18)),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      const Expanded(
                          child: Text('Heard just now', style: TextStyle(color: Colors.white60, fontWeight: FontWeight.w700), overflow: TextOverflow.ellipsis)),
                      if (last != null) ...[
                        ColorChip(last.speaker == 'patient' ? 'Patient' : 'Doctor', color: last.speaker == 'patient' ? EhColors.pink : EhColors.sky),
                        const SizedBox(width: 6)
                      ],
                      ColorChip(_languages[last?.language ?? language]!, color: EhColors.amber)
                    ]),
                    const SizedBox(height: 8),
                    AnimatedSwitcher(
                        duration: const Duration(milliseconds: 300),
                        child: Text(error ?? (caption.isEmpty ? 'Listening…' : caption),
                            key: ValueKey(error ?? caption),
                            style: TextStyle(
                                color: error == null ? Colors.white : const Color(0xFFFF6B81), fontSize: 18, height: 1.4, fontWeight: FontWeight.w500)))
                  ])),
              const SizedBox(height: 8),
              Wrap(spacing: 8, children: [
                for (final MapEntry(:key, :value) in _languages.entries)
                  ChoiceChip(label: Text(value), selected: language == key, onSelected: stopping ? null : (_) => _setLanguage(key))
              ]),
              const SizedBox(height: 14),
              Row(children: [
                IconButton.filled(
                    iconSize: 32,
                    style: IconButton.styleFrom(backgroundColor: Colors.white.withValues(alpha: 0.15), minimumSize: const Size(64, 64)),
                    tooltip: paused ? 'Resume' : 'Pause recording',
                    onPressed: () {
                      setState(() => paused = !paused);
                      paused ? speech.pause() : speech.resume();
                      widget.repo.pause(widget.visitId, paused);
                    },
                    icon: Icon(paused ? Icons.play_arrow_rounded : Icons.pause_rounded, color: Colors.white)),
                const SizedBox(width: 12),
                Expanded(
                    child: FilledButton.icon(
                        style: FilledButton.styleFrom(backgroundColor: EhColors.rose, minimumSize: const Size.fromHeight(64)),
                        onPressed: stopping
                            ? null
                            : () async {
                                setState(() => stopping = true);
                                await speech.stop();
                                final r = await widget.repo.stop(widget.visitId, seconds.value, heard);
                                if (!context.mounted) return;
                                if (r['offline'] == true) {
                                  context.pushReplacement('/scribe/consult/${widget.visitId}/offline');
                                } else {
                                  context.pushReplacement('/scribe/note/${r['note_id']}/check');
                                }
                              },
                        icon: stopping
                            ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 3))
                            : const Icon(Icons.stop_rounded, size: 30),
                        label: const Text('Stop and draft the note')))
              ])
            ])));
  }
}

/// Big two-way "Doctor / Patient" switch: tap anywhere on it to flip (no keyboard, no aiming).
/// The selected speaker goes on every segment heard from then on.
class SpeakerToggle extends StatelessWidget {
  const SpeakerToggle({super.key, required this.speaker, required this.onChanged});
  final String speaker;
  final ValueChanged<String> onChanged;

  @override
  Widget build(BuildContext context) {
    final patient = speaker == 'patient';
    Widget half(String label, IconData icon, Color color, bool on) => Expanded(
        child: AnimatedContainer(
            duration: const Duration(milliseconds: 200),
            alignment: Alignment.center,
            decoration: BoxDecoration(color: on ? color : Colors.transparent, borderRadius: BorderRadius.circular(32)),
            child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Row(mainAxisSize: MainAxisSize.min, children: [
                  Icon(icon, color: on ? Colors.white : Colors.white54, size: 26),
                  const SizedBox(width: 8),
                  Text(label, style: ehHeading(20, color: on ? Colors.white : Colors.white54, weight: FontWeight.w700))
                ]))));
    return Semantics(
        button: true,
        toggled: patient,
        label: 'Speaker: ${patient ? 'Patient' : 'Doctor'}. Tap to switch.',
        excludeSemantics: true,
        child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => onChanged(patient ? 'doctor' : 'patient'),
            child: Container(
                height: 64,
                padding: const EdgeInsets.all(4),
                decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(36)),
                child: Row(children: [
                  half('Doctor', Icons.medical_services_rounded, EhColors.sky, !patient),
                  half('Patient', Icons.person_rounded, EhColors.pink, patient)
                ]))));
  }
}

// ============================================================================ A07 cannot reach the clinic server
class ScribeOfflineScreen extends StatefulWidget {
  const ScribeOfflineScreen({super.key, required this.visitId, ScribeRepository? repo}) : _repo = repo;
  final String visitId;
  final ScribeRepository? _repo;
  ScribeRepository get repo => _repo ?? repos.scribe;

  @override
  State<ScribeOfflineScreen> createState() => _ScribeOfflineScreenState();
}

class _ScribeOfflineScreenState extends State<ScribeOfflineScreen> {
  DateTime last = DateTime.now();
  bool trying = false;

  Future<void> _retry() async {
    setState(() => trying = true);
    final ok = await widget.repo.ping();
    final sent = ok ? await syncService.sync(force: true) : 0;
    if (!mounted) return;
    setState(() {
      trying = false;
      last = DateTime.now();
    });
    toast(context, ok ? 'Connected. $sent item(s) sent.' : 'Still no connection. Trying again every minute.',
        icon: ok ? Icons.cloud_done_rounded : Icons.cloud_off_rounded, color: ok ? EhColors.good : EhColors.amber);
  }

  @override
  Widget build(BuildContext context) {
    final hm = '${last.hour.toString().padLeft(2, '0')}:${last.minute.toString().padLeft(2, '0')}';
    return ModulePage(
        module: _m,
        icon: Icons.cloud_off_rounded,
        title: 'Cannot reach the clinic server',
        subtitle: 'The recording for Sharmila Dutta is safe on this phone. It is sent when the connection returns.',
        gradient: const LinearGradient(colors: [Color(0xFF334155), Color(0xFF0F766E), EhColors.teal]),
        heroBottom: const StatusChip('No connection to the clinic', tone: Tone.watch, icon: Icons.wifi_off_rounded, big: true),
        bottom: Column(mainAxisSize: MainAxisSize.min, children: [
          FilledButton.icon(
              style: FilledButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size.fromHeight(52)),
              onPressed: trying ? null : _retry,
              icon: const Icon(Icons.refresh_rounded),
              label: const Text('Try again now')),
          const SizedBox(height: 8),
          OutlinedButton.icon(
              style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(52)),
              onPressed: () => context.go('/scribe/today'),
              icon: const Icon(Icons.skip_next_rounded),
              label: const Text('Go on to the next patient'))
        ]),
        children: [
          EhCard(
              child: Column(children: [
            _step(Icons.mic_rounded, 'Recording', '6 min 12 s, ended 11:48', const StatusChip('Safe on this phone', tone: Tone.good, icon: Icons.lock_rounded),
                EhColors.green),
            const Divider(height: 22),
            _step(Icons.subtitles_rounded, 'Transcript', 'Made on this phone', const StatusChip('Ready', tone: Tone.good), EhColors.teal),
            const Divider(height: 22),
            _step(Icons.edit_document, 'Draft note', 'Written on the clinic server',
                const StatusChip('Waiting', tone: Tone.watch, icon: Icons.hourglass_top_rounded), EhColors.amber)
          ])),
          Row(children: [
            if (trying)
              const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2.5))
            else
              const Icon(Icons.sync_rounded, color: EhColors.text3),
            const SizedBox(width: 8),
            Expanded(child: Text('Last tried at $hm. Trying again every minute.', style: const TextStyle(color: EhColors.text2, fontWeight: FontWeight.w600)))
          ]),
          const LocalAIBadge(text: 'You can keep recording. Each one waits here until it is sent.')
        ]);
  }

  Widget _step(IconData icon, String title, String sub, Widget chip, Color color) => Row(children: [
        IconTile(icon, color: color, size: 46),
        const SizedBox(width: 12),
        Expanded(
            child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [Text(title, style: ehHeading(16)), Text(sub, style: const TextStyle(color: EhColors.text3, fontSize: 13.5))])),
        chip
      ]);
}

// ============================================================================ A04 check the note
class NoteCheckScreen extends StatefulWidget {
  const NoteCheckScreen({super.key, required this.noteId, ScribeRepository? repo}) : _repo = repo;
  final String noteId;
  final ScribeRepository? _repo;
  ScribeRepository get repo => _repo ?? repos.scribe;

  @override
  State<NoteCheckScreen> createState() => _NoteCheckScreenState();
}

class _NoteCheckScreenState extends State<NoteCheckScreen> {
  String? selected = 'l4';
  final edits = <String, String>{};
  static const colors = {
    'complaints': EhColors.pink,
    'history': EhColors.amber,
    'examination': EhColors.sky,
    'assessment': EhColors.violet,
    'plan': EhColors.green
  };
  static const icons = {
    'complaints': Icons.sick_rounded,
    'history': Icons.history_edu_rounded,
    'examination': Icons.monitor_heart_rounded,
    'assessment': Icons.psychology_rounded,
    'plan': Icons.checklist_rounded
  };

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => widget.repo.note(widget.noteId),
      builder: (context, d, live, _) {
        final sections = (d['sections'] as List).cast<Json>();
        final toCheck =
            sections.fold<int>(0, (a, s) => a + (s['lines'] as List).cast<Json>().where((l) => l['check'] == true && !edits.containsKey(l['id'])).length);
        return ModulePage(
            module: _m,
            live: live,
            title: 'Check the note',
            subtitle: '${d['patient']}, visit at ${d['time']}',
            heroBottom: Row(children: [
              const _Steps(step: 1),
              const Spacer(),
              StatusChip(toCheck == 0 ? 'All checked' : '$toCheck to check', tone: toCheck == 0 ? Tone.good : Tone.watch, big: true)
            ]),
            bottom: FilledButton.icon(
                style: FilledButton.styleFrom(backgroundColor: _m.color),
                onPressed: () async {
                  unawaited(widget.repo.confirmNote(widget.noteId));
                  unawaited(context.push('/scribe/note/${widget.noteId}/medicines'));
                },
                icon: const Icon(Icons.medication_rounded),
                label: const Text('Note is correct, check medicines')),
            children: [for (final s in sections) _section(context, s)]);
      });

  Widget _section(BuildContext context, Json s) {
    final key = '${s['key']}';
    final color = colors[key] ?? EhColors.teal;
    final lines = (s['lines'] as List).cast<Json>();
    final check = lines.any((l) => l['check'] == true && !edits.containsKey(l['id']));
    return EhCard(
        strip: color,
        border: check ? EhColors.amber : null,
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            IconTile(icons[key] ?? Icons.notes_rounded, color: color, size: 36, soft: true),
            const SizedBox(width: 10),
            Expanded(child: Text('${s['title']}', style: ehHeading(17))),
            if (check) const StatusChip('Check this', tone: Tone.watch, icon: Icons.priority_high_rounded)
          ]),
          const SizedBox(height: 8),
          for (final l in lines)
            InkWell(
                borderRadius: BorderRadius.circular(12),
                onTap: () => setState(() => selected = selected == l['id'] ? null : '${l['id']}'),
                onLongPress: () => _edit(context, l),
                child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(8),
                    decoration:
                        BoxDecoration(color: selected == l['id'] ? color.withValues(alpha: 0.1) : Colors.transparent, borderRadius: BorderRadius.circular(12)),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      _lineText(l),
                      if (selected == l['id']) ...[
                        const SizedBox(height: 8),
                        Container(
                            padding: const EdgeInsets.all(10),
                            decoration: BoxDecoration(
                                color: Colors.white, borderRadius: BorderRadius.circular(12), border: Border.all(color: color.withValues(alpha: 0.5))),
                            child: Row(children: [
                              IconButton.filled(
                                  style: IconButton.styleFrom(backgroundColor: color),
                                  tooltip: 'Play the source words',
                                  onPressed: () => toast(context, 'Playing from ${l['source']}', icon: Icons.play_arrow_rounded),
                                  icon: const Icon(Icons.play_arrow_rounded)),
                              const SizedBox(width: 8),
                              Expanded(
                                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                Text('${l['source'] == '' ? 'Source' : l['source']} said',
                                    style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: EhColors.text3)),
                                Text('${l['said'] ?? '…'}', style: const TextStyle(fontSize: 15, fontStyle: FontStyle.italic, color: EhColors.midnight))
                              ])),
                              IconButton(tooltip: 'Edit', onPressed: () => _edit(context, l), icon: const Icon(Icons.edit_rounded))
                            ]))
                      ]
                    ])))
        ]));
  }

  Widget _lineText(Json l) {
    final text = edits['${l['id']}'] ?? '${l['text']}';
    final unclear = l['unclear'] as String?;
    if (unclear == null || !text.contains(unclear) || edits.containsKey(l['id'])) {
      return Text(text, style: const TextStyle(fontSize: 16, height: 1.45, color: EhColors.midnight));
    }
    final i = text.indexOf(unclear);
    return Text.rich(TextSpan(style: const TextStyle(fontSize: 16, height: 1.45, color: EhColors.midnight), children: [
      TextSpan(text: text.substring(0, i)),
      TextSpan(
          text: unclear,
          style: const TextStyle(
              decoration: TextDecoration.underline,
              decorationColor: EhColors.amber,
              decorationThickness: 3,
              decorationStyle: TextDecorationStyle.wavy,
              backgroundColor: EhColors.watchTint)),
      TextSpan(text: text.substring(i + unclear.length))
    ]));
  }

  Future<void> _edit(BuildContext context, Json l) async {
    final c = TextEditingController(text: edits['${l['id']}'] ?? '${l['text']}');
    final v = await showEhSheet<String>(
        context,
        Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 20),
            child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text('Edit the line', style: ehHeading(20)),
              const SizedBox(height: 10),
              TextField(controller: c, maxLines: 4, autofocus: true),
              const SizedBox(height: 10),
              FilledButton(style: FilledButton.styleFrom(backgroundColor: _m.color), onPressed: () => Navigator.pop(context, c.text), child: const Text('Save'))
            ])));
    if (v != null && mounted) {
      setState(() => edits['${l['id']}'] = v);
      unawaited(widget.repo.editLine(widget.noteId, '${l['id']}', v));
    }
  }
}

class _Steps extends StatelessWidget {
  const _Steps({required this.step});
  final int step;

  @override
  Widget build(BuildContext context) => Row(children: [
        for (final (i, s) in const ['Note', 'Medicines', 'Sign'].indexed) ...[
          Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
              decoration: BoxDecoration(
                  color: i + 1 == step ? Colors.white : Colors.white.withValues(alpha: i + 1 < step ? 0.45 : 0.18), borderRadius: BorderRadius.circular(999)),
              child: Text(s, style: TextStyle(fontWeight: FontWeight.w800, fontSize: 12.5, color: i + 1 == step ? _m.deep : Colors.white))),
          if (i < 2) const SizedBox(width: 4)
        ]
      ]);
}

// ============================================================================ A05 check medicines
class MedicinesCheckScreen extends StatefulWidget {
  const MedicinesCheckScreen({super.key, required this.noteId, ScribeRepository? repo}) : _repo = repo;
  final String noteId;
  final ScribeRepository? _repo;
  ScribeRepository get repo => _repo ?? repos.scribe;

  @override
  State<MedicinesCheckScreen> createState() => _MedicinesCheckScreenState();
}

class _MedicinesCheckScreenState extends State<MedicinesCheckScreen> {
  final chosen = <String, String>{};
  final kept = <String>{};

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => widget.repo.prescription(widget.noteId),
      builder: (context, d, live, _) {
        final items = (d['items'] as List).cast<Json>();
        final open = items.where((i) => i['state'] == 'unmatched' && !chosen.containsKey(i['id']) && !kept.contains(i['id'])).length;
        return ModulePage(
            module: _m,
            live: live,
            title: 'Check medicines',
            subtitle: '${d['patient']}, ${items.length} medicines',
            heroBottom: Row(children: [
              const _Steps(step: 2),
              const Spacer(),
              StatusChip(open == 0 ? 'All matched' : '$open to check', tone: open == 0 ? Tone.good : Tone.watch, big: true)
            ]),
            bottom: FilledButton.icon(
                style: FilledButton.styleFrom(backgroundColor: _m.color),
                onPressed: () {
                  widget.repo.confirmRx(widget.noteId);
                  context.push('/scribe/note/${widget.noteId}/sign');
                },
                icon: const Icon(Icons.draw_rounded),
                label: const Text('Medicines are right, go to sign')),
            children: [for (final i in items) _item(context, i)]);
      });

  Widget _item(BuildContext context, Json i) {
    final id = '${i['id']}';
    final unmatched = i['state'] == 'unmatched' && !chosen.containsKey(id) && !kept.contains(id);
    final name = chosen[id] ?? '${i['name']}';
    return EhCard(
        strip: unmatched ? EhColors.amber : EhColors.green,
        border: unmatched ? EhColors.amber : null,
        onTap: unmatched ? () => _pick(context, i) : null,
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            IconTile(Icons.medication_liquid_rounded, color: unmatched ? EhColors.amber : EhColors.green, size: 44),
            const SizedBox(width: 12),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(name, style: ehHeading(17, color: unmatched ? EhColors.watch : EhColors.midnight)),
              Text('${i['dose']}', style: const TextStyle(color: EhColors.text2))
            ])),
            unmatched
                ? const StatusChip('Check this', tone: Tone.watch, icon: Icons.priority_high_rounded)
                : StatusChip(kept.contains(id) ? 'Kept as spoken' : 'Matched', tone: kept.contains(id) ? Tone.watch : Tone.good)
          ]),
          const SizedBox(height: 6),
          Row(children: [
            SourceChip('${i['source']}', icon: Icons.mic_rounded),
            if (unmatched) ...[
              const SizedBox(width: 8),
              const Expanded(child: Text('Not in the clinic formulary', style: TextStyle(color: EhColors.watch, fontWeight: FontWeight.w600, fontSize: 13)))
            ]
          ]),
          if (unmatched) ...[
            const SizedBox(height: 10),
            FilledButton.tonalIcon(
                style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(46), backgroundColor: EhColors.watchTint, foregroundColor: EhColors.watch),
                onPressed: () => _pick(context, i),
                icon: const Icon(Icons.search_rounded),
                label: const Text('Which medicine did you mean?'))
          ]
        ]));
  }

  Future<void> _pick(BuildContext context, Json i) async {
    final r = await showEhSheet<(String, String)>(context, _FormularySheet(item: i, repo: widget.repo));
    if (r == null || !mounted) return;
    setState(() => r.$1 == 'keep' ? kept.add('${i['id']}') : chosen['${i['id']}'] = r.$2);
    if (r.$1 == 'keep') {
      unawaited(widget.repo.keepAsSpoken('${i['id']}'));
    } else {
      unawaited(widget.repo.chooseMedicine('${i['id']}', r.$1));
    }
  }
}

class _FormularySheet extends StatefulWidget {
  const _FormularySheet({required this.item, required this.repo});
  final Json item;
  final ScribeRepository repo;

  @override
  State<_FormularySheet> createState() => _FormularySheetState();
}

class _FormularySheetState extends State<_FormularySheet> {
  late List<Json> options = (widget.item['suggestions'] as List).cast<Json>();
  int pick = 0;

  @override
  Widget build(BuildContext context) => Padding(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 20),
      child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text('Which medicine did you mean?', style: ehHeading(20)),
        Text('Heard as “${widget.item['spoken']}”. Pick from the clinic formulary.', style: Theme.of(context).textTheme.bodyMedium),
        const SizedBox(height: 10),
        TextField(
            decoration: const InputDecoration(prefixIcon: Icon(Icons.search_rounded), hintText: 'Search the formulary', isDense: true),
            onChanged: (q) async {
              final r = await widget.repo.formulary(q);
              if (r.isNotEmpty && mounted) setState(() => options = r);
            }),
        const SizedBox(height: 10),
        for (final (k, o) in options.indexed)
          Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: ListTile(
                  minTileHeight: 58,
                  shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(14), side: BorderSide(color: pick == k ? _m.color : EhColors.line, width: 1.8)),
                  leading: Icon(pick == k ? Icons.radio_button_checked_rounded : Icons.radio_button_off_rounded, color: _m.color),
                  title: Text('${o['name']}', style: const TextStyle(fontWeight: FontWeight.w700)),
                  subtitle: Text('${o['form']}'),
                  trailing: k == 0 ? const ColorChip('Closest name', color: EhColors.teal) : null,
                  onTap: () => setState(() => pick = k))),
        FilledButton(
            style: FilledButton.styleFrom(backgroundColor: _m.color),
            onPressed: options.isEmpty
                ? null
                : () => Navigator.pop(context, ('${options[pick]['id']}', '${options[pick]['name']} ${'${options[pick]['form']}'.toLowerCase()}')),
            child: Text(options.isEmpty ? 'No match' : 'Use ${options[pick]['name']} ${'${options[pick]['form']}'.toLowerCase()}')),
        TextButton(onPressed: () => Navigator.pop(context, ('keep', '')), child: const Text('Keep as spoken and leave it marked'))
      ]));
}

// ============================================================================ A06 sign and share
class SignScreen extends StatefulWidget {
  const SignScreen({super.key, required this.noteId, ScribeRepository? repo}) : _repo = repo;
  final String noteId;
  final ScribeRepository? _repo;
  ScribeRepository get repo => _repo ?? repos.scribe;

  @override
  State<SignScreen> createState() => _SignScreenState();
}

class _SignScreenState extends State<SignScreen> {
  bool send = true, print = true;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => widget.repo.signPreview(widget.noteId),
      builder: (context, d, live, _) {
        final signer = appState.user?.name ?? '${d['signer']}';
        return ModulePage(
            module: _m,
            live: live,
            title: 'Sign and share',
            subtitle: '${d['patient']}, visit at ${d['time']}',
            heroBottom: const Row(children: [_Steps(step: 3), Spacer(), StatusChip('Ready to sign', tone: Tone.good, big: true)]),
            bottom: ApprovalBar(
                who: 'You are approving as $signer, Physician',
                label: 'Sign as $signer',
                icon: Icons.draw_rounded,
                color: _m.color,
                onPressed: () async {
                  final ok = await widget.repo.sign(widget.noteId, send: send, print: print);
                  if (!context.mounted) return;
                  actionResult(context, ok, 'Signed. The recording is deleted from this phone.');
                  context.go('/scribe/today');
                }),
            children: [
              const SectionTitle('You are about to sign', icon: Icons.fact_check_rounded),
              GridView.count(
                  crossAxisCount: 2,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  mainAxisSpacing: 10,
                  crossAxisSpacing: 10,
                  childAspectRatio: 1.45,
                  children: [
                    _stat(Icons.notes_rounded, '${d['lines']}', 'note lines checked', EhColors.teal),
                    _stat(Icons.medication_rounded, '${d['medicines']}', 'medicines, on formulary', EhColors.violet),
                    _stat(Icons.bloodtype_rounded, '${d['tests']}', 'blood tests today', EhColors.rose),
                    _stat(Icons.event_rounded, '${d['follow_up']}'.split(' ').take(2).join(' '), 'come back', EhColors.amber)
                  ]),
              OutlinedButton.icon(
                  onPressed: () => showEhSheet(
                      context,
                      Padding(
                          padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
                          child: Text('${d['summary_bn']}', style: const TextStyle(fontSize: 17, height: 1.5)))),
                  icon: const Icon(Icons.receipt_long_rounded),
                  label: const Text('Read the full prescription')),
              EhCard(
                  padding: const EdgeInsets.symmetric(vertical: 4),
                  child: Column(children: [
                    SwitchListTile.adaptive(
                        secondary: const IconTile(Icons.send_to_mobile_rounded, color: EhColors.green, size: 40),
                        title: const Text('Send to the patient', style: TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: const Text('Bengali summary to her phone'),
                        value: send,
                        onChanged: (v) => setState(() => send = v)),
                    SwitchListTile.adaptive(
                        secondary: const IconTile(Icons.print_rounded, color: EhColors.sky, size: 40),
                        title: const Text('Print at the clinic', style: TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: const Text('Room 4 printer'),
                        value: print,
                        onChanged: (v) => setState(() => print = v))
                  ])),
              Row(children: [
                const Icon(Icons.delete_sweep_rounded, color: EhColors.text3),
                const SizedBox(width: 8),
                Expanded(
                    child: Text('The recording is deleted from this phone when you sign. The signed note goes to the clinic software.',
                        style: Theme.of(context).textTheme.bodySmall))
              ])
            ]);
      });

  Widget _stat(IconData icon, String value, String label, Color color) => Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.1), borderRadius: BorderRadius.circular(18)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icon, color: color, size: 26),
        const Spacer(),
        Text(value, style: ehHeading(22, color: Color.lerp(color, Colors.black, 0.35)!, weight: FontWeight.w700)),
        Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13, color: EhColors.text2))
      ]));
}
