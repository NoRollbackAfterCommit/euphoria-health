import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/platform_repository.dart';
import '../../../../data/repositories/repository.dart';
import '../../../../data/services/locator.dart';
import '../../../../data/services/outbox.dart';
import '../../../../l10n/app_localizations.dart';
import '../../../core/i18n.dart';
import '../../../core/module_links.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

String _greeting(BuildContext c) {
  final h = DateTime.now().hour;
  return h < 12
      ? c.tr('Good morning', 'সুপ্রভাত', 'सुप्रभात')
      : h < 17
          ? c.tr('Good afternoon', 'শুভ দুপুর', 'नमस्कार')
          : c.tr('Good evening', 'শুভ সন্ধ্যা', 'शुभ संध्या');
}

String firstName(String full) {
  final parts = full.split(' ');
  if (parts.length > 1 && (parts.first == 'Dr.' || parts.first == 'Sr.')) return '${parts[0]} ${parts.last}';
  return parts.first;
}

/// A01 Staff home: tasks that need this person now, later today, or done.
class StaffHomeScreen extends StatefulWidget {
  const StaffHomeScreen({super.key, PlatformRepository? repo}) : _repo = repo;
  final PlatformRepository? _repo;
  PlatformRepository get repo => _repo ?? repos.platform;

  @override
  State<StaffHomeScreen> createState() => _StaffHomeScreenState();
}

class _StaffHomeScreenState extends State<StaffHomeScreen> {
  int tab = 0;
  static const tabs = ['now', 'later', 'done'];
  late Future<Loaded<Json>> f = widget.repo.staffHome(tabs[tab]);

  void _tab(int i) => setState(() {
        tab = i;
        f = widget.repo.staffHome(tabs[i]);
      });

  @override
  Widget build(BuildContext context) {
    final user = appState.user!;
    return FutureBuilder<Loaded<Json>>(
        future: f,
        builder: (context, snap) {
          final d = snap.data?.data ?? PlatformRepository.demoStaffHome(tabs[tab]);
          final tasks = (d['tasks'] as List).cast<Json>();
          final urgent = tasks.where((t) => t['priority'] == 'urgent').length;
          final unread = (d['unread_alerts'] ?? 0) as int;
          return Scaffold(
              floatingActionButton: FloatingActionButton.extended(
                  heroTag: 'scan',
                  backgroundColor: EhColors.amber,
                  foregroundColor: Colors.white,
                  onPressed: () => context.push('/claims/capture'),
                  icon: const Icon(Icons.document_scanner_rounded),
                  label: Text(context.tr('Scan a document', 'নথি স্ক্যান', 'दस्तावेज़ स्कैन'))),
              body: ModulePage(
                  module: EhModule.platform,
                  back: false,
                  live: snap.data?.live,
                  icon: Icons.local_hospital_rounded,
                  title: '${_greeting(context)}, ${firstName(user.name)}',
                  subtitle: '${user.org} · ${user.roleTitle}',
                  actions: [HeroAction(Icons.notifications_rounded, badge: unread > 0, tooltip: 'Alerts', onTap: () => context.go('/staff/alerts'))],
                  stats: [
                    HeroStat(context.n(tasks.length), tab == 2 ? context.tr('done', 'শেষ', 'पूरे') : context.tr('tasks', 'কাজ', 'काम'),
                        icon: Icons.task_alt_rounded),
                    if (tab != 2) HeroStat(context.n(urgent), context.tr('urgent', 'জরুরি', 'ज़रूरी'), icon: Icons.priority_high_rounded)
                  ],
                  heroBottom: SegmentTabs(
                      color: EhColors.cobalt,
                      selected: tab,
                      onChanged: _tab,
                      labels: [context.tr('Now', 'এখন', 'अभी'), context.tr('Later today', 'পরে', 'बाद में'), context.tr('Done', 'হয়েছে', 'हो गया')]),
                  children: [
                    if (snap.connectionState == ConnectionState.waiting) const LinearProgressIndicator(),
                    if (tasks.isEmpty)
                      EmptyState(icon: Icons.celebration_rounded, color: EhColors.green, title: context.tr('Nothing here', 'কিছু নেই', 'कुछ नहीं')),
                    for (final t in tasks) _taskCard(context, t),
                    SectionTitle(context.tr('My work', 'আমার কাজ', 'मेरा काम'), icon: Icons.grid_view_rounded),
                    _ModuleGrid(roles: user.roles),
                    // Clear the floating "Scan a document" button (56 high + 16 margin) so the last card stays visible.
                    const SizedBox(height: 56 + kFloatingActionButtonMargin * 2 + 24)
                  ]));
        });
  }

