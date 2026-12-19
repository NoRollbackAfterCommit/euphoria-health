import 'dart:typed_data';

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/claims_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/camera_stage.dart';
import '../../../core/widgets/eh_widgets.dart';

const _m = EhModule.claims;

IconData docIcon(String? type) => switch (type ?? '') {
      'implant_invoice' || 'lens_sticker' => Icons.qr_code_2_rounded,
      'consent' => Icons.draw_rounded,
      'transfusion_note' => Icons.bloodtype_rounded,
      'referral' => Icons.forward_to_inbox_rounded,
      'nursing_chart' => Icons.monitor_heart_rounded,
      'xray_post' => Icons.medical_information_rounded,
      _ => Icons.description_rounded
    };

// ============================================================================ A01 / A06
class DocumentsScreen extends StatefulWidget {
  const DocumentsScreen({super.key, this.forceEmpty = false, ClaimsRepository? repo}) : _repo = repo;
  final bool forceEmpty;
  final ClaimsRepository? _repo;
  ClaimsRepository get repo => _repo ?? repos.claims;

  @override
  State<DocumentsScreen> createState() => _DocumentsScreenState();
}

class _DocumentsScreenState extends State<DocumentsScreen> {
  int tab = 0;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      key: ValueKey(tab),
      load: () => widget.repo.documents(tab == 0 ? 'todo' : 'sent'),
      builder: (context, d, live, reload) {
        final groups = widget.forceEmpty && tab == 0 ? const <Json>[] : (d['groups'] as List).cast<Json>();
        final counts = d['counts'] as Json;
        final todo = widget.forceEmpty ? 0 : (counts['todo'] as num).toInt();
        final sent = (counts['sent_today'] as num).toInt();
        final nDocs = groups.fold<int>(0, (a, g) => a + (g['items'] as List).length);
        return ModulePage(
            module: _m,
            live: live,
            icon: Icons.photo_camera_rounded,
            title: tab == 0 ? (nDocs == 0 ? 'Nothing to photograph' : '$nDocs photos needed') : 'Photos sent today',
            subtitle: 'Meghna Hospital, Ward 3',
            onRefresh: () async => reload(),
            actions: [HeroAction(Icons.notifications_rounded, onTap: () => context.push('/staff/alerts'), tooltip: 'Alerts', badge: true)],
            heroBottom: SegmentTabs(color: _m.color, selected: tab, onChanged: (i) => setState(() => tab = i), labels: ['To do $todo', 'Sent today $sent']),
            children: [
              if (tab == 0 && groups.isEmpty) ..._empty(context),
              for (final g in groups) tab == 0 ? _group(context, g) : _sentGroup(context, g),
              if (groups.isNotEmpty) const Center(child: LocalAIBadge(text: 'Each photo is checked on this phone before it is sent'))
            ]);
      });

  Widget _group(BuildContext context, Json g) {
    final urgent = g['urgent'] == true;
    return EhCard(
        strip: urgent ? EhColors.critical : _m.color,
        padding: const EdgeInsets.all(14),
        onTap: () => context.push('/claims/patient/${g['claim_id']}'),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Container(
                width: 56,
                height: 56,
                decoration: BoxDecoration(gradient: LinearGradient(colors: [_m.color, _m.deep]), borderRadius: BorderRadius.circular(16)),
                child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                  const Text('BED', style: TextStyle(color: Colors.white, fontSize: 10.5, fontWeight: FontWeight.w800, letterSpacing: 1)),
                  Text('${g['bed']}', style: ehHeading(22, color: Colors.white, weight: FontWeight.w700))
                ])),
            const SizedBox(width: 12),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('${g['patient']}', style: ehHeading(18)),
              Row(children: [
                const Icon(Icons.schedule_rounded, size: 16, color: EhColors.text3),
                const SizedBox(width: 4),
                Expanded(child: Text('${g['due']}', style: const TextStyle(color: EhColors.text2, fontWeight: FontWeight.w600)))
              ])
            ])),
            if (urgent) const StatusChip('Urgent', tone: Tone.critical)
          ]),
          const SizedBox(height: 10),
          for (final it in (g['items'] as List).cast<Json>())
            Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(color: it['take_again'] == true ? EhColors.watchTint : EhColors.mist, borderRadius: BorderRadius.circular(16)),
                    child: Row(children: [
                      IconTile(docIcon(it['doc_type'] as String?), color: it['take_again'] == true ? EhColors.amber : EhColors.cobalt, size: 42, soft: true),
                      const SizedBox(width: 10),
                      Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Row(children: [
                          Flexible(
                              child: Text('${it['label']}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15.5, color: EhColors.midnight))),
                          if (it['take_again'] == true) ...[
                            const SizedBox(width: 6),
                            const StatusChip('Take again', tone: Tone.watch, icon: Icons.replay_rounded)
                          ]
                        ]),
                        if ('${it['hint']}'.isNotEmpty) Text('${it['hint']}', style: const TextStyle(fontSize: 13.5, color: EhColors.text2))
                      ])),
                      const SizedBox(width: 6),
                      IconButton.filled(
                          style: IconButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size(48, 48)),
                          tooltip: 'Open the camera',
                          onPressed: () => it['from_query'] == true && '${it['task_id']}'.isNotEmpty
                              ? context.push('/claims/query-task/${it['task_id']}')
                              : context.push('/claims/capture', extra: {...it, 'patient': g['patient'], 'bed': g['bed']}),
                          icon: const Icon(Icons.photo_camera_rounded))
                    ])))
        ]));
  }

  Widget _sentGroup(BuildContext context, Json g) => EhCard(
          child: Column(children: [
        for (final it in (g['items'] as List).cast<Json>())
          Padding(
              padding: const EdgeInsets.symmetric(vertical: 6),
              child: Row(children: [
                IconTile(docIcon(it['doc_type'] as String?), color: EhColors.green, size: 42, soft: true),
                const SizedBox(width: 10),
                Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${it['label']}', style: const TextStyle(fontWeight: FontWeight.w700)),
                  Text('${g['patient']}, bed ${g['bed']}', style: const TextStyle(color: EhColors.text3, fontSize: 13.5))
                ])),
                const StatusChip('Sent', tone: Tone.good),
                const SizedBox(width: 6),
                Text('${it['sent_at']}'.contains('T') ? '${it['sent_at']}'.substring(11, 16) : '${it['sent_at']}',
                    style: const TextStyle(color: EhColors.text3))
              ]))
      ]));

  List<Widget> _empty(BuildContext context) => [
        const EmptyState(
            icon: Icons.task_alt_rounded,
            color: EhColors.green,
            title: 'Nothing to photograph',
            body: 'Every document asked from Ward 3 is in. New requests appear here with the patient and bed.'),
        FilledButton.icon(
            style: FilledButton.styleFrom(backgroundColor: _m.color),
            onPressed: () => context.push('/claims/capture'),
            icon: const Icon(Icons.add_a_photo_rounded),
            label: const Text('Photograph something else')),
        OutlinedButton.icon(onPressed: () => setState(() => tab = 1), icon: const Icon(Icons.history_rounded), label: const Text('See photos sent today'))
      ];
}

