import 'dart:async';

import 'package:fl_chart/fl_chart.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/infection_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

const _m = EhModule.infection;

// ============================================================================ A01 alerts / A06 none today
class InfectionAlertsScreen extends StatefulWidget {
  const InfectionAlertsScreen({super.key, this.forceEmpty = false, InfectionRepository? repo}) : _repo = repo;
  final bool forceEmpty;
  final InfectionRepository? _repo;
  InfectionRepository get repo => _repo ?? repos.infection;

  @override
  State<InfectionAlertsScreen> createState() => _InfectionAlertsScreenState();
}

class _InfectionAlertsScreenState extends State<InfectionAlertsScreen> {
  int tab = 0;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      key: ValueKey(tab),
      load: () => widget.repo.alerts(tab == 0 ? 'to_review' : 'decided'),
      builder: (context, d, live, reload) {
        final items = widget.forceEmpty && tab == 0 ? <Json>[] : (d['items'] as List).cast<Json>();
        final li = d['last_import'] as Json;
        final empty = items.isEmpty;
        return ModulePage(
            module: _m,
            live: live,
            icon: Icons.coronavirus_rounded,
            title: tab == 1 ? 'Decided' : (empty ? 'No alerts today' : '${items.length} alerts for you'),
            subtitle: 'Infection Watch, Meghna Hospital',
            onRefresh: () async => reload(),
            heroBottom: SegmentTabs(
                labels: [tab == 0 ? 'To review ${items.length}' : 'To review', 'Decided'],
                selected: tab,
                color: _m.color,
                onChanged: (i) => setState(() => tab = i)),
            children: [
              if (empty && tab == 0) ...[
                const EmptyState(
                    icon: Icons.verified_user_rounded,
                    color: EhColors.green,
                    title: 'Nothing needs you right now',
                    body: "Last night's import found nothing above any ward's baseline. New alerts appear here after tonight's import."),
                EhCard(
                    child: Row(children: [
                  const IconTile(Icons.cloud_done_rounded, color: EhColors.green, size: 44),
                  const SizedBox(width: 12),
                  Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('Last import, today at ${li['time']}', style: ehHeading(15)),
                    const Text('All three systems were read.', style: TextStyle(color: EhColors.text3))
                  ])),
                  const StatusChip('Complete', tone: Tone.good)
                ])),
                OutlinedButton.icon(
                    onPressed: () => toast(context, 'The ward map opens in the web portal', icon: Icons.map_rounded),
                    icon: const Icon(Icons.map_rounded),
                    label: const Text('See the ward map'))
              ] else
                for (final i in items) _card(context, i),
              if (!empty)
                Row(children: [
                  const Icon(Icons.rule_rounded, color: EhColors.text3, size: 18),
                  const SizedBox(width: 6),
                  Expanded(
                      child: Text("Flags come from fixed rules on last night's import. You decide what each one means.",
                          style: Theme.of(context).textTheme.bodySmall))
                ])
            ]);
      });

  Widget _card(BuildContext context, Json i) {
    final kind = '${i['kind']}';
    final state = '${i['state']}';
    final (icon, color) = switch (kind) {
      'cluster' => (Icons.bubble_chart_rounded, EhColors.rose),
      'device' => (Icons.medical_services_rounded, EhColors.violet),
      _ => (Icons.cloud_off_rounded, EhColors.amber)
    };
    final (tone, word) = switch (state) {
      'review_required' => (Tone.critical, 'Review'),
      'watch' => (Tone.watch, 'Watch'),
      'confirmed' => (Tone.critical, 'Confirmed'),
      'dismissed' => (Tone.neutral, 'Dismissed'),
      _ => (Tone.info, state)
    };
    final id = '${i['id']}';
    final organism = '${i['organism'] ?? ''}';
    return TaskCard(
        color: color,
        icon: icon,
        overline: '${i['ward']}',
        chip: StatusChip(word, tone: tone),
        time: '${i['waiting'] ?? ''}'.isEmpty ? null : '${i['waiting']}',
        title: organism.isNotEmpty ? organism : '${i['title']}',
        subtitle: switch (kind) {
          'cluster' when organism.isNotEmpty => state == 'review_required' ? '${i['count']} patients, the same pattern.' : 'Decided by ${i['by']}',
          'device' => 'Check each one against the record.',
          _ => 'Antibiotic use is one day behind. Run it again from the portal.'
        },
        actionLabel: kind == 'cluster' && id.isNotEmpty ? 'See the facts' : null,
        actionIcon: Icons.arrow_forward_rounded,
        onTap: kind == 'cluster' && id.isNotEmpty ? () => context.push('/infection/cluster/$id') : null);
  }
}

