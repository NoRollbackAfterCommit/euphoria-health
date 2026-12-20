import 'dart:math' as math;

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../data/repositories/repository.dart';
import '../../../data/services/locator.dart';
import '../i18n.dart';
import '../theme/app_theme.dart';

// ---------------------------------------------------------------------------
// Status words. Colour never stands alone: every chip carries a word.
// ---------------------------------------------------------------------------

enum Tone {
  critical(EhColors.critical, EhColors.criticalTint, Icons.error_outline_rounded),
  watch(EhColors.watch, EhColors.watchTint, Icons.schedule_rounded),
  good(EhColors.good, EhColors.goodTint, Icons.check_circle_outline_rounded),
  info(EhColors.cobaltText, EhColors.cobaltTint, Icons.info_outline_rounded),
  neutral(EhColors.text2, Color(0xFFEFF1F4), Icons.circle_outlined);

  const Tone(this.fg, this.bg, this.icon);
  final Color fg, bg;
  final IconData icon;

  static Tone parse(String? s) => switch ((s ?? '').toLowerCase()) {
        'critical' || 'urgent' || 'red' || 'red_flag' || 'high' || 'failed' || 'missing' || 'missed' || 'review_required' || 'error' => Tone.critical,
        'watch' || 'amber' || 'unclear' || 'warning' || 'medium' || 'check' || 'retake' || 'due' || 'pending' || 'needs_check' => Tone.watch,
        'good' || 'ok' || 'green' || 'normal' || 'done' || 'passed' || 'taken' || 'ready' || 'signed' || 'in' || 'matched' => Tone.good,
        'info' || 'new' || 'draft' => Tone.info,
        _ => Tone.neutral,
      };
}

class StatusChip extends StatelessWidget {
  const StatusChip(this.label, {super.key, this.tone = Tone.neutral, this.icon, this.big = false});
  final String label;
  final Tone tone;
  final IconData? icon;
  final bool big;

  @override
  Widget build(BuildContext context) => Container(
        padding: EdgeInsets.symmetric(horizontal: big ? 12 : 8, vertical: big ? 6 : 3),
        decoration: BoxDecoration(
          color: tone.bg,
          borderRadius: BorderRadius.circular(6),
          border: Border.all(color: tone.fg.withValues(alpha: 0.18)),
        ),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          Icon(icon ?? tone.icon, size: big ? 17 : 14, color: tone.fg),
          const SizedBox(width: 5),
          Flexible(
            child: Text(label,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(color: tone.fg, fontWeight: FontWeight.w600, fontSize: big ? 14.5 : 12.5, height: 1.25)),
          ),
        ]),
      );
}

/// A quiet label chip that names something (module, document type, etc.).
/// The colour only tints the icon; the text stays neutral.
class ColorChip extends StatelessWidget {
  const ColorChip(this.label, {super.key, required this.color, this.icon});
  final String label;
  final Color color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
        decoration: BoxDecoration(
            color: EhColors.surface2, borderRadius: BorderRadius.circular(6), border: Border.all(color: EhColors.line)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          if (icon != null) ...[Icon(icon, size: 14, color: color), const SizedBox(width: 5)],
          Flexible(
              child: Text(label,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(color: EhColors.text2, fontWeight: FontWeight.w600, fontSize: 12.5, height: 1.25))),
        ]),
      );
}

/// "Runs on this phone": the on-device model is visible to the person.
class LocalAIBadge extends StatelessWidget {
  const LocalAIBadge({super.key, this.text, this.dark = false});
  final String? text;
  final bool dark;

  @override
  Widget build(BuildContext context) {
    final fg = dark ? Colors.white.withValues(alpha: 0.9) : EhColors.text2;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: dark ? Colors.black.withValues(alpha: 0.35) : Colors.white,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: dark ? Colors.white.withValues(alpha: 0.25) : EhColors.line),
      ),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(Icons.lock_outline_rounded, size: 15, color: fg),
        const SizedBox(width: 6),
        Flexible(
          child: Text(text ?? context.tr('Runs on this phone', 'এই ফোনেই চলে', 'इसी फ़ोन पर चलता है'),
              style: TextStyle(fontWeight: FontWeight.w600, fontSize: 12.5, color: fg)),
        ),
      ]),
    );
  }
}

/// Where a fact came from (show the source).
class SourceChip extends StatelessWidget {
  const SourceChip(this.label, {super.key, this.icon = Icons.description_outlined, this.onTap});
  final String label;
  final IconData icon;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) => InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(6),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
          decoration: BoxDecoration(
              color: Colors.white, borderRadius: BorderRadius.circular(6), border: Border.all(color: EhColors.line)),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            Icon(icon, size: 14, color: EhColors.text3),
            const SizedBox(width: 4),
            Flexible(child: Text(label, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12.5, color: EhColors.text2, fontWeight: FontWeight.w600))),
          ]),
        ),
      );
}

/// Small dot showing whether a screen shows live server data or sample data.
/// [light] is for use on a dark background.
class DataSourceDot extends StatelessWidget {
  const DataSourceDot({super.key, required this.live, this.light = false});
  final bool live;
  final bool light;

