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
  critical(EhColors.critical, EhColors.criticalTint, Icons.error_rounded),
  watch(EhColors.watch, EhColors.watchTint, Icons.visibility_rounded),
  good(EhColors.good, EhColors.goodTint, Icons.check_circle_rounded),
  info(EhColors.cobaltText, EhColors.cobaltTint, Icons.info_rounded),
  neutral(EhColors.text2, Color(0xFFEDEFF5), Icons.circle_outlined);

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
        padding: EdgeInsets.symmetric(horizontal: big ? 14 : 10, vertical: big ? 7 : 4),
        decoration: BoxDecoration(color: tone.bg, borderRadius: BorderRadius.circular(999)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          Icon(icon ?? tone.icon, size: big ? 18 : 15, color: tone.fg),
          const SizedBox(width: 5),
          Flexible(
            child: Text(label,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(color: tone.fg, fontWeight: FontWeight.w700, fontSize: big ? 15 : 13, height: 1.2)),
          ),
        ]),
      );
}

/// A coloured chip that names something (module, document type, etc.).
class ColorChip extends StatelessWidget {
  const ColorChip(this.label, {super.key, required this.color, this.icon});
  final String label;
  final Color color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(color: color.withValues(alpha: 0.13), borderRadius: BorderRadius.circular(999)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          if (icon != null) ...[Icon(icon, size: 15, color: Color.lerp(color, Colors.black, 0.35)), const SizedBox(width: 5)],
          Text(label, style: TextStyle(color: Color.lerp(color, Colors.black, 0.4), fontWeight: FontWeight.w700, fontSize: 13)),
        ]),
      );
}

/// "Runs on this phone": the on-device model is visible to the person.
class LocalAIBadge extends StatelessWidget {
  const LocalAIBadge({super.key, this.text, this.dark = false});
  final String? text;
  final bool dark;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
          color: dark ? EhColors.aqua.withValues(alpha: 0.16) : const Color(0xFFE0F7FA),
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: EhColors.aqua.withValues(alpha: 0.5)),
        ),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          Icon(Icons.phone_android_rounded, size: 17, color: dark ? EhColors.aqua : const Color(0xFF00707E)),
          const SizedBox(width: 6),
          Flexible(
            child: Text(text ?? context.tr('Runs on this phone', 'এই ফোনেই চলে', 'इसी फ़ोन पर चलता है'),
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5, color: dark ? EhColors.aqua : const Color(0xFF00707E))),
          ),
        ]),
      );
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
        borderRadius: BorderRadius.circular(8),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
          decoration: BoxDecoration(
              color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: EhColors.lineStrong)),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            Icon(icon, size: 14, color: EhColors.text2),
            const SizedBox(width: 4),
            Flexible(child: Text(label, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12.5, color: EhColors.text2, fontWeight: FontWeight.w600))),
          ]),
        ),
      );
}

/// Small dot showing whether a screen shows live server data or sample data.
class DataSourceDot extends StatelessWidget {
  const DataSourceDot({super.key, required this.live, this.light = true});
  final bool live;
  final bool light;

  @override
  Widget build(BuildContext context) => Tooltip(
        message: live ? 'Live data from the hospital server' : 'Sample data bundled in the app',
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
          decoration: BoxDecoration(
              color: light ? Colors.white.withValues(alpha: 0.18) : EhColors.mist, borderRadius: BorderRadius.circular(999)),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            Container(width: 7, height: 7, decoration: BoxDecoration(shape: BoxShape.circle, color: live ? const Color(0xFF4ADE80) : const Color(0xFFFCD34D))),
            const SizedBox(width: 5),
            Text(live ? context.tr('Live', 'লাইভ', 'लाइव') : context.tr('Sample', 'নমুনা', 'नमूना'),
                style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: light ? Colors.white : EhColors.text2)),
          ]),
        ),
      );
}

// ---------------------------------------------------------------------------
// Tiles, rings and cards
// ---------------------------------------------------------------------------

