import 'dart:async';
import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../../../data/services/locator.dart';
import '../../../device/pose.dart';
import '../i18n.dart';
import '../theme/app_theme.dart';
import 'camera_stage.dart';

/// Keeps the real camera open while the patient moves between the session
/// screens. Each screen used to open the front camera itself while the
/// previous screen still held it; on many phones the hand-over froze the
/// picture and stopped the pose frames. Now the screens share one tracker and
/// it closes only when no screen has used it for a moment.
class _SharedCamera {
  static PoseTracker? _tracker;
  static Future<bool>? _started;
  static int _users = 0;
  static Timer? _closing;

  static (PoseTracker, Future<bool>) take(Joint joint, double target) {
    final t = _tracker ?? devices.pose(joint, target);
    if (!t.shared) return (t, t.start());
    _closing?.cancel();
    _closing = null;
    _users++;
    if (_tracker == null) {
      _tracker = t;
      _started = t.start();
    }
    return (t, _started!);
  }

  static void give(PoseTracker t) {
    if (!t.shared) {
      t.stop();
      return;
    }
    if (t != _tracker || --_users > 0) return;
    _closing = Timer(const Duration(seconds: 2), () async {
      _tracker = null;
      _started = null;
      await t.stop();
    });
  }

  /// Closes and reopens the camera: used when frames stop arriving.
  static Future<bool> restart(PoseTracker t) async {
    await t.stop();
    if (!t.shared) return t.start();
    if (t != _tracker) return false;
    return _started = t.start();
  }
}

/// The Physio camera: the picture (or the midnight stand-in on web/tests) with
/// the aqua line drawing made from the pose landmarks, drawn live on every
/// frame. [onPose] gets every frame; [onUnavailable] is called when the camera
/// cannot be opened. A small "Live" sign shows the camera is following; when
/// frames stop the camera is reopened and the sign says so.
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

/// Frames older than this mean the camera has stopped.
const _stale = Duration(milliseconds: 2500);

class _PoseCameraState extends State<PoseCamera> with WidgetsBindingObserver {
  late final PoseTracker tracker;
  StreamSubscription<BodyPose?>? _sub;
  Timer? _watch;
  BodyPose? pose;
  final _clock = Stopwatch()..start();
  Duration _lastFrame = Duration.zero;
  bool _live = false, _ready = false, _reopening = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    final (t, started) = _SharedCamera.take(widget.joint, widget.target);
    tracker = t;
    _sub = tracker.poses.listen(_onFrame);
    started.then((ok) {
      if (!mounted) return;
      if (!ok) return widget.onUnavailable?.call();
      _ready = true;
      _lastFrame = _clock.elapsed;
    });
    _watch = Timer.periodic(const Duration(seconds: 1), (_) => _check());
  }

  void _onFrame(BodyPose? p) {
    if (!mounted) return;
    _lastFrame = _clock.elapsed;
    setState(() {
      pose = p;
      _live = true;
    });
    widget.onPose(p);
  }

  Future<void> _check() async {
    if (!mounted || !_ready || _reopening) return;
    if (_clock.elapsed - _lastFrame < _stale) return;
    // No frames: show it, and reopen the camera.
    setState(() {
      _live = false;
      pose = null;
    });
    widget.onPose(null);
    _reopening = true;
    try {
      final ok = await _SharedCamera.restart(tracker);
      _lastFrame = _clock.elapsed; // give the camera time to start
      if (!ok && mounted) widget.onUnavailable?.call();
    } finally {
      _reopening = false;
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    // The phone takes the camera away in the background; reopen it on return.
    if (state == AppLifecycleState.resumed) {
      _lastFrame = _clock.elapsed - _stale;
      _check();
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _watch?.cancel();
    _sub?.cancel();
    _SharedCamera.give(tracker);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => CameraStage(
        mode: StageMode.blank,
        height: double.infinity,
        children: [
          Positioned.fill(child: tracker.preview(CustomPaint(painter: PosePainter(pose, widget.joint, widget.side)))),
          ...widget.children,
          Positioned(left: 0, right: 0, bottom: 60, child: Center(child: _LiveSign(live: _live))),
        ],
      );
}

/// Green "Live" while frames arrive; amber "Camera starting" otherwise.
class _LiveSign extends StatelessWidget {
  const _LiveSign({required this.live});
  final bool live;

  @override
  Widget build(BuildContext context) {
    final color = live ? const Color(0xFF4ADE80) : EhColors.amber;
    return Semantics(
      liveRegion: true,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(color: Colors.black54, borderRadius: BorderRadius.circular(99)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          Container(width: 9, height: 9, decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
          const SizedBox(width: 6),
          Flexible(
            child: Text(
              live ? context.tr('Live camera', 'ক্যামেরা চালু', 'कैमरा लाइव') : context.tr('Camera starting…', 'ক্যামেরা চালু হচ্ছে…', 'कैमरा शुरू हो रहा…'),
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(color: Colors.white, fontSize: 12.5, fontWeight: FontWeight.w600),
            ),
          ),
        ]),
      ),
    );
  }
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