  @override
  Widget build(BuildContext context) => Tooltip(
        message: live ? 'Live data from the hospital server' : 'Sample data bundled in the app',
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
          decoration: BoxDecoration(
              color: light ? Colors.white.withValues(alpha: 0.14) : EhColors.surface2,
              border: Border.all(color: light ? Colors.white.withValues(alpha: 0.25) : EhColors.line),
              borderRadius: BorderRadius.circular(999)),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            Container(
                width: 7,
                height: 7,
                decoration: BoxDecoration(shape: BoxShape.circle, color: live ? const Color(0xFF16A34A) : const Color(0xFFD08700))),
            const SizedBox(width: 5),
            Text(live ? context.tr('Live', 'লাইভ', 'लाइव') : context.tr('Sample', 'নমুনা', 'नमूना'),
                style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: light ? Colors.white : EhColors.text2)),
          ]),
        ),
      );
}

// ---------------------------------------------------------------------------
// Tiles, rings and cards
// ---------------------------------------------------------------------------

/// Icon on a light wash of its accent colour. No gradients, no shadows.
class IconTile extends StatelessWidget {
  const IconTile(this.icon, {super.key, required this.color, this.size = 48, this.soft = false});
  final IconData icon;
  final Color color;
  final double size;

  /// Lighter wash (used inside dense rows).
  final bool soft;

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(size * 0.25),
          color: Color.alphaBlend(color.withValues(alpha: soft ? 0.07 : 0.1), Colors.white),
        ),
        child: Icon(icon, size: size * 0.5, color: color),
      );
}

/// A tile for a grid of choices: white card, accent icon, clear label.
class BigTile extends StatelessWidget {
  const BigTile({super.key, required this.icon, required this.label, required this.color, this.onTap, this.badge, this.sub});
  final IconData icon;
  final String label;
  final String? sub;
  final Color color;
  final VoidCallback? onTap;
  final String? badge;

  @override
  Widget build(BuildContext context) => Material(
        color: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(EhSpace.radius), side: const BorderSide(color: EhColors.line)),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                IconTile(icon, color: color, size: 40),
                const Spacer(),
                if (badge != null)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                    decoration: BoxDecoration(color: EhColors.cobalt, borderRadius: BorderRadius.circular(999)),
                    child: Text(badge!, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 12)),
                  ),
              ]),
              const Spacer(),
              Text(label, maxLines: 2, overflow: TextOverflow.ellipsis, style: ehHeading(16)),
              if (sub != null)
                Text(sub!, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(color: EhColors.text3, fontSize: 13)),
            ]),
          ),
        ),
      );
}

class ProgressRing extends StatelessWidget {
  const ProgressRing({super.key, required this.value, required this.color, this.size = 72, this.stroke = 7, this.center, this.track});
  final double value;
  final Color color;
  final double size, stroke;
  final Widget? center;
  final Color? track;

  @override
  Widget build(BuildContext context) => SizedBox(
        width: size,
        height: size,
        child: CustomPaint(
          painter: _RingPainter(value.clamp(0, 1).toDouble(), color, stroke, track ?? const Color(0xFFE8EAEF)),
          child: Center(child: center),
        ),
      );
}

class _RingPainter extends CustomPainter {
  _RingPainter(this.v, this.color, this.stroke, this.track);
  final double v, stroke;
  final Color color, track;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Offset.zero & size;
    final r = rect.deflate(stroke / 2);
    final base = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke
      ..color = track;
    canvas.drawArc(r, 0, math.pi * 2, false, base);
    final fg = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke
      ..strokeCap = StrokeCap.butt
      ..color = color;
    canvas.drawArc(r, -math.pi / 2, math.pi * 2 * v, false, fg);
  }

  @override
  bool shouldRepaint(covariant _RingPainter old) => old.v != v || old.color != color;
}

/// White card with a hairline border, optionally tappable, with an optional
/// thin accent line on the left.
class EhCard extends StatelessWidget {
  const EhCard({super.key, required this.child, this.onTap, this.strip, this.padding = const EdgeInsets.all(16), this.color, this.border});
  final Widget child;
  final VoidCallback? onTap;
  final Color? strip;
  final EdgeInsets padding;
  final Color? color;
  final Color? border;

  @override
  Widget build(BuildContext context) => Material(
        color: color ?? Colors.white,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(EhSpace.radius),
          side: BorderSide(color: border ?? EhColors.line, width: border == null ? 1 : 1.5),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: strip == null
              ? Padding(padding: padding, child: child)
              : IntrinsicHeight(
                  child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Container(width: 3, color: strip),
                    Expanded(child: Padding(padding: padding, child: child)),
                  ]),
                ),
        ),
      );
}

class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key, this.icon, this.color, this.trailing});
  final String text;
  final IconData? icon;
  final Color? color;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 8),
        child: Row(children: [
          if (icon != null) ...[Icon(icon, size: 18, color: EhColors.text3), const SizedBox(width: 8)],
          Expanded(child: Text(text, style: ehHeading(17))),
          ?trailing,
        ]),
      );
}

