import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'exercise_figures.g.dart';
import 'figure_anim.dart';

export 'figure_anim.dart';

/// The library figure for a drawing key (physio.exercise.drawing_key). Unknown
/// keys, and recorded keys (`rec:<id>`) without their figure, draw the generic figure.
Figure figureFor(String? drawing) => libraryFigures[drawing ?? 'generic'] ?? libraryFigures['generic']!;

/// Exercise line figure in a 120×120 box; green = the moving part.
///
/// [animate] (default: on from 72 px up) plays the whole movement start → end →
/// start in a loop with holds, so a patient sees the exercise at a glance. Tap
/// to pause and play. Still when the phone asks for less motion
/// (MediaQuery.disableAnimations). Pass [figure] for a recorded exercise.
class ExerciseFigure extends StatefulWidget {
  const ExerciseFigure(
      {super.key, this.drawing, this.figure, this.size = 120, this.color = const Color(0xFF22C55E), this.background = true, this.animate});
  final String? drawing;
  final Figure? figure;
  final double size;
  final Color color;
  final bool background;
  final bool? animate;

  @override
  State<ExerciseFigure> createState() => _ExerciseFigureState();
}

class _ExerciseFigureState extends State<ExerciseFigure> with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl = AnimationController(vsync: this);
  bool _paused = false;

  Figure get _figure => widget.figure ?? figureFor(widget.drawing);

  bool get _wanted => (widget.animate ?? widget.size >= 72) && !(MediaQuery.maybeOf(context)?.disableAnimations ?? false);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _sync();
  }

  @override
  void didUpdateWidget(ExerciseFigure old) {
    super.didUpdateWidget(old);
    _sync();
  }

  void _sync() {
    final ms = (_figure.duration * 1000).round();
    if (ms > 0 && _ctrl.duration?.inMilliseconds != ms) _ctrl.duration = Duration(milliseconds: ms);
    if (_wanted && !_paused && ms > 0) {
      if (!_ctrl.isAnimating) _ctrl.repeat();
    } else {
      _ctrl.stop();
    }
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final fig = _figure;
    final wanted = _wanted;
    final paint = AnimatedBuilder(
        animation: _ctrl,
        builder: (_, _) => CustomPaint(
            painter: ExerciseFigurePainter(wanted ? fig.at(_ctrl.value * fig.duration) : fig.frames.first, fig.scene, widget.color, widget.background,
                paused: wanted && _paused)));
    if (!wanted) return SizedBox.square(dimension: widget.size, child: ExcludeSemantics(child: paint));
    return Semantics(
        button: true,
        label: _paused ? 'Play the movement' : 'Pause the movement',
        child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => setState(() {
                  _paused = !_paused;
                  _sync();
                }),
            child: SizedBox.square(dimension: widget.size, child: RepaintBoundary(child: paint))));
  }
}

class ExerciseFigurePainter extends CustomPainter {
  ExerciseFigurePainter(this.pose, this.scene, this.color, this.background, {this.paused = false});
  final FigureFrame pose;
  final FigureScene scene;
  final Color color;
  final bool background, paused;

  static const _ink = Color(0xFF0E1633), _bg = Color(0xFFE3F9EA), _floor = Color(0xFFBFE8CD), _chair = Color(0xFF9AD9B0), _accent = Color(0xFFF59E0B);

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.scale(size.width / 120, size.height / 120);
    Paint stroke(Color c, double w) => Paint()
      ..color = c
      ..strokeWidth = w
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;
    void seg(List<double> s, Paint p) => canvas.drawLine(Offset(s[0], s[1]), Offset(s[2], s[3]), p);
    final p = pose, sc = scene;
    if (background) canvas.drawRRect(RRect.fromLTRBR(0, 0, 120, 120, const Radius.circular(22)), Paint()..color = _bg);
    if (sc.ground case final g?) seg([8, g + 4, 112, g + 4], stroke(_floor, 3));
    if (sc.chair) {
      final c = stroke(_chair, 4);
      for (final s in const [
        [30.0, 66.0, 66.0, 66.0],
        [34.0, 66.0, 34.0, 108.0],
        [62.0, 66.0, 62.0, 108.0],
        [30.0, 66.0, 30.0, 34.0]
      ]) {
        seg(s, c);
      }
    }
    if (sc.bed) canvas.drawRRect(RRect.fromLTRBR(8, 90, 112, 98, const Radius.circular(4)), Paint()..color = _floor);
    if (sc.box case final b?) canvas.drawRRect(RRect.fromLTRBR(b[0], b[1], b[0] + b[2], b[1] + b[3], const Radius.circular(3)), Paint()..color = _floor);
    if (sc.arc case final a?) {
      // Dashed arc, 4 on 4 off, like the web drawing.
      final r = a[2], from = a[3] * math.pi / 180, to = a[4] * math.pi / 180;
      final rect = Rect.fromCircle(center: Offset(a[0], a[1]), radius: r);
      final dash = 4 / r, ap = stroke(_accent, 3);
      for (var t = from; t < to; t += 2 * dash) {
        canvas.drawArc(rect, t, math.min(dash, to - t), false, ap);
      }
    }
    for (final s in p.prop) {
      seg(s, stroke(_accent, 2.5));
    }
    for (final s in p.body) {
      seg(s, stroke(_ink, 6));
    }
    for (final s in p.move) {
      seg(s, stroke(color, 7));
    }
    if (p.ball case final b?) canvas.drawCircle(Offset(b[0], b[1]), b[2], Paint()..color = _accent);
    canvas.drawCircle(Offset(p.head[0], p.head[1]), 9, Paint()..color = _ink);
    if (p.face case final f?) canvas.drawCircle(Offset(p.head[0] + f[0], p.head[1] + f[1]), 2.5, Paint()..color = Colors.white);
    if (paused) {
      canvas.drawCircle(const Offset(106, 14), 9, Paint()..color = _ink.withValues(alpha: 0.75));
      canvas.drawPath(
          Path()
            ..moveTo(103, 9.5)
            ..lineTo(111, 14)
            ..lineTo(103, 18.5)
            ..close(),
          Paint()..color = Colors.white);
    }
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant ExerciseFigurePainter old) =>
      old.pose != pose || old.scene != scene || old.color != color || old.background != background || old.paused != paused;
}
