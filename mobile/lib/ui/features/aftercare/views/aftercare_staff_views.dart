import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/aftercare_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

const _m = EhModule.aftercare;

(Tone, String, IconData) kindStyle(String kind) => switch (kind) {
      'red_flag' => (Tone.critical, 'Red flag', Icons.flag_rounded),
      'unclear_reply' => (Tone.watch, 'Unclear reply', Icons.help_rounded),
      'done' => (Tone.good, 'Done', Icons.check_circle_rounded),
      _ => (Tone.info, 'Routine', Icons.event_note_rounded),
    };

// ============================================================================ A01 callbacks
class CallbacksScreen extends StatefulWidget {
  const CallbacksScreen({super.key, AftercareRepository? repo}) : _repo = repo;
  final AftercareRepository? _repo;
  AftercareRepository get repo => _repo ?? repos.aftercare;

  @override
  State<CallbacksScreen> createState() => _CallbacksScreenState();
}

class _CallbacksScreenState extends State<CallbacksScreen> {
  int tab = 0;

  @override
  Widget build(BuildContext context) => Loader<Json>(
        key: ValueKey(tab),
        load: () => widget.repo.callbacks(tab == 0 ? 'to_call' : 'done'),
        builder: (context, d, live, reload) {
          final items = (d['items'] as List).cast<Json>();
          final counts = d['counts'] as Json;
          final red = items.where((i) => i['kind'] == 'red_flag').length;
          return ModulePage(
            module: _m,
            live: live,
            icon: Icons.phone_in_talk_rounded,
            title: tab == 0 ? (red > 0 ? '$red red flags first' : 'Callbacks') : 'Done today',
            subtitle: 'Aftercare, Meghna Hospital',
            onRefresh: () async => reload(),
            actions: [HeroAction(Icons.notifications_rounded, badge: (d['unread'] ?? 0) as int > 0, tooltip: 'Notifications', onTap: () => context.push('/staff/alerts'))],
            heroBottom: SegmentTabs(color: _m.color, selected: tab, onChanged: (i) => setState(() => tab = i), labels: ['To call ${counts['to_call']}', 'Done today ${counts['done']}']),
            children: [
              if (items.isEmpty) const EmptyState(icon: Icons.celebration_rounded, color: EhColors.green, title: 'No callbacks waiting'),
              for (final t in items) _card(context, t),
            ],
          );
        },
      );

  Widget _card(BuildContext context, Json t) {
    final (tone, word, icon) = kindStyle('${t['kind']}');
    final done = t['kind'] == 'done';
    final name = '${t['name']}';
    return TaskCard(
      color: tone == Tone.critical ? EhColors.rose : (tone == Tone.watch ? EhColors.amber : (done ? EhColors.green : EhColors.sky)),
      icon: icon,
      leading: InitialsAvatar(name.split(' ').take(2).map((p) => p.isEmpty ? '' : p[0]).join(), color: tone == Tone.critical ? EhColors.rose : _m.color, size: 48),
      chip: StatusChip(word, tone: tone, icon: icon),
      time: '${t['waiting']}',
      overline: '${t['condition']}',
      title: name,
      subtitle: '${t['detail']}',
      actionLabel: done ? null : (t['kind'] == 'routine' ? 'Open' : 'Listen and call'),
      actionIcon: Icons.headphones_rounded,
      onTap: done ? null : () => context.push('/aftercare/callbacks/${t['id']}'),
    );
  }
}

IconData _factIcon(String k) => switch (k) {
      'surgery' => Icons.healing_rounded,
      'doctor' => Icons.medical_services_rounded,
      'visit' => Icons.event_available_rounded,
      'call' => Icons.call_received_rounded,
      'meds' => Icons.medication_rounded,
      _ => Icons.info_rounded,
    };

// ============================================================================ A02 listen and call back (+ A03 sheet)
class CallbackTaskScreen extends StatefulWidget {
  const CallbackTaskScreen({super.key, required this.taskId, this.openOutcome = false, AftercareRepository? repo}) : _repo = repo;
  final String taskId;
  final bool openOutcome;
  final AftercareRepository? _repo;
  AftercareRepository get repo => _repo ?? repos.aftercare;

  @override
  State<CallbackTaskScreen> createState() => _CallbackTaskScreenState();
}

class _CallbackTaskScreenState extends State<CallbackTaskScreen> {
  bool playing = false, shownSheet = false, closed = false;