// ============================================================================ A02 take the photo
class CaptureScreen extends StatefulWidget {
  const CaptureScreen({super.key, this.request});
  final Json? request;

  @override
  State<CaptureScreen> createState() => _CaptureScreenState();
}

class _CaptureScreenState extends State<CaptureScreen> {
  bool flash = false, auto = true, edges = true, live = false, taking = false;
  final cam = devices.documentCamera;

  Json get req => widget.request ?? {'label': 'Implant sticker', 'patient': 'Sumit Haldar', 'bed': '14', 'request_id': 'req-1', 'doc_type': 'implant_invoice'};

  @override
  void initState() {
    super.initState();
    cam.open().then((ok) {
      if (mounted) setState(() => live = ok);
    });
  }

  @override
  void dispose() {
    cam.close();
    super.dispose();
  }

  /// Real camera: take the photo and check it on the phone first (A03 or A07).
  /// Web demo: tapping the picture toggles a good or bad photo.
  Future<void> _shoot() async {
    if (!live) {
      context.pushReplacement(edges ? '/claims/capture/review' : '/claims/capture/unreadable', extra: req);
      return;
    }
    setState(() => taking = true);
    final photo = await cam.capture();
    if (!mounted) return;
    setState(() => taking = false);
    if (photo == null) return;
    context.pushReplacement(photo.quality.ok ? '/claims/capture/review' : '/claims/capture/unreadable',
        extra: {...req, 'photo': photo.bytes, 'checks': photo.quality.checks});
  }