/// One task in a queue: icon tile, title, one line, status chip, time, and an action.
class TaskCard extends StatelessWidget {
  const TaskCard({
    super.key,
    required this.color,
    required this.icon,
    required this.title,
    this.subtitle,
    this.chip,
    this.time,
    this.actionLabel,
    this.actionIcon,
    this.onTap,
    this.onAction,
    this.leading,
    this.overline,
  });
  final Color color;
  final IconData icon;
  final String title;
  final String? subtitle, time, actionLabel, overline;
  final IconData? actionIcon;
  final Widget? chip, leading;
  final VoidCallback? onTap, onAction;

  @override
  Widget build(BuildContext context) => EhCard(
        onTap: onTap,
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            leading ?? IconTile(icon, color: color, size: 44),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                if (chip != null || time != null)
                  Row(children: [
                    if (chip != null) Flexible(child: chip!),
                    const Spacer(),
                    if (time != null) ...[
                      const Icon(Icons.schedule_rounded, size: 14, color: EhColors.text3),
                      const SizedBox(width: 3),
                      Text(time!, style: const TextStyle(fontSize: 12.5, color: EhColors.text3, fontWeight: FontWeight.w600)),
                    ],
                  ]),
                if (chip != null || time != null) const SizedBox(height: 8),
                if (overline != null)
                  Text(overline!.toUpperCase(),
                      style: const TextStyle(fontSize: 11.5, color: EhColors.text3, fontWeight: FontWeight.w600, letterSpacing: 0.4)),
                Text(title, style: ehHeading(17)),
                if (subtitle != null) ...[
                  const SizedBox(height: 2),
                  Text(subtitle!, style: const TextStyle(fontSize: 14.5, color: EhColors.text2, height: 1.4)),
                ],
              ]),
            ),
          ]),
          if (actionLabel != null) ...[
            const SizedBox(height: 14),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: EhColors.cobaltTint,
                  foregroundColor: EhColors.cobaltText,
                  minimumSize: const Size.fromHeight(48),
                ),
                onPressed: onAction ?? onTap,
                icon: Icon(actionIcon ?? Icons.arrow_forward_rounded, size: 20),
                label: Text(actionLabel!),
              ),
            ),
          ],
        ]),
      );
}

/// Primary-action colour for a module-coloured button: always the brand
/// primary, except red stays red for emergency/destructive actions.
Color ehActionColor(Color c) => c == EhColors.critical ? EhColors.critical : EhColors.cobalt;

/// "A person decides": who is approving, and the main button.
class ApprovalBar extends StatelessWidget {
  const ApprovalBar({super.key, required this.who, required this.label, required this.onPressed, required this.color, this.icon, this.secondary, this.onSecondary});
  final String who, label;
  final String? secondary;
  final VoidCallback? onPressed, onSecondary;
  final Color color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) => Column(mainAxisSize: MainAxisSize.min, children: [
        Row(children: [
          const Icon(Icons.verified_user_outlined, size: 16, color: EhColors.text3),
          const SizedBox(width: 6),
          Expanded(child: Text(who, style: const TextStyle(fontSize: 13, color: EhColors.text2, fontWeight: FontWeight.w500))),
        ]),
        const SizedBox(height: 10),
        Row(children: [
          if (secondary != null) ...[
            Expanded(child: OutlinedButton(onPressed: onSecondary, child: Text(secondary!))),
            const SizedBox(width: 10),
          ],
          Expanded(
            flex: 2,
            child: FilledButton.icon(
              style: FilledButton.styleFrom(backgroundColor: ehActionColor(color)),
              onPressed: onPressed,
              icon: Icon(icon ?? Icons.check_rounded),
              label: Text(label),
            ),
          ),
        ]),
      ]);
}

/// Compact language switch (Bengali, English, Hindi). Always visible on patient screens.
/// [light] is for use on a dark background (camera screens).
class LangSwitch extends StatelessWidget {
  const LangSwitch({super.key, this.light = true});
  final bool light;

  @override
  Widget build(BuildContext context) {
    final cur = context.lang;
    Widget item(String code, String label) {
      final on = cur == code;
      return Semantics(
        selected: on,
        button: true,
        child: InkWell(
          borderRadius: BorderRadius.circular(6),
          onTap: () => appState.setLocale(code),
          child: Container(
            constraints: const BoxConstraints(minWidth: 40, minHeight: 34),
            alignment: Alignment.center,
            padding: const EdgeInsets.symmetric(horizontal: 8),
            decoration: BoxDecoration(
              color: on ? (light ? Colors.white : EhColors.midnight) : Colors.transparent,
              borderRadius: BorderRadius.circular(6),
            ),
            child: Text(label,
                style: TextStyle(
                    fontWeight: on ? FontWeight.w700 : FontWeight.w500,
                    fontSize: 13.5,
                    color: on ? (light ? EhColors.midnight : Colors.white) : (light ? Colors.white : EhColors.text2))),
          ),
        ),
      );
    }

    return Semantics(
      label: 'Language',
      child: Container(
        padding: const EdgeInsets.all(3),
        decoration: BoxDecoration(
          color: light ? Colors.white.withValues(alpha: 0.14) : Colors.white,
          borderRadius: BorderRadius.circular(9),
          border: Border.all(color: light ? Colors.white.withValues(alpha: 0.25) : EhColors.line),
        ),
        child: Row(mainAxisSize: MainAxisSize.min, children: [item('bn', 'বাং'), item('en', 'EN'), item('hi', 'हि')]),
      ),
    );
  }
}