class IconTile extends StatelessWidget {
  const IconTile(this.icon, {super.key, required this.color, this.size = 48, this.soft = false});
  final IconData icon;
  final Color color;
  final double size;
  final bool soft;

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(size * 0.3),
          color: soft ? color.withValues(alpha: 0.14) : null,
          gradient: soft
              ? null
              : LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [Color.lerp(color, Colors.white, 0.15)!, Color.lerp(color, Colors.black, 0.15)!]),
          boxShadow: soft ? null : [BoxShadow(color: color.withValues(alpha: 0.28), blurRadius: 10, offset: const Offset(0, 4))],
        ),
        child: Icon(icon, size: size * 0.52, color: soft ? Color.lerp(color, Colors.black, 0.25) : Colors.white),
      );
}

/// A big colourful tile for a grid of choices.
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
        color: Colors.transparent,
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(22),
          child: Ink(
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(22),
              gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [Color.lerp(color, Colors.white, 0.1)!, Color.lerp(color, Colors.black, 0.18)!]),
              boxShadow: [BoxShadow(color: color.withValues(alpha: 0.3), blurRadius: 14, offset: const Offset(0, 6))],
            ),
            child: Stack(children: [
              Positioned(
                right: -18,
                bottom: -18,
                child: Icon(icon, size: 96, color: Colors.white.withValues(alpha: 0.13)),
              ),
              Padding(
                padding: const EdgeInsets.all(14),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Container(
                      padding: const EdgeInsets.all(9),
                      decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.22), borderRadius: BorderRadius.circular(14)),
                      child: Icon(icon, color: Colors.white, size: 28),
                    ),
                    const Spacer(),
                    if (badge != null)
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
                        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(999)),
                        child: Text(badge!, style: TextStyle(color: Color.lerp(color, Colors.black, 0.35), fontWeight: FontWeight.w800, fontSize: 13)),
                      ),
                  ]),
                  const Spacer(),
                  Text(label, maxLines: 2, overflow: TextOverflow.ellipsis, style: ehHeading(17, color: Colors.white)),
                  if (sub != null)
                    Text(sub!, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(color: Colors.white.withValues(alpha: 0.88), fontSize: 13)),
                ]),
              ),
            ]),
          ),
        ),
      );
}

class ProgressRing extends StatelessWidget {
  const ProgressRing({super.key, required this.value, required this.color, this.size = 72, this.stroke = 9, this.center, this.track});
  final double value;
  final Color color;
  final double size, stroke;
  final Widget? center;
  final Color? track;