  Widget _taskCard(BuildContext context, Json t) {
    final m = moduleOf(t['module'] as String?);
    final p = '${t['priority']}';
    final done = p == 'done' || tab == 2;
    return TaskCard(
        color: m.color,
        icon: m.icon,
        overline: m.en,
        title: '${t['title']}',
        subtitle: '${t['detail'] ?? ''}'.isEmpty ? (t['patient'] as String?) : '${t['detail']}',
        time: '${t['time'] ?? ''}',
        chip: done
            ? const StatusChip('Done', tone: Tone.good)
            : p == 'urgent'
                ? const StatusChip('Urgent', tone: Tone.critical)
                : p == 'high'
                    ? const StatusChip('Soon', tone: Tone.watch, icon: Icons.schedule_rounded)
                    : const StatusChip('Today', tone: Tone.info, icon: Icons.today_rounded),
        actionLabel: done ? null : '${t['next_step'] ?? 'Open'}',
        actionIcon: m == EhModule.aftercare ? Icons.phone_in_talk_rounded : (m == EhModule.claims ? Icons.photo_camera_rounded : Icons.arrow_forward_rounded),
        onTap: () => context.push(routeForTask(t)));
  }
}

class _ModuleGrid extends StatelessWidget {
  const _ModuleGrid({required this.roles});
  final List<String> roles;

  @override
  Widget build(BuildContext context) {
    final mine = [
      for (final m in staffModules)
        if (m.$3.any(roles.contains)) m
    ];
    final list = mine.isEmpty ? staffModules : mine;
    return GridView.count(
        crossAxisCount: 2,
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        mainAxisSpacing: 12,
        crossAxisSpacing: 12,
        childAspectRatio: 1.25,
        children: [
          for (final m in list) BigTile(icon: m.$1.icon, label: context.tr(m.$1.en, m.$1.bn, m.$1.hi), color: m.$1.color, onTap: () => context.push(m.$2))
        ]);
  }
}

/// Work: every module this person can use, as big colour tiles, plus the outbox.
class StaffWorkScreen extends StatelessWidget {
  const StaffWorkScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final roles = appState.user?.roles ?? const [];
    final mine = [
      for (final m in staffModules)
        if (m.$3.any(roles.contains)) m
    ];
    final others = [
      for (final m in staffModules)
        if (!mine.contains(m)) m
    ];
    return ModulePage(
        module: EhModule.reports,
        back: false,
        icon: Icons.grid_view_rounded,
        title: context.tr('Work', 'কাজ', 'काम'),
        subtitle: context.tr('Open a module', 'একটি মডিউল খুলুন', 'मॉड्यूल खोलें'),
        gradient: const LinearGradient(colors: [Color(0xFF5B2EE8), EhColors.violet, EhColors.pink]),
        children: [
          GridView.count(
              crossAxisCount: 2,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              mainAxisSpacing: 12,
              crossAxisSpacing: 12,
              childAspectRatio: 1.1,
              children: [
                for (final m in [...mine, ...others])
                  BigTile(
                      icon: m.$1.icon,
                      label: context.tr(m.$1.en, m.$1.bn, m.$1.hi),
                      sub: mine.contains(m) ? context.tr('For you', 'আপনার জন্য', 'आपके लिए') : null,
                      color: m.$1.color,
                      onTap: () => context.push(m.$2))
              ]),
          const OutboxCard()
        ]);
  }
}