class HeroStat {
  const HeroStat(this.value, this.label, {this.icon});
  final String value, label;
  final IconData? icon;
}

/// Page header: white surface, module mark, title, and key figures (work first).
class ModuleHero extends StatelessWidget {
  const ModuleHero({
    super.key,
    required this.module,
    required this.title,
    this.subtitle,
    this.stats = const [],
    this.back = false,
    this.actions = const [],
    this.showLang = false,
    this.live,
    this.icon,
    this.bottom,
  });
  final EhModule module;
  final String title;
  final String? subtitle;
  final List<HeroStat> stats;
  final bool back;
  final List<Widget> actions;
  final bool showLang;
  final bool? live;
  final IconData? icon;
  final Widget? bottom;

  @override
  Widget build(BuildContext context) {
    final top = MediaQuery.paddingOf(context).top;
    return Container(
      decoration: const BoxDecoration(color: Colors.white, border: Border(bottom: BorderSide(color: EhColors.line))),
      padding: EdgeInsets.fromLTRB(16, top + 8, 16, 18),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          if (back)
            _roundButton(context, Icons.arrow_back_rounded, () => context.canPop() ? context.pop() : null, 'Back')
          else
            IconTile(icon ?? module.icon, color: module.color, size: 40),
          const SizedBox(width: 10),
          if (live != null) DataSourceDot(live: live!),
          const Spacer(),
          if (showLang) const LangSwitch(light: false),
          ...actions,
        ]),
        const SizedBox(height: 16),
        Text(title, style: ehHeading(24)),
        if (subtitle != null) ...[
          const SizedBox(height: 4),
          Text(subtitle!, style: const TextStyle(color: EhColors.text2, fontSize: 15, height: 1.4)),
        ],
        if (stats.isNotEmpty) ...[
          const SizedBox(height: 14),
          Wrap(spacing: 8, runSpacing: 8, children: [for (final s in stats) _StatPill(s, module.color)]),
        ],
        if (bottom != null) ...[const SizedBox(height: 14), bottom!],
      ]),
    );
  }
}

Widget _roundButton(BuildContext context, IconData icon, VoidCallback? onTap, String tip) => Tooltip(
      message: tip,
      child: Material(
        color: Colors.white,
        shape: const CircleBorder(side: BorderSide(color: EhColors.line)),
        child: InkWell(
          customBorder: const CircleBorder(),
          onTap: onTap,
          child: SizedBox(width: 44, height: 44, child: Icon(icon, color: EhColors.midnight, size: 22)),
        ),
      ),
    );

/// Round icon button for page headers.
class HeroAction extends StatelessWidget {
  const HeroAction(this.icon, {super.key, required this.onTap, this.tooltip = '', this.badge = false});
  final IconData icon;
  final VoidCallback onTap;
  final String tooltip;
  final bool badge;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(left: 8),
        child: Badge(isLabelVisible: badge, smallSize: 9, backgroundColor: EhColors.critical, child: _roundButton(context, icon, onTap, tooltip)),
      );
}

class _StatPill extends StatelessWidget {
  const _StatPill(this.s, this.accent);
  final HeroStat s;
  final Color accent;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
            color: EhColors.surface2, border: Border.all(color: EhColors.line), borderRadius: BorderRadius.circular(EhSpace.radiusSmall)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          if (s.icon != null) ...[Icon(s.icon, color: accent, size: 17), const SizedBox(width: 6)],
          Text(s.value, style: ehHeading(17, weight: FontWeight.w700)),
          const SizedBox(width: 6),
          Text(s.label, style: const TextStyle(color: EhColors.text2, fontSize: 13.5, fontWeight: FontWeight.w500)),
        ]),
      );
}

/// Standard page: header, then a padded list of cards, then an optional sticky action area.
class ModulePage extends StatelessWidget {
  const ModulePage({
    super.key,
    required this.module,
    required this.title,
    this.subtitle,
    this.stats = const [],
    this.back = true,
    this.actions = const [],
    this.showLang = false,
    this.live,
    this.children = const [],
    this.bottom,
    this.heroBottom,
    this.icon,
    this.onRefresh,
  });
  final EhModule module;
  final String title;
  final String? subtitle;
  final List<HeroStat> stats;
  final bool back;
  final List<Widget> actions;
  final bool showLang;
  final bool? live;
  final List<Widget> children;
  final Widget? bottom;
  final Widget? heroBottom;
  final IconData? icon;
  final Future<void> Function()? onRefresh;