  @override
  Widget build(BuildContext context) => Loader<Json>(
        load: () => widget.repo.task(widget.taskId),
        builder: (context, d, live, _) {
          if (widget.openOutcome && !shownSheet) {
            shownSheet = true;
            WidgetsBinding.instance.addPostFrameCallback((_) => _outcome(context, d));
          }
          final (tone, word, icon) = kindStyle('${d['kind']}');
          final dur = (d['duration'] as num).toInt(), at = (d['at_s'] as num).toInt();
          String mmss(int s) => '${s ~/ 60}:${(s % 60).toString().padLeft(2, '0')}';
          final contact = d['contact'] as Json?;
          return ModulePage(
            module: _m,
            live: live,
            title: '${d['name']}',
            subtitle: '${d['condition']}',
            heroBottom: StatusChip(closed ? 'Closed' : '$word, waiting ${d['waiting']}', tone: closed ? Tone.good : tone, icon: closed ? Icons.check_circle_rounded : icon, big: true),
            bottom: closed
                ? FilledButton.icon(onPressed: () => context.go('/aftercare/callbacks'), icon: const Icon(Icons.list_rounded), label: const Text('Back to callbacks'))
                : Column(mainAxisSize: MainAxisSize.min, children: [
                    FilledButton.icon(
                      style: FilledButton.styleFrom(backgroundColor: EhColors.green, minimumSize: const Size.fromHeight(54)),
                      onPressed: () => _call(context, d, '${d['phone']}'),
                      icon: const Icon(Icons.call_rounded),
                      label: Text('Call ${'${d['name']}'.split(',').first}'),
                    ),
                    if (contact != null) ...[
                      const SizedBox(height: 8),
                      OutlinedButton.icon(
                        style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(52)),
                        onPressed: () => _call(context, d, '${contact['phone']}'),
                        icon: const Icon(Icons.family_restroom_rounded),
                        label: Text('Call ${contact['relation'] == '' ? '' : 'their ${contact['relation']} '}${contact['name']}'),
                      ),
                    ],
                  ]),
            children: [
              EhCard(
                strip: tone.fg,
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  ColorChip('Question ${d['position']} of ${d['total']}', color: _m.color, icon: Icons.quiz_rounded),
                  const SizedBox(height: 8),
                  Text(context.txt(d['question']), style: ehHeading(18)),
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(color: tone.bg, borderRadius: BorderRadius.circular(16)),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Row(children: [
                        Icon(Icons.record_voice_over_rounded, color: tone.fg),
                        const SizedBox(width: 6),
                        Text('Heard', style: TextStyle(color: tone.fg, fontWeight: FontWeight.w700)),
                      ]),
                      const SizedBox(height: 4),
                      if ('${d['heard']}'.isNotEmpty) Text('${d['heard']}', style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600, color: EhColors.midnight)),
                      Text('${d['heard_en']}', style: const TextStyle(fontSize: 15, color: EhColors.text2, fontStyle: FontStyle.italic)),
                    ]),
                  ),
                  const SizedBox(height: 12),
                  Row(children: [
                    IconButton.filled(
                      iconSize: 30,
                      style: IconButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size(56, 56)),
                      tooltip: 'Play the answer',
                      onPressed: () => setState(() => playing = !playing),
                      icon: Icon(playing ? Icons.pause_rounded : Icons.play_arrow_rounded),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Waveform(color: _m.color, active: playing, height: 30, bars: 34),
                        const SizedBox(height: 4),
                        Text('${mmss(at)} of ${mmss(dur)}', style: const TextStyle(color: EhColors.text3, fontWeight: FontWeight.w600)),
                      ]),
                    ),
                  ]),
                  const SizedBox(height: 10),
                  Wrap(spacing: 8, runSpacing: 6, children: [
                    StatusChip('Matched answer "${d['matched']}"', tone: tone, icon: Icons.link_rounded),
                    const SourceChip('Transcribed on the hospital server', icon: Icons.dns_rounded),
                  ]),
                ]),
              ),
              const SectionTitle('Key facts', icon: Icons.fact_check_rounded),
              EhCard(
                child: Column(children: [
                  for (final (i, f) in (d['facts'] as List).cast<Json>().indexed)
                    FactRow(
                      icon: _factIcon('${f['icon']}'),
                      label: '${f['label']}',
                      value: '${f['value']}',
                      color: [EhColors.pink, EhColors.violet, EhColors.teal, EhColors.green, EhColors.amber][i % 5],
                      source: f['source'] as String?,
                    ),
                ]),
              ),
              if (!closed)
                OutlinedButton.icon(onPressed: () => _outcome(context, d), icon: const Icon(Icons.edit_note_rounded), label: const Text('Record the outcome')),
            ],
          );
        },
      );

  Future<void> _call(BuildContext context, Json d, String phone) async {
    widget.repo.startCallBack(widget.taskId);
    await callNumber(context, phone);
    if (context.mounted) _outcome(context, d);
  }

  Future<void> _outcome(BuildContext context, Json d) async {
    final ok = await showEhSheet<bool>(context, _OutcomeSheet(taskId: widget.taskId, name: '${d['name']}'.split(',').first, repo: widget.repo));
    if (ok == true && mounted) setState(() => closed = true);
  }
}