/// Shows what waits on the phone to be sent ("N waiting to send"), with "Send now".
/// Items the server refused, or that ran out of tries, are marked and can be removed.
/// Items from before the update (no owner) wait until someone chooses "Send as me" or "Discard".
class OutboxCard extends StatelessWidget {
  const OutboxCard({super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
      listenable: appState.outbox,
      builder: (context, _) {
        final outbox = appState.outbox;
        final items = outbox.items;
        final waiting = outbox.waiting, failed = outbox.failedCount;
        String hm(DateTime t) => '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';
        return EhCard(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            ProgressRing(
                value: items.isEmpty ? 1 : 0.35,
                color: items.isEmpty ? EhColors.good : (failed > 0 ? EhColors.amber : EhColors.aqua),
                size: 52,
                stroke: 6,
                center: Icon(items.isEmpty ? Icons.cloud_done_rounded : Icons.cloud_upload_rounded,
                    color: items.isEmpty ? EhColors.good : (failed > 0 ? EhColors.amber : EhColors.aqua))),
            const SizedBox(width: 12),
            Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(context.tr('Waiting on this phone', 'ফোনে অপেক্ষায়', 'फ़ोन पर इंतज़ार'), style: ehHeading(17)),
              Wrap(spacing: 6, runSpacing: 4, children: [
                if (items.isEmpty) StatusChip(context.tr('All sent', 'সব পাঠানো', 'सब भेजा'), tone: Tone.good),
                if (waiting > 0) StatusChip('${context.n(waiting)} ${context.tr('waiting to send', 'পাঠানোর অপেক্ষায়', 'भेजने बाकी')}', tone: Tone.watch),
                if (failed > 0) StatusChip('${context.n(failed)} ${context.tr('not sent', 'যায়নি', 'नहीं गया')}', tone: Tone.critical)
              ])
            ])),
            if (items.isNotEmpty)
              TextButton.icon(
                  onPressed: () async {
                    final n = await syncService.sync(force: true);
                    if (context.mounted) toast(context, '${context.n(n)} ${context.tr('sent', 'পাঠানো হল', 'भेजे गए')}');
                  },
                  icon: const Icon(Icons.send_rounded),
                  label: Text(context.tr('Send now', 'এখন পাঠান', 'अभी भेजें')))
          ]),
          for (final i in items.reversed.take(4))
            Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Row(children: [
                  Icon(i.failed ? Icons.error_outline_rounded : Icons.schedule_send_rounded, size: 18, color: i.failed ? EhColors.critical : EhColors.text3),
                  const SizedBox(width: 8),
                  Expanded(
                      child: Tooltip(
                          message: i.lastError ?? '${i.method} ${i.path}',
                          child: Text(i.label.isEmpty ? i.path : i.label, style: const TextStyle(color: EhColors.midnight, fontWeight: FontWeight.w600)))),
                  if (i.attempts > 0)
                    Padding(padding: const EdgeInsets.only(right: 6), child: Text('×${context.n(i.attempts)}', style: const TextStyle(color: EhColors.text3))),
                  Text(hm(i.createdAt), style: const TextStyle(color: EhColors.text3)),
                  if (i.failed)
                    IconButton(
                        tooltip: context.tr('Remove', 'সরান', 'हटाएँ'),
                        visualDensity: VisualDensity.compact,
                        onPressed: () => outbox.remove(i.id),
                        icon: const Icon(Icons.delete_outline_rounded, size: 18))
                ])),
          if (outbox.legacy.isNotEmpty) _LegacyItems(outbox, hm)
        ]));
      });
}

/// "From before the update: N" — never sent on their own; send as the signed-in person, or discard.
class _LegacyItems extends StatelessWidget {
  const _LegacyItems(this.outbox, this.hm);
  final Outbox outbox;
  final String Function(DateTime) hm;

  Future<void> _send(BuildContext context, [int? id]) async {
    await outbox.adoptLegacy(id);
    final n = await syncService.sync(force: true);
    if (context.mounted) toast(context, '${context.n(n)} ${context.tr('sent', 'পাঠানো হল', 'भेजे गए')}');
  }

  Future<void> _discard(BuildContext context, [int? id]) async {
    final n = id == null ? outbox.legacy.length : 1;
    final ok = await showDialog<bool>(
        context: context,
        builder: (c) => AlertDialog(
              title: Text('${context.tr('Discard', 'বাদ দিন', 'हटाएँ')} ${context.n(n)}?'),
              content: Text(context.tr('They will never be sent.', 'এগুলো আর পাঠানো হবে না।', 'ये कभी नहीं भेजे जाएँगे।')),
              actions: [
                TextButton(onPressed: () => Navigator.pop(c, false), child: Text(context.tr('Keep', 'রাখুন', 'रखें'))),
                FilledButton(
                    style: FilledButton.styleFrom(backgroundColor: EhColors.critical),
                    onPressed: () => Navigator.pop(c, true),
                    child: Text(context.tr('Discard', 'বাদ দিন', 'हटाएँ')))
              ],
            ));
    if (ok == true) await outbox.discardLegacy(id);
  }