  @override
  Widget build(BuildContext context) {
    Widget list = CustomScrollView(
      physics: const AlwaysScrollableScrollPhysics(),
      slivers: [
        SliverToBoxAdapter(
          child: ModuleHero(
            module: module,
            title: title,
            subtitle: subtitle,
            stats: stats,
            back: back,
            actions: actions,
            showLang: showLang,
            live: live,
            icon: icon,
            bottom: heroBottom,
          ),
        ),
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
          sliver: SliverList.separated(
            itemCount: children.length,
            itemBuilder: (_, i) => children[i],
            separatorBuilder: (_, _) => const SizedBox(height: 12),
          ),
        ),
      ],
    );
    if (onRefresh != null) list = RefreshIndicator(onRefresh: onRefresh!, child: list);
    return Scaffold(
      body: list,
      bottomNavigationBar: bottom == null
          ? null
          : Container(
              decoration: const BoxDecoration(color: Colors.white, border: Border(top: BorderSide(color: EhColors.line))),
              child: SafeArea(top: false, child: Padding(padding: const EdgeInsets.fromLTRB(16, 12, 16, 12), child: bottom)),
            ),
    );
  }
}

/// Loads data from a repository call and shows a spinner meanwhile.
class Loader<T> extends StatefulWidget {
  const Loader({super.key, required this.load, required this.builder});
  final Future<Loaded<T>> Function() load;
  final Widget Function(BuildContext context, T data, bool live, VoidCallback reload) builder;

  @override
  State<Loader<T>> createState() => _LoaderState<T>();
}

class _LoaderState<T> extends State<Loader<T>> {
  late Future<Loaded<T>> _f = widget.load();

  /// Pull-to-refresh and "try again": send what waits on the phone first, then read.
  void _reload() => setState(() => _f = _syncThenLoad());

  Future<Loaded<T>> _syncThenLoad() async {
    await syncService.sync(force: true);
    return widget.load();
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<Loaded<T>>(
        future: _f,
        builder: (context, snap) {
          if (!snap.hasData) {
            return const Scaffold(body: Center(child: SizedBox(width: 28, height: 28, child: CircularProgressIndicator(strokeWidth: 3))));
          }
          final page = widget.builder(context, snap.data!.data, snap.data!.live, _reload);
          return Stack(children: [
            page,
            Positioned(
              top: MediaQuery.paddingOf(context).top + 6,
              left: 0,
              right: 0,
              child: IgnorePointer(child: Center(child: OfflinePill(savedAt: snap.data!.savedAt))),
            ),
          ]);
        },
      );
}

/// Small pill at the top of a screen: "Saved copy 10:42" when the server could
/// not be reached, and "N waiting to send" while the outbox holds actions.
/// Shows nothing when everything is live and sent.
class OfflinePill extends StatelessWidget {
  const OfflinePill({super.key, this.savedAt});
  final DateTime? savedAt;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: appState.outbox,
        builder: (context, _) {
          final waiting = appState.outbox.items.length;
          final saved = savedAt;
          if (saved == null && waiting == 0) return const SizedBox.shrink();
          final parts = [
            if (saved != null)
              '${context.tr('Saved copy', 'সংরক্ষিত কপি', 'सहेजी कॉपी')} ${saved.hour.toString().padLeft(2, '0')}:${saved.minute.toString().padLeft(2, '0')}',
            if (waiting > 0) '${context.n(waiting)} ${context.tr('waiting to send', 'পাঠানোর অপেক্ষায়', 'भेजने बाकी')}',
          ];
          return Material(
            color: EhColors.midnight.withValues(alpha: 0.88),
            shape: const StadiumBorder(),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              child: Row(mainAxisSize: MainAxisSize.min, children: [
                Icon(saved != null ? Icons.cloud_off_rounded : Icons.cloud_upload_rounded, size: 14, color: Colors.white70),
                const SizedBox(width: 6),
                Text(parts.join(' · '), style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: Colors.white)),
              ]),
            ),
          );
        },
      );
}

/// Large red emergency call button, always in reach on patient screens.
class EmergencyButton extends StatelessWidget {
  const EmergencyButton({super.key, this.number = '[PHONE]', this.label});
  final String number;
  final String? label;

  @override
  Widget build(BuildContext context) => FilledButton.icon(
        style: FilledButton.styleFrom(
          backgroundColor: EhColors.critical,
          minimumSize: const Size.fromHeight(58),
          textStyle: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, fontFamily: 'Hind Siliguri'),
        ),
        onPressed: () => callNumber(context, number),
        icon: const Icon(Icons.emergency_rounded, size: 26),
        label: Text('${label ?? context.tr('Emergency call', 'জরুরি ফোন', 'आपात कॉल')}  $number'),
      );
}

/// A big round "listen" button for read-aloud.
class ListenButton extends StatefulWidget {
  const ListenButton({super.key, required this.color, this.label, this.duration = '1:24'});
  final Color color;
  final String? label;
  final String duration;