  @override
  Widget build(BuildContext context) {
    final top = MediaQuery.paddingOf(context).top;
    return Scaffold(
        backgroundColor: EhColors.midnight,
        body: Column(children: [
          Padding(
              padding: EdgeInsets.fromLTRB(12, top + 8, 12, 8),
              child: Row(children: [
                IconButton(tooltip: 'Close the camera', onPressed: () => context.pop(), icon: const Icon(Icons.close_rounded, color: Colors.white, size: 28)),
                Expanded(
                    child: Column(children: [
                  Text('${req['label']}', style: ehHeading(18, color: Colors.white)),
                  Text('${req['patient']}, bed ${req['bed']}', style: const TextStyle(color: Colors.white70))
                ])),
                IconButton(
                    tooltip: 'Flash',
                    onPressed: () => setState(() => cam.setFlash(flash = !flash)),
                    icon: Icon(flash ? Icons.flash_on_rounded : Icons.flash_off_rounded, color: flash ? const Color(0xFFFCD34D) : Colors.white))
              ])),
          Expanded(
              child: GestureDetector(
                  onTap: live ? null : () => setState(() => edges = !edges),
                  child: CameraStage(
                      mode: live ? StageMode.blank : (edges ? StageMode.document : StageMode.documentBad),
                      height: double.infinity,
                      radius: 0,
                      children: [
                        if (live) Positioned.fill(child: cam.preview()),
                        Positioned(
                            top: 16,
                            left: 16,
                            right: 16,
                            child: Center(
                                child: StagePill(
                                    big: true,
                                    text: live
                                        ? 'Fit all four corners in. Hold steady.'
                                        : (edges ? 'All four corners are in. Hold steady.' : 'Edges not found. Move back a little.'),
                                    icon: edges ? Icons.check_circle_rounded : Icons.crop_free_rounded,
                                    color: edges ? const Color(0xFF4ADE80) : const Color(0xFFFF6B81)))),
                        const Positioned(
                            bottom: 16, left: 0, right: 0, child: Center(child: LocalAIBadge(dark: true, text: 'Runs on this phone. Nothing is uploaded yet.')))
                      ]))),
          SafeArea(
              top: false,
              child: Padding(
                  padding: const EdgeInsets.fromLTRB(24, 16, 24, 16),
                  child: Row(children: [
                    const SizedBox(width: 80, child: Text('Page 1 of 1', style: TextStyle(color: Colors.white70, fontWeight: FontWeight.w600))),
                    const Spacer(),
                    Semantics(
                        label: 'Take the photo',
                        button: true,
                        child: GestureDetector(
                            onTap: taking ? null : _shoot,
                            child: Container(
                                width: 84,
                                height: 84,
                                decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 5)),
                                padding: const EdgeInsets.all(6),
                                child: Container(decoration: BoxDecoration(shape: BoxShape.circle, color: edges ? const Color(0xFF4ADE80) : Colors.white))))),
                    const Spacer(),
                    SizedBox(
                        width: 80,
                        child: Column(children: [
                          Switch(value: auto, onChanged: (v) => setState(() => auto = v), activeTrackColor: EhColors.amber),
                          const Text('Auto', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w600))
                        ]))
                  ])))
        ]));
  }
}