  @override
  Widget build(BuildContext context) => SizedBox(
        width: size,
        height: size,
        child: TweenAnimationBuilder<double>(
          tween: Tween(begin: 0, end: value.clamp(0, 1)),
          duration: const Duration(milliseconds: 700),
          curve: Curves.easeOutCubic,
          builder: (_, v, _) => CustomPaint(
            painter: _RingPainter(v, color, stroke, track ?? color.withValues(alpha: 0.15)),
            child: Center(child: center),
          ),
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
      ..strokeCap = StrokeCap.round
      ..color = color;
    canvas.drawArc(r, -math.pi / 2, math.pi * 2 * v, false, fg);
  }

  @override
  bool shouldRepaint(covariant _RingPainter old) => old.v != v || old.color != color;
}

/// White rounded card, optionally tappable, with an optional colour strip on the left.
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
        borderRadius: BorderRadius.circular(20),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Container(
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(20),
              border: Border.all(color: border ?? EhColors.line, width: border == null ? 1 : 1.6),
            ),
            child: IntrinsicHeight(
              child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                if (strip != null) Container(width: 6, color: strip),
                Expanded(child: Padding(padding: padding, child: child)),
              ]),
            ),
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
        padding: const EdgeInsets.only(top: 6),
        child: Row(children: [
          if (icon != null) ...[Icon(icon, size: 20, color: color ?? EhColors.text2), const SizedBox(width: 8)],
          Expanded(child: Text(text, style: ehHeading(18))),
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
        strip: color,
        padding: const EdgeInsets.fromLTRB(14, 14, 14, 14),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            leading ?? IconTile(icon, color: color, size: 46),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                if (chip != null || time != null)
                  Row(children: [
                    if (chip != null) Flexible(child: chip!),
                    const Spacer(),
                    if (time != null) ...[
                      const Icon(Icons.schedule_rounded, size: 15, color: EhColors.text3),
                      const SizedBox(width: 3),
                      Text(time!, style: const TextStyle(fontSize: 13, color: EhColors.text3, fontWeight: FontWeight.w600)),
                    ],
                  ]),
                if (chip != null || time != null) const SizedBox(height: 6),
                if (overline != null) Text(overline!, style: const TextStyle(fontSize: 12.5, color: EhColors.text3, fontWeight: FontWeight.w600)),
                Text(title, style: ehHeading(17)),
                if (subtitle != null) ...[
                  const SizedBox(height: 2),
                  Text(subtitle!, style: const TextStyle(fontSize: 14.5, color: EhColors.text2, height: 1.35)),
                ],
              ]),
            ),
          ]),
          if (actionLabel != null) ...[
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                style: FilledButton.styleFrom(backgroundColor: color, minimumSize: const Size.fromHeight(46)),
                onPressed: onAction ?? onTap,
                icon: Icon(actionIcon ?? Icons.arrow_forward_rounded),
                label: Text(actionLabel!),
              ),
            ),
          ],
        ]),
      );
}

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
          const Icon(Icons.verified_user_rounded, size: 17, color: EhColors.text2),
          const SizedBox(width: 6),
          Expanded(child: Text(who, style: const TextStyle(fontSize: 13.5, color: EhColors.text2, fontWeight: FontWeight.w600))),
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
              style: FilledButton.styleFrom(backgroundColor: color),
              onPressed: onPressed,
              icon: Icon(icon ?? Icons.check_rounded),
              label: Text(label),
            ),
          ),
        ]),
      ]);
}

/// Compact language switch (Bengali, English, Hindi). Always visible on patient screens.
class LangSwitch extends StatelessWidget {
  const LangSwitch({super.key, this.light = true});
  final bool light;

  @override
  Widget build(BuildContext context) {
    final cur = context.lang;
    Widget item(String code, String label) {
      final on = cur == code;
      return InkWell(
        borderRadius: BorderRadius.circular(999),
        onTap: () => appState.setLocale(code),
        child: Container(
          constraints: const BoxConstraints(minWidth: 40, minHeight: 34),
          alignment: Alignment.center,
          padding: const EdgeInsets.symmetric(horizontal: 9),
          decoration: BoxDecoration(
            color: on ? (light ? Colors.white : EhColors.cobalt) : Colors.transparent,
            borderRadius: BorderRadius.circular(999),
          ),
          child: Text(label,
              style: TextStyle(
                  fontWeight: FontWeight.w700,
                  fontSize: 13.5,
                  color: on ? (light ? EhColors.midnight : Colors.white) : (light ? Colors.white : EhColors.text2))),
        ),
      );
    }

    return Semantics(
      label: 'Language',
      child: Container(
        padding: const EdgeInsets.all(3),
        decoration: BoxDecoration(
          color: light ? Colors.white.withValues(alpha: 0.2) : Colors.white,
          borderRadius: BorderRadius.circular(999),
          border: light ? null : Border.all(color: EhColors.line),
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

/// Gradient module header with stat pills (work first).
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
    this.color,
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
  final Gradient? color;

  @override
  Widget build(BuildContext context) {
    final top = MediaQuery.paddingOf(context).top;
    return Container(
      decoration: BoxDecoration(
        gradient: color ?? module.gradient,
        borderRadius: const BorderRadius.vertical(bottom: Radius.circular(28)),
      ),
      clipBehavior: Clip.antiAlias,
      child: Stack(children: [
        Positioned(right: -40, top: -30, child: _bubble(170, 0.10)),
        Positioned(right: 70, top: top + 70, child: _bubble(60, 0.08)),
        Positioned(left: -30, bottom: -50, child: _bubble(120, 0.07)),
        Padding(
          padding: EdgeInsets.fromLTRB(16, top + 8, 16, 18),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              if (back)
                _roundButton(context, Icons.arrow_back_rounded, () => context.canPop() ? context.pop() : null, 'Back')
              else
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.2), borderRadius: BorderRadius.circular(14)),
                  child: Icon(icon ?? module.icon, color: Colors.white, size: 24),
                ),
              const SizedBox(width: 8),
              if (live != null) DataSourceDot(live: live!),
              const Spacer(),
              if (showLang) const LangSwitch(),
              ...actions,
            ]),
            const SizedBox(height: 14),
            Text(title, style: ehHeading(26, color: Colors.white)),
            if (subtitle != null) ...[
              const SizedBox(height: 3),
              Text(subtitle!, style: TextStyle(color: Colors.white.withValues(alpha: 0.9), fontSize: 15, height: 1.35)),
            ],
            if (stats.isNotEmpty) ...[
              const SizedBox(height: 14),
              Wrap(spacing: 8, runSpacing: 8, children: [for (final s in stats) _StatPill(s)]),
            ],
            if (bottom != null) ...[const SizedBox(height: 14), bottom!],
          ]),
        ),
      ]),
    );
  }

  Widget _bubble(double size, double a) =>
      Container(width: size, height: size, decoration: BoxDecoration(shape: BoxShape.circle, color: Colors.white.withValues(alpha: a)));
}

