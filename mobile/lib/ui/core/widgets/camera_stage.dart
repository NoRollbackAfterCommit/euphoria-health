import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../theme/app_theme.dart';

/// What the stand-in camera view draws. No real camera is opened in this build:
/// the midnight rectangle with aqua line drawing shows where the on-device model works.
enum StageMode { document, documentBad, standing, standingOutline, kneeBend, legsOut, setup }

class CameraStage extends StatefulWidget {
  const CameraStage({super.key, required this.mode, this.height = 420, this.children = const [], this.angle = 88, this.radius = 24});
  final StageMode mode;
  final double height;
  final List<Widget> children;
  final double angle;
  final double radius;

  @override
  State<CameraStage> createState() => _CameraStageState();
}

class _CameraStageState extends State<CameraStage> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 2200))..repeat(reverse: true);

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(widget.radius),
        child: Container(
          height: widget.height,
          decoration: const BoxDecoration(
            gradient: RadialGradient(center: Alignment(0, -0.2), radius: 1.1, colors: [Color(0xFF1E2A55), EhColors.midnight]),
          ),
          child: Stack(fit: StackFit.expand, children: [
            AnimatedBuilder(
              animation: _c,
              builder: (_, _) => CustomPaint(painter: _StagePainter(widget.mode, _c.value, widget.angle)),
            ),
            ...widget.children,
          ]),
        ),
      );
}

class _StagePainter extends CustomPainter {
  _StagePainter(this.mode, this.t, this.angle);
  final StageMode mode;
  final double t;
  final double angle;

  static const aqua = EhColors.aqua;

  Paint _line([Color c = aqua, double w = 4]) => Paint()
    ..color = c
    ..strokeWidth = w
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round
    ..style = PaintingStyle.stroke;

  @override
  void paint(Canvas canvas, Size s) {
    // faint grid
    final grid = Paint()
      ..color = Colors.white.withValues(alpha: 0.04)
      ..strokeWidth = 1;
    for (var x = 0.0; x < s.width; x += 28) {
      canvas.drawLine(Offset(x, 0), Offset(x, s.height), grid);
    }
    for (var y = 0.0; y < s.height; y += 28) {
      canvas.drawLine(Offset(0, y), Offset(s.width, y), grid);
    }
    switch (mode) {
      case StageMode.document:
      case StageMode.documentBad:
        _document(canvas, s, bad: mode == StageMode.documentBad);
      case StageMode.standing:
        _figure(canvas, s, outline: true, ok: true);
      case StageMode.standingOutline:
        _figure(canvas, s, outline: true, ok: false);
      case StageMode.kneeBend:
        _seated(canvas, s);
      case StageMode.legsOut:
        _figure(canvas, s, outline: false, ok: false, cutLegs: true);
      case StageMode.setup:
        _setup(canvas, s);
    }
  }

