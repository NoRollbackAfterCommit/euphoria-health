import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/reports_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';
import 'reports_views.dart';

const _m = EhModule.reports;

/// Held critical results waiting for the pathologist (entry to A07).
class HeldListScreen extends StatelessWidget {
  const HeldListScreen({super.key, ReportsRepository? repo}) : _repo = repo;
  final ReportsRepository? _repo;
  ReportsRepository get repo => _repo ?? repos.reports;

  @override
  Widget build(BuildContext context) => Loader<List<Json>>(
        load: repo.holds,
        builder: (context, holds, live, reload) => ModulePage(
          module: _m,
          live: live,
          title: 'Held results',
          subtitle: 'Critical values wait for a pathologist',
          stats: [HeroStat('${holds.length}', 'on hold', icon: Icons.pan_tool_rounded)],
          onRefresh: () async => reload(),
          children: [
            if (holds.isEmpty) EmptyState(icon: Icons.verified_rounded, color: EhColors.green, title: 'Nothing on hold'),
            for (final h in holds)
              TaskCard(
                color: EhColors.rose,
                icon: Icons.biotech_rounded,
                chip: StatusChip(flagWord(context, '${h['flag']}'), tone: flagTone('${h['flag']}')),
                time: '${h['held_minutes']} min',
                title: '${h['test']} ${h['value']} ${h['unit']}',
                subtitle: '${h['patient']}',
                actionLabel: 'Review result',
                onTap: () => context.push('/staff/holds/${h['id']}'),
              ),
          ],
        ),
      );
}

/// A07 Release a held result (pathologist, staff, English).
class HeldResultScreen extends StatefulWidget {
  const HeldResultScreen({super.key, required this.holdId, ReportsRepository? repo}) : _repo = repo;
  final String holdId;
  final ReportsRepository? _repo;
  ReportsRepository get repo => _repo ?? repos.reports;

  @override
  State<HeldResultScreen> createState() => _HeldResultScreenState();
}

class _HeldResultScreenState extends State<HeldResultScreen> {
  bool released = false;

  @override
  Widget build(BuildContext context) => Loader<Json>(
        load: () => widget.repo.hold(widget.holdId),
        builder: (context, h, live, _) {
          final flag = '${h['flag']}';
          final history = (h['history'] as List).cast<Json>();
          return ModulePage(
            module: _m,
            live: live,
            title: 'Release a held result',
            subtitle: '${h['patient']}',
            gradient: const LinearGradient(colors: [Color(0xFF6D28D9), EhColors.violet, EhColors.rose]),
            heroBottom: Wrap(spacing: 8, children: [
              StatusChip(released ? 'Released' : 'Held ${h['held_minutes']} min', tone: released ? Tone.good : Tone.critical, icon: released ? Icons.lock_open_rounded : Icons.pan_tool_rounded, big: true),
            ]),
            bottom: released
                ? FilledButton.icon(onPressed: () => context.pop(), icon: const Icon(Icons.arrow_back_rounded), label: const Text('Back to held results'))
                : ApprovalBar(
                    who: 'You are releasing as ${appState.user?.name ?? 'pathologist'}, Pathologist',
                    label: 'Release result',
                    icon: Icons.lock_open_rounded,
                    color: _m.color,
                    secondary: 'Call the lab',
                    onSecondary: () => callNumber(context, '[PHONE]'),
                    onPressed: () async {
                      setState(() => released = true);
                      final ok = await widget.repo.release(widget.holdId);
                      if (context.mounted) actionResult(context, ok, 'Result released. ${h['referring']} is told.');
                    },
                  ),
            children: [
              EhCard(
                strip: EhColors.critical,
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    const IconTile(Icons.biotech_rounded, color: EhColors.rose, size: 44),
                    const SizedBox(width: 10),
                    Expanded(child: Text('${h['test']} is on hold', style: ehHeading(18))),
                  ]),
                  const SizedBox(height: 8),
                  Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
                    Text('${h['value']}', style: ehHeading(52, color: EhColors.critical, weight: FontWeight.w700)),
                    const SizedBox(width: 8),
                    Padding(padding: const EdgeInsets.only(bottom: 10), child: Text('${h['unit']}', style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600, color: EhColors.text2))),
                    const Spacer(),
                    StatusChip(flagWord(context, flag), tone: Tone.critical, icon: Icons.north_rounded),
                  ]),
                  const SourceChip('Report, page 1'),
                ]),
              ),
              EhCard(
                child: Column(children: [
                  FactRow(icon: Icons.straighten_rounded, label: 'Range on report', value: '${h['range_text']}', color: EhColors.green),
                  const FactRow(icon: Icons.warning_amber_rounded, label: 'Lab critical limit', value: 'Above [LIMIT] mmol/L', color: EhColors.rose),
                  if ('${h['repeat']}'.isNotEmpty) FactRow(icon: Icons.replay_rounded, label: 'Repeat run, same sample', value: '${h['repeat']}', color: EhColors.violet),
                ]),
              ),
              if (history.isNotEmpty) const SectionTitle('Earlier values', icon: Icons.history_rounded),
              if (history.isNotEmpty)
                EhCard(
                  child: Column(children: [
                    for (var i = 0; i < history.length; i++)
                      TimelineRow(
                        time: '',
                        title: '${history[i]['value']}',
                        sub: '${history[i]['date']}',
                        icon: Icons.check_rounded,
                        tone: Tone.good,
                        last: i == history.length - 1,
                      ),
                  ]),
                ),
              EhCard(
                color: EhColors.cobaltTint,
                child: Row(children: [
                  const Icon(Icons.campaign_rounded, color: EhColors.cobaltText),
                  const SizedBox(width: 10),
                  Expanded(child: Text('Releasing tells ${h['referring']}, the referring doctor, then sends the report to the patient.')),
                ]),
              ),
            ],
          );
        },
      );
}