  @override
  State<ListenButton> createState() => _ListenButtonState();
}

class _ListenButtonState extends State<ListenButton> {
  bool playing = false;

  @override
  Widget build(BuildContext context) => Material(
        color: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(EhSpace.radius), side: const BorderSide(color: EhColors.line)),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => setState(() => playing = !playing),
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Row(children: [
              Container(
                width: 48,
                height: 48,
                decoration: const BoxDecoration(shape: BoxShape.circle, color: EhColors.cobalt),
                child: Icon(playing ? Icons.pause_rounded : Icons.play_arrow_rounded, color: Colors.white, size: 28),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(widget.label ?? context.tr('Listen', 'শুনুন', 'सुनें'), style: ehHeading(16)),
                  const SizedBox(height: 6),
                  Waveform(color: EhColors.lineStrong, active: playing, bars: 28, height: 18),
                ]),
              ),
              const SizedBox(width: 10),
              Text(context.n(widget.duration), style: const TextStyle(fontWeight: FontWeight.w600, color: EhColors.text2, fontFeatures: [FontFeature.tabularFigures()])),
            ]),
          ),
        ),
      );
}

/// Simple animated bar waveform.
class Waveform extends StatefulWidget {
  const Waveform({super.key, required this.color, this.active = true, this.bars = 32, this.height = 48});
  final Color color;
  final bool active;
  final int bars;
  final double height;

  @override
  State<Waveform> createState() => _WaveformState();
}

class _WaveformState extends State<Waveform> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400));

  @override
  void initState() {
    super.initState();
    if (widget.active) _c.repeat();
  }

  @override
  void didUpdateWidget(covariant Waveform old) {
    super.didUpdateWidget(old);
    if (widget.active && !_c.isAnimating) _c.repeat();
    if (!widget.active) _c.stop();
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => SizedBox(
        height: widget.height,
        child: AnimatedBuilder(
          animation: _c,
          builder: (_, _) => Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              for (var i = 0; i < widget.bars; i++)
                Expanded(
                  child: Container(
                    margin: const EdgeInsets.symmetric(horizontal: 1.5),
                    height: widget.height *
                        (0.2 + 0.8 * (0.5 + 0.5 * math.sin(i * 0.9 + _c.value * math.pi * 2 * (widget.active ? 1 : 0))).abs() * (0.4 + 0.6 * ((i * 37) % 11) / 10)),
                    decoration: BoxDecoration(color: widget.color, borderRadius: BorderRadius.circular(1.5)),
                  ),
                ),
            ],
          ),
        ),
      );
}

/// A row with a coloured icon, a label and a value.
class FactRow extends StatelessWidget {
  const FactRow({super.key, required this.icon, required this.label, required this.value, this.color = EhColors.cobalt, this.source});
  final IconData icon;
  final String label, value;
  final Color color;
  final String? source;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          IconTile(icon, color: color, size: 36, soft: true),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(label, style: const TextStyle(fontSize: 13, color: EhColors.text3, fontWeight: FontWeight.w600)),
              Text(value, style: const TextStyle(fontSize: 15.5, color: EhColors.midnight, fontWeight: FontWeight.w600)),
              if (source != null) ...[const SizedBox(height: 4), SourceChip(source!)],
            ]),
          ),
        ]),
      );
}

/// Choice chips row used for filters. Large touch targets.
class FilterChips extends StatelessWidget {
  const FilterChips({super.key, required this.options, required this.selected, required this.onSelected, this.color = EhColors.cobalt});
  final List<String> options;
  final int selected;
  final ValueChanged<int> onSelected;
  final Color color;

  @override
  Widget build(BuildContext context) => SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(children: [
          for (var i = 0; i < options.length; i++)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: ChoiceChip(
                label: Text(options[i]),
                selected: i == selected,
                showCheckmark: false,
                onSelected: (_) => onSelected(i),
                selectedColor: EhColors.midnight,
                backgroundColor: Colors.white,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(999)),
                labelStyle: TextStyle(
                    color: i == selected ? Colors.white : EhColors.text2, fontWeight: i == selected ? FontWeight.w600 : FontWeight.w500, fontSize: 14.5),
                side: BorderSide(color: i == selected ? EhColors.midnight : EhColors.lineStrong),
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
              ),
            ),
        ]),
      );
}

/// Segmented two-way tab ("To call 7 / Done today 3") on a white card.
class SegmentTabs extends StatelessWidget {
  const SegmentTabs({super.key, required this.labels, required this.selected, required this.onChanged, required this.color, this.onLight = false});
  final List<String> labels;