// ============================================================================ A03 check the photo
class CaptureReviewScreen extends StatefulWidget {
  const CaptureReviewScreen({super.key, this.request, ClaimsRepository? repo}) : _repo = repo;
  final Json? request;
  final ClaimsRepository? _repo;
  ClaimsRepository get repo => _repo ?? repos.claims;

  @override
  State<CaptureReviewScreen> createState() => _CaptureReviewScreenState();
}

class _CaptureReviewScreenState extends State<CaptureReviewScreen> {
  late String type = '${req['label']}';
  bool sending = false;

  Json get req => widget.request ?? {'label': 'Implant sticker', 'patient': 'Sumit Haldar', 'bed': '14', 'request_id': 'req-1', 'doc_type': 'implant_invoice'};

  @override
  Widget build(BuildContext context) {
    final checks = ((req['checks'] as List?) ?? ClaimsRepository.demoPassed['checks'] as List).cast<Json>();
    return ModulePage(
        module: _m,
        title: 'Check the photo',
        subtitle: '$type for ${req['patient']}, bed ${req['bed']}',
        bottom: Row(children: [
          Expanded(
              child: OutlinedButton.icon(
                  onPressed: () => context.pushReplacement('/claims/capture', extra: req),
                  icon: const Icon(Icons.replay_rounded),
                  label: const Text('Take again'))),
          const SizedBox(width: 10),
          Expanded(
              flex: 2,
              child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: _m.color),
                  onPressed: sending
                      ? null
                      : () async {
                          setState(() => sending = true);
                          final r = await widget.repo.capture(
                              requestId: '${req['request_id'] ?? ''}'.isEmpty ? null : '${req['request_id']}',
                              docType: req['doc_type'] as String?,
                              photo: req['photo'] as Uint8List?);
                          if (!context.mounted) return;
                          if (r['result'] == 'failed') {
                            context.pushReplacement('/claims/capture/unreadable', extra: {...req, 'checks': r['checks'], 'tip': r['tip']});
                            return;
                          }
                          actionResult(context, r['sent'] == true, 'Photo sent to the insurance desk');
                          context.go('/claims/documents');
                        },
                  icon: sending
                      ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.5, color: Colors.white))
                      : const Icon(Icons.send_rounded),
                  label: const Text('Use this photo')))
        ]),
        children: [
          _Photo(req, height: 260),
          Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(color: EhColors.goodTint, borderRadius: BorderRadius.circular(20)),
              child: Column(children: [
                Row(children: [
                  const Icon(Icons.verified_rounded, color: EhColors.good, size: 30),
                  const SizedBox(width: 8),
                  Expanded(child: Text('This photo is good', style: ehHeading(19, color: EhColors.good))),
                  const LocalAIBadge()
                ]),
                const SizedBox(height: 8),
                for (final c in checks)
                  Padding(
                      padding: const EdgeInsets.symmetric(vertical: 5),
                      child: Row(children: [
                        const Icon(Icons.check_circle_rounded, color: EhColors.good),
                        const SizedBox(width: 8),
                        Expanded(child: Text('${c['label']}', style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15.5))),
                        const StatusChip('Passed', tone: Tone.good)
                      ]))
              ])),
          EhCard(
              child: Row(children: [
            IconTile(docIcon(req['doc_type'] as String?), color: _m.color, size: 46),
            const SizedBox(width: 12),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('This looks like', style: TextStyle(color: EhColors.text3, fontWeight: FontWeight.w600)),
              Text(type, style: ehHeading(18))
            ])),
            TextButton.icon(onPressed: () => _changeType(context), icon: const Icon(Icons.edit_rounded), label: const Text('Change'))
          ]))
        ]);
  }

  void _changeType(BuildContext context) => showEhSheet(
      context,
      Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Text('Document type', style: ehHeading(20)),
            const SizedBox(height: 10),
            for (final t in ['Implant sticker', 'Consent form', 'Operation note', 'Nursing chart', 'Referral letter', 'Blood transfusion note'])
              ListTile(
                  minTileHeight: 52,
                  leading: Icon(t == type ? Icons.radio_button_checked_rounded : Icons.radio_button_off_rounded, color: _m.color),
                  title: Text(t, style: const TextStyle(fontWeight: FontWeight.w600)),
                  onTap: () {
                    setState(() => type = t);
                    Navigator.pop(context);
                  })
          ])));
}