// ============================================================================ A02 cluster summary (+ A04 sheet)
class ClusterScreen extends StatefulWidget {
  const ClusterScreen({super.key, required this.id, this.openDecide = false, InfectionRepository? repo}) : _repo = repo;
  final String id;
  final bool openDecide;
  final InfectionRepository? _repo;
  InfectionRepository get repo => _repo ?? repos.infection;

  @override
  State<ClusterScreen> createState() => _ClusterScreenState();
}

class _ClusterScreenState extends State<ClusterScreen> {
  bool opened = false;

  Future<void> _decide(BuildContext context, Json c) async {
    final done = await showEhSheet<String>(context, DecideSheet(id: widget.id, cluster: c, repo: widget.repo));
    if (!context.mounted || done == null) return;
    if (done == 'confirm') {
      unawaited(context.push('/infection/cluster/${widget.id}/notify'));
    } else {
      toast(context, 'Dismissed. The reason is saved.', icon: Icons.done_all_rounded);
      context.go('/infection/alerts');
    }
  }

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => widget.repo.cluster(widget.id),
      builder: (context, c, live, _) {
        if (widget.openDecide && !opened) {
          opened = true;
          WidgetsBinding.instance.addPostFrameCallback((_) {
            if (context.mounted) _decide(context, c);
          });
        }
        final pts = (c['patients'] as List).cast<Json>();
        final weekly = (c['weekly'] as List).cast<int>();
        final possible = c['status'] == 'possible';
        return ModulePage(
            module: _m,
            live: live,
            icon: Icons.bubble_chart_rounded,
            title: 'Possible cluster',
            subtitle: '${c['ward']}, floor 4, medicine for men',
            heroBottom: Wrap(spacing: 8, runSpacing: 6, children: [
              StatusChip(possible ? 'Review required' : 'Decided', tone: possible ? Tone.critical : Tone.neutral, big: true),
              if ('${c['waiting']}'.isNotEmpty) StatusChip('Waiting ${c['waiting']}', tone: Tone.watch, icon: Icons.schedule_rounded, big: true)
            ]),
            bottom: possible
                ? Row(children: [
                    Expanded(
                        child: OutlinedButton.icon(
                            onPressed: () => context.push('/infection/cluster/${widget.id}/round'),
                            icon: const Icon(Icons.checklist_rounded),
                            label: const Text('Ward round'))),
                    const SizedBox(width: 10),
                    Expanded(
                        child: FilledButton.icon(
                            style: FilledButton.styleFrom(backgroundColor: _m.color),
                            onPressed: () => _decide(context, c),
                            icon: const Icon(Icons.gavel_rounded),
                            label: const Text('Decide')))
                  ])
                : null,
            children: [
              Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                      gradient: LinearGradient(colors: [EhColors.rose.withValues(alpha: 0.14), EhColors.violet.withValues(alpha: 0.10)]),
                      borderRadius: BorderRadius.circular(20)),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      const IconTile(Icons.biotech_rounded, color: EhColors.rose, size: 44),
                      const SizedBox(width: 10),
                      Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        const Text('Organism in all three samples', style: TextStyle(color: EhColors.text3, fontWeight: FontWeight.w600, fontSize: 13)),
                        Text('${c['organism']}', style: ehHeading(19).copyWith(fontStyle: FontStyle.italic))
                      ]))
                    ]),
                    const SizedBox(height: 12),
                    Wrap(spacing: 6, runSpacing: 6, children: [
                      for (final a in '${c['resistant']}'.split(', ').where((s) => s.isNotEmpty)) ColorChip('R  $a', color: EhColors.critical),
                      for (final a in '${c['susceptible']}'.split(', ').where((s) => s.isNotEmpty)) ColorChip('S  $a', color: EhColors.good)
                    ])
                  ])),
              SectionTitle('${pts.length} patients, all still in the ward', icon: Icons.bed_rounded, color: _m.color),
              Row(children: [
                for (final (k, p) in pts.indexed) ...[if (k > 0) const SizedBox(width: 8), Expanded(child: _BedTile(p: p))]
              ]),
              EhCard(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('Same pattern in ${c['ward']}, by week', style: ehHeading(16)),
                const Text('Last 12 weeks', style: TextStyle(color: EhColors.text3, fontSize: 13)),
                const SizedBox(height: 12),
                SizedBox(
                    height: 120,
                    child: BarChart(BarChartData(
                        borderData: FlBorderData(show: false),
                        gridData: const FlGridData(show: false),
                        titlesData: const FlTitlesData(show: false),
                        barTouchData: const BarTouchData(enabled: false),
                        barGroups: [
                          for (final (k, n) in weekly.indexed)
                            BarChartGroupData(x: k, barRods: [
                              BarChartRodData(
                                  toY: n.toDouble() + 0.15,
                                  width: 16,
                                  borderRadius: BorderRadius.circular(6),
                                  color: k == weekly.length - 1 ? EhColors.rose : EhColors.lineStrong)
                            ])
                        ])))
              ])),
              for (final ch in (c['checks'] as List).cast<Json>())
                Row(children: [
                  Icon(ch['ok'] == true ? Icons.check_circle_rounded : Icons.help_rounded, color: ch['ok'] == true ? EhColors.good : EhColors.amber),
                  const SizedBox(width: 10),
                  Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('${ch['label']}', style: const TextStyle(fontWeight: FontWeight.w700)),
                    Text('${ch['detail']}', style: const TextStyle(color: EhColors.text3, fontSize: 13))
                  ])),
                  SourceChip('${ch['source']}')
                ]),
              Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(color: EhColors.watchTint, borderRadius: BorderRadius.circular(14)),
                  child: Row(children: [
                    const Icon(Icons.info_rounded, color: EhColors.watch),
                    const SizedBox(width: 8),
                    Expanded(
                        child: Text(
                            "Flagged because ${pts.length} matching isolates came in ${c['window_days']} days. The committee's rule is [LIMIT] or more in [LIMIT] days. This is not a diagnosis.",
                            style: const TextStyle(color: EhColors.watch, fontWeight: FontWeight.w600, fontSize: 13.5)))
                  ]))
            ]);
      });
}