Widget _roundButton(BuildContext context, IconData icon, VoidCallback? onTap, String tip) => Tooltip(
      message: tip,
      child: Material(
        color: Colors.white.withValues(alpha: 0.2),
        shape: const CircleBorder(),
        child: InkWell(
          customBorder: const CircleBorder(),
          onTap: onTap,
          child: SizedBox(width: 44, height: 44, child: Icon(icon, color: Colors.white)),
        ),
      ),
    );

/// White circular icon button for hero headers.
class HeroAction extends StatelessWidget {
  const HeroAction(this.icon, {super.key, required this.onTap, this.tooltip = '', this.badge = false});
  final IconData icon;
  final VoidCallback onTap;
  final String tooltip;
  final bool badge;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(left: 6),
        child: Badge(isLabelVisible: badge, smallSize: 10, backgroundColor: const Color(0xFFFF3B5C), child: _roundButton(context, icon, onTap, tooltip)),
      );
}

class _StatPill extends StatelessWidget {
  const _StatPill(this.s);
  final HeroStat s;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.2), borderRadius: BorderRadius.circular(16)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          if (s.icon != null) ...[Icon(s.icon, color: Colors.white, size: 18), const SizedBox(width: 6)],
          Text(s.value, style: ehHeading(20, color: Colors.white, weight: FontWeight.w700)),
          const SizedBox(width: 6),
          Text(s.label, style: TextStyle(color: Colors.white.withValues(alpha: 0.92), fontSize: 13.5, fontWeight: FontWeight.w600)),
        ]),
      );
}