// ============================================================================ A07 photo could not be read
class UnreadableScreen extends StatelessWidget {
  const UnreadableScreen({super.key, this.request});
  final Json? request;

  @override
  Widget build(BuildContext context) {
    final req = request ?? {'label': 'Consent form', 'patient': 'Sumit Haldar', 'bed': '14', 'doc_type': 'consent'};
    final checks = ((req['checks'] as List?) ?? ClaimsRepository.demoFailed['checks'] as List).cast<Json>();
    return ModulePage(
        module: _m,
        title: 'Photo could not be read',
        subtitle: '${req['label']} for ${req['patient']}, bed ${req['bed']}',
        gradient: const LinearGradient(colors: [Color(0xFFBE123C), EhColors.rose, EhColors.amber]),
        heroBottom: const StatusChip('Not sent', tone: Tone.critical, icon: Icons.cloud_off_rounded, big: true),
        bottom: Column(mainAxisSize: MainAxisSize.min, children: [
          FilledButton.icon(
              style: FilledButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size.fromHeight(52)),
              onPressed: () => context.pushReplacement('/claims/capture', extra: req),
              icon: const Icon(Icons.photo_camera_rounded),
              label: const Text('Take again')),
          const SizedBox(height: 8),
          OutlinedButton.icon(
              style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(52)),
              onPressed: () async {
                final ok = await repos.claims.act(
                    'POST',
                    '/platform/tasks',
                    {
                      'module': 'claims',
                      'kind': 'faint_paper',
                      'title': 'Paper itself is faint: ${req['label']}',
                      'detail': '${req['patient']}, bed ${req['bed']}',
                      'priority': 'high',
                      'role_key': 'insurance_desk'
                    },
                    'Tell the desk: paper is faint');
                if (context.mounted) actionResult(context, ok, 'The insurance desk is told the paper itself is faint');
              },
              icon: const Icon(Icons.support_agent_rounded),
              label: const Text('The paper itself is faint'))
        ]),
        children: [
          _Photo(req, height: 200, bad: true),
          EhCard(
              child: Column(children: [
            for (final c in checks)
              Padding(
                  padding: const EdgeInsets.symmetric(vertical: 6),
                  child: Row(children: [
                    Icon(c['passed'] == true ? Icons.check_circle_rounded : Icons.cancel_rounded,
                        color: c['passed'] == true ? EhColors.good : EhColors.critical, size: 28),
                    const SizedBox(width: 10),
                    Expanded(child: Text('${c['label']}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15.5))),
                    StatusChip(c['passed'] == true ? 'Passed' : 'Failed', tone: c['passed'] == true ? Tone.good : Tone.critical)
                  ]))
          ])),
          const SectionTitle('What to try', icon: Icons.tips_and_updates_rounded, color: EhColors.amber, trailing: LocalAIBadge(text: 'Checked on this phone')),
          EhCard(
              child: Column(children: [
            StepRow(n: 1, text: 'Lay the page flat on a table', color: _m.color, icon: Icons.table_restaurant_rounded),
            StepRow(n: 2, text: 'Step back until all four corners show', color: _m.color, icon: Icons.crop_free_rounded),
            StepRow(n: 3, text: 'Hold still until the dot turns green', color: _m.color, icon: Icons.circle)
          ]))
        ]);
  }
}

/// The photo just taken, or the drawn stand-in in the web demo.
class _Photo extends StatelessWidget {
  const _Photo(this.req, {required this.height, this.bad = false});
  final Json req;
  final double height;
  final bool bad;