class _BedTile extends StatelessWidget {
  const _BedTile({required this.p});
  final Json p;

  @override
  Widget build(BuildContext context) => Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
          color: Colors.white, borderRadius: BorderRadius.circular(18), border: Border.all(color: EhColors.rose.withValues(alpha: 0.4), width: 1.5)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const Icon(Icons.bed_rounded, color: EhColors.rose, size: 20),
          const SizedBox(width: 4),
          Text('${p['bed']}', style: ehHeading(24, color: EhColors.rose, weight: FontWeight.w700))
        ]),
        const SizedBox(height: 4),
        Text('${p['name']}', maxLines: 2, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5, height: 1.2)),
        const SizedBox(height: 2),
        Text('${p['sample']}', style: const TextStyle(color: EhColors.text3, fontSize: 12))
      ]));
}

// ---------------------------------------------------------------------------- A04 confirm or dismiss
class DecideSheet extends StatefulWidget {
  const DecideSheet({super.key, required this.id, required this.cluster, required this.repo});
  final String id;
  final Json cluster;
  final InfectionRepository repo;

  @override
  State<DecideSheet> createState() => _DecideSheetState();
}

class _DecideSheetState extends State<DecideSheet> {
  String decision = 'confirm';
  final picked = <String>{'shared_bay', 'shared_equipment'};
  final note = TextEditingController(text: 'Beds 9, 12 and 14 are all in bay 2. One suction machine is shared.');
  Json? reasons;
  bool busy = false;

  @override
  void initState() {
    super.initState();
    widget.repo.reasons().then((r) {
      if (mounted) setState(() => reasons = r.data);
    });
  }