// ============================================================================ A03 record the outcome
class _OutcomeSheet extends StatefulWidget {
  const _OutcomeSheet({required this.taskId, required this.name, required this.repo});
  final String taskId, name;
  final AftercareRepository repo;

  @override
  State<_OutcomeSheet> createState() => _OutcomeSheetState();
}

class _OutcomeSheetState extends State<_OutcomeSheet> {
  String? who = 'patient';
  String? next = 'see_consultant_today';
  final note = TextEditingController();
  bool listening = false;

  static const whoOpts = [('patient', 'Patient', Icons.person_rounded), ('family', 'Family', Icons.family_restroom_rounded), ('no_answer', 'No answer', Icons.phone_missed_rounded)];
  static const nextOpts = [
    ('emergency_now', 'Coming to emergency', Icons.emergency_rounded, EhColors.rose),
    ('see_consultant_today', 'Consultant today', Icons.medical_services_rounded, EhColors.violet),
    ('visit_earlier', 'Earlier visit', Icons.event_repeat_rounded, EhColors.sky),
    ('keep_plan', 'Nothing more needed', Icons.check_circle_rounded, EhColors.green),
  ];

  @override
  Widget build(BuildContext context) => SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(16, 0, 16, 20),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(child: Text('What happened on the call?', style: ehHeading(21))),
            IconButton(tooltip: 'Close without saving', onPressed: () => Navigator.pop(context, false), icon: const Icon(Icons.close_rounded)),
          ]),
          Text('Your call to ${widget.name} lasted 4 min 12 s.', style: Theme.of(context).textTheme.bodyMedium),
          const SizedBox(height: 14),
          const Text('Who did you speak to?', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15.5)),
          const SizedBox(height: 8),
          Row(children: [
            for (final o in whoOpts)
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.only(right: 6),
                  child: _choice(o.$2, o.$3, _m.color, who == o.$1, () => setState(() => who = o.$1)),
                ),
              ),
          ]),
          if (who != 'no_answer') ...[
            const SizedBox(height: 14),
            const Text('Next step', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15.5)),
            const SizedBox(height: 8),
            GridView.count(
              crossAxisCount: 2,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              mainAxisSpacing: 8,
              crossAxisSpacing: 8,
              childAspectRatio: 2.3,
              children: [for (final o in nextOpts) _choice(o.$2, o.$3, o.$4, next == o.$1, () => setState(() => next = o.$1))],
            ),
          ],
          const SizedBox(height: 14),
          const Text('Note for the record', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15.5)),
          const SizedBox(height: 8),
          TextField(
            controller: note,
            minLines: 2,
            maxLines: 4,
            decoration: InputDecoration(
              hintText: 'Type or speak a note',
              suffixIcon: IconButton(
                tooltip: 'Speak the note',
                onPressed: () => setState(() {
                  listening = !listening;
                  if (!listening && note.text.isEmpty) note.text = 'Breathless lying flat since last night. Asked to come to the consultant today.';
                }),
                icon: Icon(listening ? Icons.stop_circle_rounded : Icons.mic_rounded, color: listening ? EhColors.rose : _m.color),
              ),
            ),
          ),
          const SizedBox(height: 6),
          if (listening) Waveform(color: EhColors.aqua, height: 26),
          const LocalAIBadge(text: 'Speech to text runs on this phone'),
          const SizedBox(height: 14),
          FilledButton.icon(
            style: FilledButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size.fromHeight(54)),
            onPressed: () async {
              final ok = await widget.repo.outcome(widget.taskId, spokeTo: who!, advice: who == 'no_answer' ? null : next, note: note.text);
              if (!context.mounted) return;
              Navigator.pop(context, true);
              actionResult(context, ok, 'Task closed by ${appState.user?.name ?? 'you'}');
            },
            icon: const Icon(Icons.task_alt_rounded),
            label: const Text('Save and close task'),
          ),
        ]),
      );

  Widget _choice(String label, IconData icon, Color color, bool on, VoidCallback onTap) => InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 160),
          constraints: const BoxConstraints(minHeight: 56),
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
          decoration: BoxDecoration(
            color: on ? color : Colors.white,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: on ? color : EhColors.line, width: 1.5),
          ),
          child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            Icon(icon, color: on ? Colors.white : color, size: 22),
            const SizedBox(width: 6),
            Flexible(child: Text(label, style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14, color: on ? Colors.white : EhColors.midnight))),
          ]),
        ),
      );
}