  @override
  Widget build(BuildContext context) => switch (req['photo']) {
        final Uint8List bytes => ClipRRect(borderRadius: BorderRadius.circular(24), child: Image.memory(bytes, height: height, fit: BoxFit.cover)),
        _ => CameraStage(mode: bad ? StageMode.documentBad : StageMode.document, height: height)
      };
}

// ============================================================================ A04 claim progress
class ClaimProgressScreen extends StatelessWidget {
  const ClaimProgressScreen({super.key, required this.claimId, ClaimsRepository? repo}) : _repo = repo;
  final String claimId;
  final ClaimsRepository? _repo;
  ClaimsRepository get repo => _repo ?? repos.claims;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => repo.progress(claimId),
      builder: (context, d, live, _) {
        final total = (d['total'] as num).toInt(), present = (d['present'] as num).toInt();
        final owed = (d['owed'] as List).cast<Json>();
        final readiness = '${d['readiness']}';
        final tone = readiness == 'ready' ? Tone.good : (readiness == 'needs_fixes' ? Tone.watch : Tone.critical);
        return ModulePage(module: _m, live: live, title: '${d['patient']}', subtitle: '${d['detail']}', icon: Icons.receipt_long_rounded, children: [
          EhCard(
              child: Row(children: [
            ProgressRing(
                value: total == 0 ? 0 : present / total,
                color: _m.color,
                size: 100,
                stroke: 12,
                center: Column(mainAxisSize: MainAxisSize.min, children: [
                  Text('$present/$total', style: ehHeading(22, weight: FontWeight.w700)),
                  const Text('in', style: TextStyle(color: EhColors.text3, fontWeight: FontWeight.w600))
                ])),
            const SizedBox(width: 16),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              StatusChip('${d['readiness_word']}', tone: tone, big: true),
              const SizedBox(height: 8),
              Text(owed.isEmpty ? 'Nothing more from the ward.' : 'Waits for ${owed.length} more from the ward.',
                  style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w600, color: EhColors.midnight))
            ]))
          ])),
          if (owed.isNotEmpty) const SectionTitle('Still needed from the ward', icon: Icons.photo_camera_rounded),
          for (final o in owed)
            EhCard(
                strip: o['state'] == 'unreadable' ? EhColors.amber : EhColors.critical,
                child: Row(children: [
                  IconTile(docIcon(o['doc_type'] as String?), color: _m.color, size: 44, soft: true),
                  const SizedBox(width: 10),
                  Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('${o['label']}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15.5)),
                    const SizedBox(height: 4),
                    o['state'] == 'unreadable'
                        ? const StatusChip('Take again', tone: Tone.watch, icon: Icons.replay_rounded)
                        : const StatusChip('Missing', tone: Tone.critical)
                  ])),
                  IconButton.filled(
                      style: IconButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size(48, 48)),
                      tooltip: 'Open the camera',
                      onPressed: () => context.push('/claims/capture', extra: {...o, 'patient': d['patient'], 'bed': '14'}),
                      icon: const Icon(Icons.photo_camera_rounded))
                ])),
          Theme(
              data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
              child: EhCard(
                  padding: EdgeInsets.zero,
                  child: ExpansionTile(
                      leading: const IconTile(Icons.folder_rounded, color: EhColors.green, size: 40, soft: true),
                      title: Text('See the $present documents that are in', style: const TextStyle(fontWeight: FontWeight.w700)),
                      children: [
                        for (final doc in (d['documents'] as List))
                          ListTile(dense: true, leading: const Icon(Icons.check_circle_rounded, color: EhColors.good), title: Text('$doc'))
                      ]))),
          const SectionTitle('What happened', icon: Icons.timeline_rounded),
          EhCard(
              child: Column(children: [
            for (final (i, t) in (d['timeline'] as List).cast<Json>().indexed)
              TimelineRow(
                  time: '',
                  title: '${t['label']}',
                  sub: [if ('${t['by']}'.isNotEmpty) '${t['by']}', dayMonthHm('${t['at']}')].join(' · '),
                  color: _m.color,
                  icon: i == 0 ? Icons.notifications_active_rounded : Icons.circle,
                  last: i == (d['timeline'] as List).length - 1)
          ]))
        ]);
      });
}

