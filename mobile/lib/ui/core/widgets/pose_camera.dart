import 'dart:async';
import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../../../data/services/locator.dart';
import '../../../device/pose.dart';
import '../theme/app_theme.dart';
import 'camera_stage.dart';

/// The Physio camera: the picture (or the midnight stand-in on web/tests) with
/// the aqua line drawing made from the pose landmarks. [onPose] gets every
/// frame; [onUnavailable] is called when the camera cannot be opened.
class PoseCamera extends StatefulWidget {
  const PoseCamera({super.key, required this.joint, this.target = 90, this.side = 'both', required this.onPose, this.onUnavailable, this.children = const []});
  final Joint joint;
  final double target;
  final String side;
  final void Function(BodyPose? pose) onPose;
  final VoidCallback? onUnavailable;
  final List<Widget> children;

  @override
  State<PoseCamera> createState() => _PoseCameraState();
}

class _PoseCameraState extends State<PoseCamera> {
  late final PoseTracker tracker = devices.pose(widget.joint, widget.target);
  StreamSubscription<BodyPose?>? _sub;
  BodyPose? pose;

  @override
  void initState() {
    super.initState();
    _sub = tracker.poses.listen((p) {
      if (!mounted) return;
      setState(() => pose = p);
      widget.onPose(p);
    });
    tracker.start().then((ok) {
      if (!ok && mounted) widget.onUnavailable?.call();
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    tracker.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => CameraStage(
        mode: StageMode.blank,
        height: double.infinity,
        children: [
          Positioned.fill(child: tracker.preview(CustomPaint(painter: PosePainter(pose, widget.joint, widget.side)))),
          ...widget.children,
        ],
      );
}

/// Draws the skeleton from landmarks, with an arc at the measured joint.
class PosePainter extends CustomPainter {
  PosePainter(this.pose, this.joint, this.side);
  final BodyPose? pose;
  final Joint joint;
  final String side;

  static const _bones = [
    (BodyPoint.leftShoulder, BodyPoint.rightShoulder), (BodyPoint.leftHip, BodyPoint.rightHip), //
    (BodyPoint.leftShoulder, BodyPoint.leftHip), (BodyPoint.rightShoulder, BodyPoint.rightHip),
    (BodyPoint.leftShoulder, BodyPoint.leftElbow), (BodyPoint.leftElbow, BodyPoint.leftWrist),
    (BodyPoint.rightShoulder, BodyPoint.rightElbow), (BodyPoint.rightElbow, BodyPoint.rightWrist),
    (BodyPoint.leftHip, BodyPoint.leftKnee), (BodyPoint.leftKnee, BodyPoint.leftAnkle), (BodyPoint.leftAnkle, BodyPoint.leftFootIndex),
    (BodyPoint.rightHip, BodyPoint.rightKnee), (BodyPoint.rightKnee, BodyPoint.rightAnkle), (BodyPoint.rightAnkle, BodyPoint.rightFootIndex),
  ];

  @override
  void paint(Canvas canvas, Size s) {
    final p = pose;
    if (p == null) return;
    Offset? at(BodyPoint b) {
      final l = p[b];
      return l == null || l.likelihood < 0.5 ? null : Offset(l.x * s.width, l.y * s.height);
    }

    final line = Paint()
      ..color = EhColors.aqua
      ..strokeWidth = 5
      ..strokeCap = StrokeCap.round
      ..style = PaintingStyle.stroke;
    for (final (a, b) in _bones) {
      final pa = at(a), pb = at(b);
      if (pa != null && pb != null) canvas.drawLine(pa, pb, line);
    }
    final head = at(BodyPoint.nose);
    if (head != null) canvas.drawCircle(head, s.height * 0.05, line);
    final dot = Paint()..color = Colors.white;
    for (final b in BodyPoint.values) {
      if (at(b) case final o?) canvas.drawCircle(o, 4.5, dot);
    }

    // Angle arc at the measured joint.
    final pts = joint.points(joint.leftSide(p, side)).map(at).toList();
    if (pts.any((o) => o == null)) return;
    final (a, j, c) = (pts[0]!, pts[1]!, pts[2]!);
    final start = math.atan2((a - j).dy, (a - j).dx);
    var sweep = math.atan2((c - j).dy, (c - j).dx) - start;
    if (sweep > math.pi) sweep -= 2 * math.pi;
    if (sweep < -math.pi) sweep += 2 * math.pi;
    canvas.drawArc(
      Rect.fromCircle(center: j, radius: s.shortestSide * 0.09),
      start,
      sweep,
      false,
      Paint()
        ..color = const Color(0xFFFCD34D)
        ..strokeWidth = 4
        ..style = PaintingStyle.stroke,
    );
  }

  @override
  bool shouldRepaint(covariant PosePainter old) => old.pose != pose;
}