  @override
  Widget build(BuildContext context) {
    final list = ((reasons ?? InfectionRepository.demoReasons)[decision] as List).cast<Json>();
    final who = appState.user?.name ?? 'Sr. Rupa Saha';
    final confirm = decision == 'confirm';
    final color = confirm ? EhColors.rose : EhColors.text2;
    return Padding(
        padding: EdgeInsets.fromLTRB(16, 0, 16, 16 + MediaQuery.viewInsetsOf(context).bottom),
        child: SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text('What did you find in ${widget.cluster['ward']}?', style: ehHeading(21)),
          const SizedBox(height: 4),
          Text('You are deciding as $who, Infection control nurse. Give at least one reason.', style: const TextStyle(color: EhColors.text3)),
          const SizedBox(height: 12),
          SegmentTabs(
              labels: const ['Confirm cluster', 'Dismiss'],
              selected: confirm ? 0 : 1,
              color: confirm ? _m.color : EhColors.text2,
              onLight: true,
              onChanged: (i) => setState(() {
                    decision = i == 0 ? 'confirm' : 'dismiss';
                    picked.clear();
                  })),
          const SizedBox(height: 12),
          const Text('Your reasons, choose all that apply', style: TextStyle(fontWeight: FontWeight.w700, color: EhColors.text2)),
          const SizedBox(height: 6),
          for (final r in list)
            Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: CheckboxListTile(
                    value: picked.contains(r['key']),
                    onChanged: (v) => setState(() => v == true ? picked.add('${r['key']}') : picked.remove(r['key'])),
                    title: Text('${r['label']}', style: const TextStyle(fontWeight: FontWeight.w600)),
                    controlAffinity: ListTileControlAffinity.leading,
                    activeColor: color,
                    shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(14), side: BorderSide(color: picked.contains(r['key']) ? color : EhColors.line, width: 1.5)))),
          const SizedBox(height: 6),
          TextField(controller: note, maxLines: 2, decoration: const InputDecoration(labelText: 'Note for the microbiologist')),
          const SizedBox(height: 14),
          FilledButton.icon(
              style: FilledButton.styleFrom(backgroundColor: color),
              onPressed: picked.isEmpty || busy
                  ? null
                  : () async {
                      setState(() => busy = true);
                      final ok = await widget.repo.decide(widget.id, decision, picked.toList(), note.text);
                      if (!context.mounted) return;
                      if (!ok) {
                        toast(context, 'Saved on this phone. It is sent when you are on the hospital network.', icon: Icons.cloud_upload_rounded, color: EhColors.amber);
                      }
                      Navigator.pop(context, decision);
                    },
              icon: Icon(confirm ? Icons.campaign_rounded : Icons.do_not_disturb_on_rounded),
              label: Text(picked.isEmpty ? 'Choose a reason first' : (confirm ? 'Confirm and tell the team' : 'Dismiss with this reason'))),
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel'))
        ])));
  }
}

// ============================================================================ A03 ward round checklist
class RoundChecklistScreen extends StatefulWidget {
  const RoundChecklistScreen({super.key, required this.id, InfectionRepository? repo}) : _repo = repo;
  final String id;
  final InfectionRepository? _repo;
  InfectionRepository get repo => _repo ?? repos.infection;

  @override
  State<RoundChecklistScreen> createState() => _RoundChecklistScreenState();
}

class _RoundChecklistScreenState extends State<RoundChecklistScreen> {
  List<Json>? items;
  final note = TextEditingController();
  bool? live;

  @override
  void initState() {
    super.initState();
    widget.repo.checklist(widget.id).then((r) {
      if (!mounted) return;
      setState(() {
        items = [for (final i in (r.data['items'] as List).cast<Json>()) Map<String, dynamic>.from(i)];
        note.text = '${r.data['note'] ?? ''}';
        live = r.live;
      });
    });
  }

  @override
  Widget build(BuildContext context) {
    final list = items;
    final done = list?.where((i) => i['done'] == true).length ?? 0;
    final total = list?.length ?? 7;
    return ModulePage(
        module: _m,
        live: live,
        icon: Icons.checklist_rounded,
        title: 'Ward 4B round',
        subtitle: 'Checklist set by the infection control committee',
        heroBottom: Row(children: [
          ProgressRing(
              value: total == 0 ? 0 : done / total,
              color: Colors.white,
              track: Colors.white24,
              size: 64,
              center: Text('$done/$total', style: ehHeading(16, color: Colors.white))),
          const SizedBox(width: 12),
          const Expanded(child: Text('Beds 9, 12 and 14', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 16)))
        ]),
        bottom: FilledButton.icon(
            style: FilledButton.styleFrom(backgroundColor: _m.color),
            onPressed: list == null
                ? null
                : () async {
                    await widget.repo.saveChecklist(widget.id, list, note.text, finished: done == total);
                    if (!context.mounted) return;
                    context.pushReplacement('/infection/cluster/${widget.id}/decide');
                  },
            icon: const Icon(Icons.save_rounded),
            label: const Text('Save and decide')),
        children: [
          if (list == null)
            const Center(child: Padding(padding: EdgeInsets.all(32), child: CircularProgressIndicator()))
          else
            EhCard(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: Column(children: [
                  for (final i in list)
                    CheckboxListTile(
                        value: i['done'] == true,
                        activeColor: EhColors.green,
                        controlAffinity: ListTileControlAffinity.leading,
                        title: Text('${i['label']}',
                            style: TextStyle(
                                fontWeight: FontWeight.w600,
                                color: i['done'] == true ? EhColors.text3 : EhColors.midnight,
                                decoration: i['done'] == true ? TextDecoration.lineThrough : null)),
                        onChanged: (v) {
                          setState(() => i['done'] = v == true);
                          widget.repo.saveChecklist(widget.id, list, note.text);
                        })
                ])),
          TextField(
              controller: note,
              maxLines: 2,
              decoration: const InputDecoration(labelText: 'Add a note for this round', prefixIcon: Icon(Icons.edit_note_rounded))),
          const Row(children: [
            Icon(Icons.offline_pin_rounded, color: EhColors.good),
            SizedBox(width: 8),
            Expanded(
                child: Text('Ticks are saved on this phone and sent when you are on the hospital network.',
                    style: TextStyle(color: EhColors.text2, fontSize: 13.5)))
          ])
        ]);
  }
}