// ============================================================================ A05 a query needs one document
class QueryTaskScreen extends StatefulWidget {
  const QueryTaskScreen({super.key, required this.taskId, ClaimsRepository? repo}) : _repo = repo;
  final String taskId;
  final ClaimsRepository? _repo;
  ClaimsRepository get repo => _repo ?? repos.claims;

  @override
  State<QueryTaskScreen> createState() => _QueryTaskScreenState();
}

class _QueryTaskScreenState extends State<QueryTaskScreen> {
  bool gaveUp = false;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: () => widget.repo.queryTask(widget.taskId),
      builder: (context, d, live, _) {
        final steps = (d['steps'] as List).where((s) => '$s'.isNotEmpty).toList();
        final done = d['done'] == true;
        return ModulePage(
            module: _m,
            live: live,
            title: 'A query needs one document',
            subtitle: 'Reply to the payer is due ${dayMonthHm('${d['due']}').split(',').first}',
            gradient: const LinearGradient(colors: [Color(0xFFEA580C), EhColors.amber, EhColors.rose]),
            heroBottom: StatusChip(done ? 'Done' : (gaveUp ? 'Passed to the desk' : 'Urgent'),
                tone: done ? Tone.good : (gaveUp ? Tone.neutral : Tone.critical), big: true),
            bottom: Column(mainAxisSize: MainAxisSize.min, children: [
              FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: _m.color, minimumSize: const Size.fromHeight(52)),
                  onPressed: gaveUp
                      ? null
                      : () => context.push('/claims/capture',
                          extra: {'label': d['label'], 'patient': d['patient'], 'bed': '7', 'request_id': d['request_id'], 'doc_type': d['doc_type']}),
                  icon: const Icon(Icons.photo_camera_rounded),
                  label: const Text('Open the camera')),
              const SizedBox(height: 8),
              OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(52)),
                  onPressed: gaveUp
                      ? null
                      : () async {
                          setState(() => gaveUp = true);
                          final ok = await widget.repo.cannotFind(widget.taskId);
                          if (context.mounted) actionResult(context, ok, 'The insurance desk is told');
                        },
                  icon: const Icon(Icons.search_off_rounded),
                  label: const Text('I cannot find this page'))
            ]),
            children: [
              EhCard(
                  strip: _m.color,
                  child: Row(children: [
                    IconTile(docIcon(d['doc_type'] as String?), color: _m.color, size: 56),
                    const SizedBox(width: 12),
                    Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      const Text('One page for the payer', style: TextStyle(color: EhColors.text3, fontWeight: FontWeight.w600)),
                      Text('${d['label']}', style: ehHeading(19)),
                      Text('${d['patient']}', style: const TextStyle(color: EhColors.text2, fontWeight: FontWeight.w600))
                    ]))
                  ])),
              EhCard(
                  color: EhColors.watchTint,
                  child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Icon(Icons.help_center_rounded, color: EhColors.watch, size: 28),
                    const SizedBox(width: 10),
                    Expanded(child: Text('${d['why']}', style: const TextStyle(fontSize: 15.5, height: 1.4, color: EhColors.midnight)))
                  ])),
              const SectionTitle('Where to find it', icon: Icons.location_on_rounded, color: EhColors.rose),
              EhCard(child: Column(children: [for (var i = 0; i < steps.length; i++) StepRow(n: i + 1, text: '${steps[i]}', color: _m.color)])),
              Row(children: [
                const InitialsAvatar('SD', color: EhColors.violet, size: 36),
                const SizedBox(width: 10),
                Expanded(
                    child: Text('Asked by ${d['asked_by']} at the insurance desk', style: const TextStyle(color: EhColors.text2, fontWeight: FontWeight.w600)))
              ])
            ]);
      });
}