  @override
  Widget build(BuildContext context) {
    final sendAs = context.tr('Send as me', 'আমার নামে পাঠান', 'मेरे नाम से भेजें');
    final discard = context.tr('Discard', 'বাদ দিন', 'हटाएँ');
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Divider(height: 24),
      StatusChip('${context.tr('From before the update', 'আপডেটের আগের', 'अपडेट से पहले के')}: ${context.n(outbox.legacy.length)}',
          tone: Tone.watch, icon: Icons.history_rounded),
      Wrap(spacing: 4, children: [
        TextButton.icon(onPressed: () => _send(context), icon: const Icon(Icons.person_rounded), label: Text(sendAs)),
        TextButton.icon(onPressed: () => _discard(context), icon: const Icon(Icons.delete_sweep_rounded), label: Text(discard))
      ]),
      for (final i in outbox.legacy)
        Row(children: [
          const Icon(Icons.history_rounded, size: 18, color: EhColors.text3),
          const SizedBox(width: 8),
          Expanded(
              child: Tooltip(
                  message: '${i.method} ${i.path}',
                  child: Text(i.label.isEmpty ? i.path : i.label, style: const TextStyle(color: EhColors.midnight, fontWeight: FontWeight.w600)))),
          Text(hm(i.createdAt), style: const TextStyle(color: EhColors.text3)),
          IconButton(
              tooltip: sendAs,
              visualDensity: VisualDensity.compact,
              onPressed: () => _send(context, i.id),
              icon: const Icon(Icons.send_rounded, size: 18)),
          IconButton(
              tooltip: discard,
              visualDensity: VisualDensity.compact,
              onPressed: () => _discard(context, i.id),
              icon: const Icon(Icons.delete_outline_rounded, size: 18))
        ])
    ]);
  }
}

/// A05 Alerts: grouped Today and Earlier; unread and urgent marked in words.
class AlertsScreen extends StatefulWidget {
  const AlertsScreen({super.key, PlatformRepository? repo}) : _repo = repo;
  final PlatformRepository? _repo;
  PlatformRepository get repo => _repo ?? repos.platform;

  @override
  State<AlertsScreen> createState() => _AlertsScreenState();
}

class _AlertsScreenState extends State<AlertsScreen> {
  int filter = 0;
  final readIds = <String>{};
  bool allRead = false;

  @override
  Widget build(BuildContext context) => Loader<Json>(
      load: widget.repo.alerts,
      builder: (context, d, live, reload) {
        bool unread(Json a) => a['unread'] == true && !allRead && !readIds.contains(a['id']);
        final all = [...(d['today'] as List).cast<Json>(), ...(d['earlier'] as List).cast<Json>()];
        bool keep(Json a) => filter == 0 || (filter == 1 && unread(a)) || (filter == 2 && a['urgent'] == true);
        final today = (d['today'] as List).cast<Json>().where(keep).toList();
        final earlier = (d['earlier'] as List).cast<Json>().where(keep).toList();
        final nUnread = all.where(unread).length;
        final nUrgent = all.where((a) => a['urgent'] == true).length;
        return ModulePage(
            module: EhModule.infection,
            back: false,
            live: live,
            icon: Icons.notifications_active_rounded,
            title: AppLocalizations.of(context).navAlerts,
            gradient: const LinearGradient(colors: [Color(0xFFBE123C), EhColors.rose, EhColors.amber]),
            onRefresh: () async => reload(),
            stats: [
              HeroStat(context.n(nUnread), context.tr('unread', 'না-পড়া', 'अनपढ़'), icon: Icons.mark_email_unread_rounded),
              HeroStat(context.n(nUrgent), context.tr('urgent', 'জরুরি', 'ज़रूरी'), icon: Icons.priority_high_rounded)
            ],
            actions: [
              HeroAction(Icons.done_all_rounded, tooltip: 'Mark all as read', onTap: () async {
                setState(() => allRead = true);
                final ok = await widget.repo.readAll();
                if (context.mounted) actionResult(context, ok, context.tr('All marked as read', 'সব পড়া হয়েছে', 'सब पढ़ा गया'));
              })
            ],
            children: [
              FilterChips(color: EhColors.rose, selected: filter, onSelected: (i) => setState(() => filter = i), options: [
                context.tr('All', 'সব', 'सभी'),
                '${context.tr('Unread', 'না-পড়া', 'अनपढ़')} ${context.n(nUnread)}',
                '${context.tr('Urgent', 'জরুরি', 'ज़रूरी')} ${context.n(nUrgent)}'
              ]),
              if (today.isNotEmpty) SectionTitle(context.tr('Today', 'আজ', 'आज'), icon: Icons.today_rounded),
              for (final a in today) _alertRow(context, a, unread(a)),
              if (earlier.isNotEmpty) SectionTitle(context.tr('Earlier', 'আগে', 'पहले'), icon: Icons.history_rounded),
              for (final a in earlier) _alertRow(context, a, unread(a)),
              if (today.isEmpty && earlier.isEmpty)
                EmptyState(icon: Icons.notifications_off_rounded, color: EhColors.rose, title: context.tr('No alerts', 'কোনো সতর্কতা নেই', 'कोई अलर्ट नहीं'))
            ]);
      });