  /// Use on a white surface (sheets, cards) instead of a coloured hero.
  final bool onLight;
  final int selected;
  final ValueChanged<int> onChanged;
  final Color color;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(3),
        decoration: BoxDecoration(color: const Color(0xFFEEF0F3), borderRadius: BorderRadius.circular(10)),
        child: Row(children: [
          for (var i = 0; i < labels.length; i++)
            Expanded(
              child: Semantics(
                selected: i == selected,
                button: true,
                child: InkWell(
                  borderRadius: BorderRadius.circular(8),
                  onTap: () => onChanged(i),
                  child: Container(
                    height: 44,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: i == selected ? Colors.white : Colors.transparent,
                      borderRadius: BorderRadius.circular(8),
                      border: i == selected ? Border.all(color: EhColors.line) : null,
                      boxShadow: i == selected ? const [BoxShadow(color: Color(0x140E1633), blurRadius: 2, offset: Offset(0, 1))] : null,
                    ),
                    child: Text(labels[i],
                        style: TextStyle(
                          fontWeight: i == selected ? FontWeight.w700 : FontWeight.w500,
                          fontSize: 15,
                          color: i == selected ? EhColors.midnight : EhColors.text2,
                        )),
                  ),
                ),
              ),
            ),
        ]),
      );
}

/// Calm empty state with a big icon.
class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.icon, required this.title, required this.color, this.body});
  final IconData icon;
  final String title;
  final String? body;
  final Color color;

  @override
  Widget build(BuildContext context) => EhCard(
        padding: const EdgeInsets.fromLTRB(20, 28, 20, 24),
        child: Column(children: [
          Container(
            width: 72,
            height: 72,
            decoration: BoxDecoration(shape: BoxShape.circle, color: EhColors.mist, border: Border.all(color: EhColors.line)),
            child: Icon(icon, size: 34, color: color),
          ),
          const SizedBox(height: 16),
          Text(title, textAlign: TextAlign.center, style: ehHeading(19)),
          if (body != null) ...[
            const SizedBox(height: 6),
            Text(body!, textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodyMedium),
          ],
        ]),
      );
}

/// Numbered step (1, 2, 3) with a coloured circle.
class StepRow extends StatelessWidget {
  const StepRow({super.key, required this.n, required this.text, required this.color, this.icon});
  final int n;
  final String text;
  final Color color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 7),
        child: Row(children: [
          Container(
            width: 36,
            height: 36,
            alignment: Alignment.center,
            decoration: BoxDecoration(shape: BoxShape.circle, color: Colors.white, border: Border.all(color: EhColors.lineStrong)),
            child: Text(context.n(n), style: ehHeading(16, weight: FontWeight.w700)),
          ),
          const SizedBox(width: 12),
          Expanded(child: Text(text, style: const TextStyle(fontSize: 16, color: EhColors.midnight, height: 1.35, fontWeight: FontWeight.w500))),
          if (icon != null) Icon(icon, color: color, size: 24),
        ]),
      );
}

/// Timeline entry.
class TimelineRow extends StatelessWidget {
  const TimelineRow({super.key, required this.time, required this.title, this.sub, this.color = EhColors.cobalt, this.icon = Icons.circle, this.last = false, this.tone});
  final String time, title;
  final String? sub;
  final Color color;
  final IconData icon;
  final bool last;
  final Tone? tone;

  @override
  Widget build(BuildContext context) => IntrinsicHeight(
        child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          SizedBox(
            width: 56,
            child: Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Text(time, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: EhColors.text2)),
            ),
          ),
          Column(children: [
            Container(
              width: 28,
              height: 28,
              decoration: BoxDecoration(shape: BoxShape.circle, color: Colors.white, border: Border.all(color: tone?.fg.withValues(alpha: 0.5) ?? EhColors.lineStrong)),
              child: Icon(icon, size: 15, color: tone?.fg ?? color),
            ),
            if (!last) Expanded(child: Container(width: 1.5, color: EhColors.line)),
          ]),
          const SizedBox(width: 10),
          Expanded(
            child: Padding(
              padding: const EdgeInsets.only(bottom: 16, top: 4),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(title, style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w600, color: EhColors.midnight)),
                if (sub != null) Text(sub!, style: const TextStyle(fontSize: 13.5, color: EhColors.text2)),
              ]),
            ),
          ),
        ]),
      );
}

/// Avatar with initials on a module colour.
class InitialsAvatar extends StatelessWidget {
  const InitialsAvatar(this.text, {super.key, required this.color, this.size = 44});
  final String text;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          color: Color.alphaBlend(color.withValues(alpha: 0.1), Colors.white),
          border: Border.all(color: color.withValues(alpha: 0.25)),
        ),
        child: Text(text, style: ehHeading(size * 0.38, color: Color.lerp(color, EhColors.midnight, 0.35)!, weight: FontWeight.w700)),
      );
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

Future<void> callNumber(BuildContext context, String number) async {
  final digits = number.replaceAll(RegExp(r'[^0-9+]'), '');
  final messenger = ScaffoldMessenger.maybeOf(context);
  final label = context.tr('Calling', 'ফোন করা হচ্ছে', 'कॉल हो रहा है');
  var ok = false;
  if (digits.isNotEmpty) {
    try {
      ok = await launchUrl(Uri(scheme: 'tel', path: digits));
    } catch (_) {}
  }
  if (!ok) messenger?.showSnackBar(SnackBar(content: Text('$label $number')));
}