  void _document(Canvas canvas, Size s, {required bool bad}) {
    final w = s.width * 0.66, h = s.height * 0.68;
    final r = Rect.fromCenter(center: Offset(s.width / 2 + (bad ? 30 : 0), s.height / 2), width: w, height: h);
    final paper = Paint()..color = Colors.white.withValues(alpha: bad ? 0.55 : 0.92);
    canvas.save();
    canvas.translate(r.center.dx, r.center.dy);
    canvas.rotate(bad ? 0.12 : -0.03);
    canvas.translate(-r.center.dx, -r.center.dy);
    canvas.drawRRect(RRect.fromRectAndRadius(r, const Radius.circular(6)), paper);
    final ink = Paint()
      ..color = EhColors.midnight.withValues(alpha: bad ? 0.25 : 0.45)
      ..strokeWidth = bad ? 7 : 4
      ..strokeCap = StrokeCap.round;
    for (var i = 0; i < 9; i++) {
      final y = r.top + 40 + i * (h - 80) / 9;
      final len = (i % 3 == 0) ? 0.5 : 0.8;
      canvas.drawLine(Offset(r.left + 24, y), Offset(r.left + 24 + (w - 48) * len, y), ink);
    }
    // sticker block
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTWH(r.left + 24, r.bottom - 70, 70, 40), const Radius.circular(4)),
        Paint()..color = EhColors.amber.withValues(alpha: 0.7));
    canvas.restore();
    // corner brackets
    final c = bad ? const Color(0xFFFF6B81) : const Color(0xFF4ADE80);
    final p = _line(c, 5);
    const k = 30.0;
    final corners = [r.topLeft, r.topRight, r.bottomLeft, r.bottomRight];
    for (var i = 0; i < 4; i++) {
      if (bad && i == 1) continue; // one corner cut off
      final o = corners[i];
      final dx = i.isEven ? 1 : -1;
      final dy = i < 2 ? 1 : -1;
      canvas.drawLine(o, o + Offset(k * dx, 0), p);
      canvas.drawLine(o, o + Offset(0, k * dy), p);
    }
    if (!bad) {
      final scan = r.top + (r.height) * t;
      canvas.drawLine(Offset(r.left, scan), Offset(r.right, scan), _line(aqua.withValues(alpha: 0.6), 2));
    }
  }

  void _figure(Canvas canvas, Size s, {required bool outline, required bool ok, bool cutLegs = false}) {
    final cx = s.width / 2;
    final top = s.height * (cutLegs ? 0.22 : 0.12);
    final scale = s.height / 420 * (cutLegs ? 1.35 : 1.0);
    if (outline) {
      final dash = _line((ok ? const Color(0xFF4ADE80) : Colors.white).withValues(alpha: 0.5), 2.5);
      final rr = RRect.fromRectAndRadius(Rect.fromCenter(center: Offset(cx, s.height * 0.5), width: s.width * 0.55, height: s.height * 0.86), const Radius.circular(80));
      _dashedRRect(canvas, rr, dash);
    }
    final p = _line(aqua, 5);
    final head = Offset(cx, top + 26 * scale);
    canvas.drawCircle(head, 22 * scale, p);
    final neck = Offset(cx, top + 52 * scale);
    final hip = Offset(cx, top + 175 * scale);
    canvas.drawLine(neck, hip, p);
    final sway = math.sin(t * math.pi) * 6;
    canvas.drawLine(neck + Offset(0, 14 * scale), Offset(cx - 62 * scale, top + 130 * scale + sway), p);
    canvas.drawLine(neck + Offset(0, 14 * scale), Offset(cx + 62 * scale, top + 130 * scale - sway), p);
    final kneeL = Offset(cx - 26 * scale, top + 250 * scale), kneeR = Offset(cx + 26 * scale, top + 250 * scale);
    canvas.drawLine(hip, kneeL, p);
    canvas.drawLine(hip, kneeR, p);
    canvas.drawLine(kneeL, Offset(cx - 32 * scale, top + 330 * scale), p);
    canvas.drawLine(kneeR, Offset(cx + 32 * scale, top + 330 * scale), p);
    final dot = Paint()..color = Colors.white;
    for (final o in [head, neck, hip, kneeL, kneeR]) {
      canvas.drawCircle(o, 5, dot);
    }
    if (cutLegs) {
      final shade = Paint()..color = EhColors.critical.withValues(alpha: 0.28);
      canvas.drawRect(Rect.fromLTWH(0, s.height * 0.78, s.width, s.height * 0.22), shade);
    }
  }

  void _seated(Canvas canvas, Size s) {
    final p = _line(aqua, 5);
    final sc = s.height / 420;
    final hip = Offset(s.width * 0.42, s.height * 0.52);
    final shoulder = hip + Offset(-10 * sc, -120 * sc);
    final head = shoulder + Offset(-4 * sc, -38 * sc);
    canvas.drawCircle(head, 22 * sc, p);
    canvas.drawLine(shoulder, hip, p);
    canvas.drawLine(shoulder, shoulder + Offset(40 * sc, 70 * sc), p);
    // chair
    final chair = _line(Colors.white.withValues(alpha: 0.25), 4);
    canvas.drawLine(hip + Offset(-40 * sc, 10 * sc), hip + Offset(60 * sc, 10 * sc), chair);
    canvas.drawLine(hip + Offset(-40 * sc, 10 * sc), hip + Offset(-40 * sc, 130 * sc), chair);
    canvas.drawLine(hip + Offset(-40 * sc, 10 * sc), hip + Offset(-40 * sc, -120 * sc), chair);
    // thigh and bending shin
    final knee = hip + Offset(110 * sc, 0);
    canvas.drawLine(hip, knee, p);
    final a = (angle + math.sin(t * math.pi) * 8) * math.pi / 180;
    final theta = math.pi - a;
    final ankle = knee + Offset(110 * sc * math.cos(theta), 110 * sc * math.sin(theta));
    canvas.drawLine(knee, ankle, p);
    final dot = Paint()..color = Colors.white;
    for (final o in [head, shoulder, hip, knee, ankle]) {
      canvas.drawCircle(o, 5, dot);
    }
    // angle arc
    final arc = Paint()
      ..color = const Color(0xFFFCD34D)
      ..strokeWidth = 4
      ..style = PaintingStyle.stroke;
    final start = math.atan2((hip - knee).dy, (hip - knee).dx);
    final end = math.atan2((ankle - knee).dy, (ankle - knee).dx);
    var sweep = end - start;
    if (sweep > math.pi) sweep -= 2 * math.pi;
    if (sweep < -math.pi) sweep += 2 * math.pi;
    canvas.drawArc(Rect.fromCircle(center: knee, radius: 38 * sc), start, sweep, false, arc);
  }

  void _setup(Canvas canvas, Size s) {
    final p = _line(aqua, 4);
    final sc = s.height / 300;
    // table and phone
    final tableY = s.height * 0.72;
    canvas.drawLine(Offset(s.width * 0.08, tableY), Offset(s.width * 0.36, tableY), _line(Colors.white.withValues(alpha: 0.5), 4));
    canvas.drawLine(Offset(s.width * 0.12, tableY), Offset(s.width * 0.12, s.height * 0.92), _line(Colors.white.withValues(alpha: 0.5), 4));
    canvas.drawLine(Offset(s.width * 0.32, tableY), Offset(s.width * 0.32, s.height * 0.92), _line(Colors.white.withValues(alpha: 0.5), 4));
    final phone = RRect.fromRectAndRadius(Rect.fromLTWH(s.width * 0.2, tableY - 54 * sc, 26 * sc, 52 * sc), const Radius.circular(5));
    canvas.drawRRect(phone, Paint()..color = const Color(0xFF4ADE80));
    // distance arrow
    final ay = s.height * 0.94;
    final arrow = _line(const Color(0xFFFCD34D), 3);
    canvas.drawLine(Offset(s.width * 0.3, ay), Offset(s.width * 0.72, ay), arrow);
    canvas.drawLine(Offset(s.width * 0.3, ay), Offset(s.width * 0.3 + 10, ay - 7), arrow);
    canvas.drawLine(Offset(s.width * 0.3, ay), Offset(s.width * 0.3 + 10, ay + 7), arrow);
    canvas.drawLine(Offset(s.width * 0.72, ay), Offset(s.width * 0.72 - 10, ay - 7), arrow);
    canvas.drawLine(Offset(s.width * 0.72, ay), Offset(s.width * 0.72 - 10, ay + 7), arrow);
    // person
    final cx = s.width * 0.76;
    final top = s.height * 0.12;
    canvas.drawCircle(Offset(cx, top + 18 * sc), 16 * sc, p);
    canvas.drawLine(Offset(cx, top + 34 * sc), Offset(cx, top + 120 * sc), p);
    canvas.drawLine(Offset(cx, top + 48 * sc), Offset(cx - 34 * sc, top + 95 * sc), p);
    canvas.drawLine(Offset(cx, top + 48 * sc), Offset(cx + 34 * sc, top + 95 * sc), p);
    canvas.drawLine(Offset(cx, top + 120 * sc), Offset(cx - 20 * sc, top + 190 * sc), p);
    canvas.drawLine(Offset(cx, top + 120 * sc), Offset(cx + 20 * sc, top + 190 * sc), p);
    // sight lines
    final sight = _line(const Color(0xFF4ADE80).withValues(alpha: 0.35), 2);
    canvas.drawLine(phone.center, Offset(cx - 40 * sc, top), sight);
    canvas.drawLine(phone.center, Offset(cx - 40 * sc, top + 200 * sc), sight);
  }

  void _dashedRRect(Canvas canvas, RRect rr, Paint p) {
    final path = Path()..addRRect(rr);
    for (final m in path.computeMetrics()) {
      var d = 0.0;
      while (d < m.length) {
        canvas.drawPath(m.extractPath(d, d + 14), p);
        d += 24;
      }
    }
  }

  @override
  bool shouldRepaint(covariant _StagePainter old) => old.t != t || old.mode != mode || old.angle != angle;
}

/// Translucent pill used on top of the dark camera view.
class StagePill extends StatelessWidget {
  const StagePill({super.key, required this.text, this.icon, this.color = const Color(0xFF4ADE80), this.big = false});
  final String text;
  final IconData? icon;
  final Color color;
  final bool big;

  @override
  Widget build(BuildContext context) => Container(
        padding: EdgeInsets.symmetric(horizontal: big ? 16 : 12, vertical: big ? 10 : 7),
        decoration: BoxDecoration(
          color: Colors.black.withValues(alpha: 0.45),
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: color.withValues(alpha: 0.7)),
        ),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          if (icon != null) ...[Icon(icon, color: color, size: big ? 22 : 17), const SizedBox(width: 6)],
          Flexible(child: Text(text, style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: big ? 17 : 14))),
        ]),
      );
}