/// Standard page: gradient hero, then a padded list of cards, then an optional sticky action area.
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
    this.gradient,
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
  final Gradient? gradient;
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
            color: gradient,
          ),
        ),
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
          sliver: SliverList.separated(
            itemCount: children.length,
            itemBuilder: (_, i) => children[i],
            separatorBuilder: (_, _) => const SizedBox(height: 14),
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
            return const Scaffold(body: Center(child: CircularProgressIndicator()));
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
            color: EhColors.midnight.withValues(alpha: 0.82),
            shape: const StadiumBorder(),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              child: Row(mainAxisSize: MainAxisSize.min, children: [
                Icon(saved != null ? Icons.cloud_off_rounded : Icons.cloud_upload_rounded, size: 14, color: EhColors.aqua),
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
        color: widget.color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(18),
        child: InkWell(
          borderRadius: BorderRadius.circular(18),
          onTap: () => setState(() => playing = !playing),
          child: Padding(
            padding: const EdgeInsets.all(10),
            child: Row(children: [
              Container(
                width: 52,
                height: 52,
                decoration: BoxDecoration(shape: BoxShape.circle, color: widget.color),
                child: Icon(playing ? Icons.pause_rounded : Icons.volume_up_rounded, color: Colors.white, size: 30),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(widget.label ?? context.tr('Listen', 'শুনুন', 'सुनें'), style: ehHeading(17)),
                  const SizedBox(height: 6),
                  Waveform(color: widget.color, active: playing, bars: 28, height: 20),
                ]),
              ),
              const SizedBox(width: 10),
              Text(context.n(widget.duration), style: const TextStyle(fontWeight: FontWeight.w700, color: EhColors.text2)),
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
                    margin: const EdgeInsets.symmetric(horizontal: 1.2),
                    height: widget.height *
                        (0.2 + 0.8 * (0.5 + 0.5 * math.sin(i * 0.9 + _c.value * math.pi * 2 * (widget.active ? 1 : 0))).abs() * (0.4 + 0.6 * ((i * 37) % 11) / 10)),
                    decoration: BoxDecoration(color: widget.color.withValues(alpha: 0.85), borderRadius: BorderRadius.circular(3)),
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
          IconTile(icon, color: color, size: 38, soft: true),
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
                selectedColor: color,
                backgroundColor: Colors.white,
                labelStyle: TextStyle(color: i == selected ? Colors.white : EhColors.midnight, fontWeight: FontWeight.w700, fontSize: 14.5),
                side: BorderSide(color: i == selected ? color : EhColors.line),
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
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
        padding: const EdgeInsets.all(4),
        decoration: BoxDecoration(color: onLight ? EhColors.mist : Colors.white.withValues(alpha: 0.22), borderRadius: BorderRadius.circular(16)),
        child: Row(children: [
          for (var i = 0; i < labels.length; i++)
            Expanded(
              child: InkWell(
                borderRadius: BorderRadius.circular(12),
                onTap: () => onChanged(i),
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 200),
                  height: 44,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(color: i == selected ? (onLight ? color : Colors.white) : Colors.transparent, borderRadius: BorderRadius.circular(12)),
                  child: Text(labels[i],
                      style: TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 15,
                        color: onLight ? (i == selected ? Colors.white : EhColors.text2) : (i == selected ? Color.lerp(color, Colors.black, 0.3) : Colors.white),
                      )),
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
            width: 104,
            height: 104,
            decoration: BoxDecoration(shape: BoxShape.circle, color: color.withValues(alpha: 0.13)),
            child: Icon(icon, size: 56, color: color),
          ),
          const SizedBox(height: 16),
          Text(title, textAlign: TextAlign.center, style: ehHeading(21)),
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
            width: 40,
            height: 40,
            alignment: Alignment.center,
            decoration: BoxDecoration(shape: BoxShape.circle, color: color),
            child: Text(context.n(n), style: ehHeading(18, color: Colors.white, weight: FontWeight.w700)),
          ),
          const SizedBox(width: 12),
          Expanded(child: Text(text, style: const TextStyle(fontSize: 16, color: EhColors.midnight, height: 1.35, fontWeight: FontWeight.w500))),
          if (icon != null) Icon(icon, color: color, size: 28),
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
              width: 30,
              height: 30,
              decoration: BoxDecoration(shape: BoxShape.circle, color: (tone?.fg ?? color).withValues(alpha: 0.15)),
              child: Icon(icon, size: 17, color: tone?.fg ?? color),
            ),
            if (!last) Expanded(child: Container(width: 2.5, color: EhColors.line)),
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
          gradient: LinearGradient(colors: [Color.lerp(color, Colors.white, 0.2)!, Color.lerp(color, Colors.black, 0.2)!]),
        ),
        child: Text(text, style: ehHeading(size * 0.4, color: Colors.white, weight: FontWeight.w700)),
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
    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
    content: Row(children: [Icon(icon, color: color == EhColors.good ? const Color(0xFF86EFAC) : color), const SizedBox(width: 10), Expanded(child: Text(msg))]),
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