void toast(BuildContext context, String msg, {IconData icon = Icons.check_circle_rounded, Color color = EhColors.good}) {
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(
    behavior: SnackBarBehavior.floating,
    content: Row(children: [Icon(icon, color: color == EhColors.good ? const Color(0xFF86EFAC) : Colors.white70), const SizedBox(width: 10), Expanded(child: Text(msg))]),
  ));
}

/// After an action: say whether it reached the server or waits on the phone.
void actionResult(BuildContext context, bool sent, String done) {
  if (sent) {
    toast(context, done);
  } else {
    toast(context, '$done · ${context.tr('Saved on this phone, sends when online', 'ফোনে রাখা আছে, নেট এলে যাবে', 'फ़ोन में सेव, नेट आने पर जाएगा')}',
        icon: Icons.cloud_upload_rounded, color: EhColors.aqua);
  }
}

Future<T?> showEhSheet<T>(BuildContext context, Widget child) => showModalBottomSheet<T>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (ctx) => Padding(
        padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(ctx).bottom),
        child: child,
      ),
    );

/// The Euphoria Health mark: a navy square with the brand symbol.
class AppMark extends StatelessWidget {
  const AppMark({super.key, this.size = 44, this.withName = false});
  final double size;
  final bool withName;

  @override
  Widget build(BuildContext context) {
    final mark = Container(
      width: size,
      height: size,
      decoration: BoxDecoration(color: EhColors.midnight, borderRadius: BorderRadius.circular(size * 0.26)),
      child: Icon(Icons.spa_rounded, color: Colors.white, size: size * 0.56),
    );
    if (!withName) return mark;
    return Row(mainAxisSize: MainAxisSize.min, children: [mark, const SizedBox(width: 10), Text('Euphoria Health', style: ehHeading(17, weight: FontWeight.w700))]);
  }
}

// ---------------------------------------------------------------------------
// Pain scale (0–10). Muted severity bands from the status palette: 0–3 calm
// (good), 4–6 moderate (watch), 7–10 severe (critical). Colour is never the
// only cue: each box carries its number, and the chosen score is repeated
// with its band word underneath.
// ---------------------------------------------------------------------------

Tone painTone(int score) => score <= 3 ? Tone.good : (score <= 6 ? Tone.watch : Tone.critical);

String painWord(BuildContext c, int score) => score == 0
    ? c.tr('No pain', 'ব্যথা নেই', 'दर्द नहीं')
    : score <= 3
        ? c.tr('Mild', 'হালকা', 'हल्का')
        : score <= 6
            ? c.tr('Moderate', 'মাঝারি', 'मध्यम')
            : c.tr('Severe', 'তীব্র', 'तेज़');

class PainScale extends StatelessWidget {
  const PainScale({super.key, required this.value, required this.onChanged});
  final int? value;
  final ValueChanged<int> onChanged;

  static Key boxKey(int i) => ValueKey('pain-$i');

  @override
  Widget build(BuildContext context) {
    final sel = value;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Wrap(spacing: 6, runSpacing: 6, children: [
        for (var i = 0; i <= 10; i++)
          Builder(builder: (context) {
            final t = painTone(i), on = sel == i;
            return Semantics(
              button: true,
              selected: on,
              label: '${context.n(i)}, ${painWord(context, i)}',
              excludeSemantics: true,
              child: InkWell(
                key: boxKey(i),
                borderRadius: BorderRadius.circular(10),
                onTap: () => onChanged(i),
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 150),
                  width: 48,
                  height: 48,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(
                    // Unselected: the band's pale tint with its dark ink (AA ≥ 4.5:1).
                    // Selected: solid band colour, white number, dark outline ring.
                    color: on ? t.fg : t.bg,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: on ? EhColors.midnight : t.fg.withValues(alpha: 0.28), width: on ? 2.5 : 1),
                    boxShadow: on ? [BoxShadow(color: t.fg.withValues(alpha: 0.25), blurRadius: 6, offset: const Offset(0, 2))] : null,
                  ),
                  child: Text(context.n(i), style: ehHeading(18, color: on ? Colors.white : t.fg, weight: on ? FontWeight.w700 : FontWeight.w600)),
                ),
              ),
            );
          }),
      ]),
      const SizedBox(height: 8),
      Row(children: [
        Text(context.tr('0 no pain', '০ মানে ব্যথা নেই', '0 मतलब दर्द नहीं'), style: const TextStyle(color: EhColors.text3, fontSize: 13)),
        const Spacer(),
        Text(context.tr('10 very bad', '১০ মানে খুব বেশি', '10 मतलब बहुत ज़्यादा'), style: const TextStyle(color: EhColors.text3, fontSize: 13)),
      ]),
      if (sel != null) ...[
        const SizedBox(height: 10),
        StatusChip('${context.tr('Your answer', 'আপনার উত্তর', 'आपका जवाब')}: ${context.n(sel)} · ${painWord(context, sel)}',
            tone: painTone(sel), big: true),
      ],
    ]);
  }
}