  Widget _alertRow(BuildContext context, Json a, bool unread) {
    final m = moduleOf(a['module'] as String?);
    return EhCard(
        strip: a['urgent'] == true ? EhColors.critical : null,
        color: unread ? const Color(0xFFFFF7F8) : Colors.white,
        onTap: () {
          setState(() => readIds.add('${a['id']}'));
          widget.repo.readAlert('${a['id']}');
          if (a['module'] == 'aftercare') context.push('/aftercare/callbacks/rahim');
        },
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          IconTile(m.icon, color: m.color, size: 44),
          const SizedBox(width: 12),
          Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Wrap(spacing: 6, runSpacing: 4, children: [
              if (a['urgent'] == true) const StatusChip('Urgent', tone: Tone.critical),
              if (unread) const StatusChip('Unread', tone: Tone.info, icon: Icons.fiber_manual_record_rounded)
            ]),
            if (a['urgent'] == true || unread) const SizedBox(height: 4),
            Text('${a['title']}', style: TextStyle(fontSize: 16, fontWeight: unread ? FontWeight.w800 : FontWeight.w600, color: EhColors.midnight)),
            Text('${a['body']}', style: const TextStyle(fontSize: 14, color: EhColors.text2))
          ])),
          Text(context.n('${a['time']}'), style: const TextStyle(fontSize: 13, color: EhColors.text3, fontWeight: FontWeight.w600))
        ]));
  }
}

/// Me: profile, settings, outbox, screen gallery, sign out.
class MeScreen extends StatelessWidget {
  const MeScreen({super.key, this.standalone = false});
  final bool standalone;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final u = appState.user!;
    return ModulePage(
        module: EhModule.scribe,
        back: standalone,
        icon: Icons.person_rounded,
        title: u.name,
        subtitle: u.isStaff
            ? '${u.roleTitle} · ${u.org}'
            : (u.isFamily ? context.tr('Family member', 'পরিবারের সদস্য', 'परिवार') : context.tr('Patient', 'রোগী', 'मरीज़')),
        showLang: !u.isStaff,
        gradient: const LinearGradient(colors: [Color(0xFF0F766E), EhColors.teal, EhColors.sky]),
        heroBottom: Row(children: [
          InitialsAvatar(u.initials, color: EhColors.cobalt, size: 52),
          const SizedBox(width: 10),
          StatusChip(appState.offlineSession ? context.tr('Offline demo', 'অফলাইন ডেমো', 'ऑफ़लाइन डेमो') : context.tr('Signed in', 'ঢুকেছেন', 'साइन इन'),
              tone: appState.offlineSession ? Tone.watch : Tone.good)
        ]),
        children: [
          GridView.count(
              crossAxisCount: 2,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              mainAxisSpacing: 12,
              crossAxisSpacing: 12,
              childAspectRatio: 1.3,
              children: [
                BigTile(icon: Icons.settings_rounded, label: t.settings, color: EhColors.cobalt, onTap: () => context.push('/me/settings')),
                BigTile(
                    icon: Icons.apps_rounded,
                    label: context.tr('All screens', 'সব স্ক্রিন', 'सभी स्क्रीन'),
                    color: EhColors.violet,
                    onTap: () => context.push('/gallery')),
                if (!u.isStaff)
                  BigTile(
                      icon: Icons.family_restroom_rounded,
                      label: context.tr('Family', 'পরিবার', 'परिवार'),
                      color: EhColors.pink,
                      onTap: () => context.push('/family')),
                if (!u.isStaff)
                  BigTile(
                      icon: Icons.mark_chat_unread_rounded,
                      label: context.tr('Check-in', 'খোঁজখবর', 'हालचाल'),
                      color: EhColors.amber,
                      onTap: () => context.push('/patient/checkin/call-1/question/1')),
                if (u.isStaff) BigTile(icon: Icons.grid_view_rounded, label: t.navTasks, color: EhColors.amber, onTap: () => context.go('/staff/work')),
                if (u.isStaff) BigTile(icon: Icons.notifications_rounded, label: t.navAlerts, color: EhColors.rose, onTap: () => context.go('/staff/alerts'))
              ]),
          const OutboxCard(),
          OutlinedButton.icon(
              style: OutlinedButton.styleFrom(foregroundColor: EhColors.critical),
              onPressed: () async {
                await appState.signOut();
                if (context.mounted) context.go('/welcome');
              },
              icon: const Icon(Icons.logout_rounded),
              label: Text(t.signOut))
        ]);
  }
}