// ============================================================================ A05 tell the team
class NotifyTeamScreen extends StatefulWidget {
  const NotifyTeamScreen({super.key, required this.id, InfectionRepository? repo}) : _repo = repo;
  final String id;
  final InfectionRepository? _repo;
  InfectionRepository get repo => _repo ?? repos.infection;

  @override
  State<NotifyTeamScreen> createState() => _NotifyTeamScreenState();
}

class _NotifyTeamScreenState extends State<NotifyTeamScreen> {
  TextEditingController? body;
  bool editing = false;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => widget.repo.message(widget.id),
      builder: (context, d, live, _) {
        body ??= TextEditingController(text: '${d['body']}');
        final people = (d['recipients'] as List).cast<Json>();
        return ModulePage(
            module: _m,
            live: live,
            icon: Icons.campaign_rounded,
            title: 'Tell the team',
            subtitle: 'Read the message, change it if you need to, then send.',
            heroBottom: StatusChip('Cluster confirmed by you at ${d['time']}', tone: Tone.critical, icon: Icons.verified_rounded, big: true),
            bottom: Row(children: [
              Expanded(
                  child: OutlinedButton.icon(
                      onPressed: () => setState(() => editing = !editing),
                      icon: Icon(editing ? Icons.done_rounded : Icons.edit_rounded),
                      label: Text(editing ? 'Done' : 'Edit'))),
              const SizedBox(width: 10),
              Expanded(
                  flex: 2,
                  child: FilledButton.icon(
                      style: FilledButton.styleFrom(backgroundColor: _m.color),
                      onPressed: () async {
                        final ok = await widget.repo.notify(widget.id, body!.text);
                        if (!context.mounted) return;
                        actionResult(context, ok, 'Sent to ${people.map((p) => p['name']).join(' and ')}');
                        context.go('/infection/alerts');
                      },
                      icon: const Icon(Icons.send_rounded),
                      label: Text(people.length == 2 ? 'Send to both' : 'Send')))
            ]),
            children: [
              const SectionTitle('To', icon: Icons.group_rounded),
              for (final (k, p) in people.indexed)
                EhCard(
                    padding: const EdgeInsets.all(12),
                    child: Row(children: [
                      InitialsAvatar(
                          '${p['name']}'.replaceAll(RegExp(r'^(Dr|Sr)\.\s*'), '').split(' ').where((s) => s.isNotEmpty).map((s) => s[0]).take(2).join(),
                          color: k == 0 ? EhColors.violet : EhColors.pink),
                      const SizedBox(width: 12),
                      Expanded(
                          child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [Text('${p['name']}', style: ehHeading(16)), Text('${p['role']}', style: const TextStyle(color: EhColors.text3))])),
                      const Icon(Icons.notifications_active_rounded, color: EhColors.good)
                    ])),
              const SectionTitle('Message', icon: Icons.chat_rounded, trailing: ColorChip('Fixed template', color: EhColors.sky)),
              EhCard(
                  strip: _m.color,
                  child: editing
                      ? TextField(controller: body, maxLines: 8, autofocus: true, decoration: const InputDecoration(border: InputBorder.none))
                      : Text(body!.text, style: const TextStyle(fontSize: 16, height: 1.5))),
              const Row(children: [
                Icon(Icons.privacy_tip_rounded, color: EhColors.good, size: 18),
                SizedBox(width: 6),
                Expanded(
                    child:
                        Text('Patient names are left out. The full record opens in Infection Watch.', style: TextStyle(color: EhColors.text2, fontSize: 13.5)))
              ])
            ]);
      });
}
