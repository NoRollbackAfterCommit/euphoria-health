import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/widgets.dart';

/// Body points used by Physio (a subset of the 33 ML Kit / BlazePose landmarks).
enum BodyPoint {
  nose,
  leftShoulder, rightShoulder, leftElbow, rightElbow, leftWrist, rightWrist, //
  leftHip, rightHip, leftKnee, rightKnee, leftAnkle, rightAnkle, leftFootIndex, rightFootIndex,
}

/// One landmark, normalised to the camera image as shown (0..1, mirrored for
/// the front camera), with the model's confidence.
class Landmark {
  const Landmark(this.x, this.y, [this.likelihood = 1]);
  final double x, y, likelihood;
}

/// One frame of landmarks. [aspect] is image width / height, so angles are
/// measured in real proportions even though points are normalised.
class BodyPose {
  const BodyPose(this.points, {this.aspect = 0.75});
  final Map<BodyPoint, Landmark> points;
  final double aspect;

  Landmark? operator [](BodyPoint p) => points[p];

  /// Interior angle at [b] (degrees, 0..180) between b→a and b→c.
  double? angle(BodyPoint a, BodyPoint b, BodyPoint c) {
    final pa = points[a], pb = points[b], pc = points[c];
    if (pa == null || pb == null || pc == null) return null;
    return angleAt(Offset(pa.x * aspect, pa.y), Offset(pb.x * aspect, pb.y), Offset(pc.x * aspect, pc.y));
  }
}

/// Interior angle at [b] in degrees (0..180).
double angleAt(Offset a, Offset b, Offset c) {
  final v1 = a - b, v2 = c - b;
  final d = v1.distance * v2.distance;
  if (d == 0) return 0;
  final cos = ((v1.dx * v2.dx + v1.dy * v2.dy) / d).clamp(-1.0, 1.0);
  return math.acos(cos) * 180 / math.pi;
}

/// Which joint an exercise measures, and how the number relates to the
/// landmark angle. All exercise targets are "movement from rest" (0 = rest),
/// the way physio.exercise limits are set (min 0, max, target).
enum Joint {
  /// 180 − hip·knee·ankle: 0 with the leg straight.
  knee('knee'),
  /// 180 − shoulder·hip·knee: 0 lying/standing straight, 90 sitting.
  hip('hip'),
  /// hip·shoulder·elbow: 0 arm by the side, 180 overhead.
  shoulder('shoulder'),
  /// 180 − shoulder·elbow·wrist.
  elbow('elbow'),
  /// |knee·ankle·toe − 90|: foot up or down from neutral.
  ankle('ankle');

  const Joint(this.key);
  final String key;

  /// The joint an exercise measures: the first of the exercise's
  /// `joints_measured` (from the API) that the camera can measure, else the
  /// old mapping by exercise key (physio.exercise.key), else the knee.
  static Joint forExercise(String key, {List<String> joints = const []}) {
    for (final j in joints) {
      if (byName(j) case final joint?) return joint;
    }
    return switch (key) {
      'straight_leg_raise' || 'hip_side_lift' => Joint.hip,
      'arm_raise_forward' || 'arm_raise_side' => Joint.shoulder,
      'elbow_bend' => Joint.elbow,
      'ankle_pump' => Joint.ankle,
      _ => Joint.knee,
    };
  }

  /// `knee`, `hip`, `shoulder`, `elbow`, `ankle` → the joint; others (wrist, spine, neck) are not measured by the camera.
  static Joint? byName(String name) => Joint.values.where((j) => j.key == name.trim().toLowerCase()).firstOrNull;

  /// The three landmarks of this joint on one side (outer, joint, outer).
  List<BodyPoint> points(bool left) => switch (this) {
        Joint.knee => left ? const [BodyPoint.leftHip, BodyPoint.leftKnee, BodyPoint.leftAnkle] : const [BodyPoint.rightHip, BodyPoint.rightKnee, BodyPoint.rightAnkle],
        Joint.hip => left ? const [BodyPoint.leftShoulder, BodyPoint.leftHip, BodyPoint.leftKnee] : const [BodyPoint.rightShoulder, BodyPoint.rightHip, BodyPoint.rightKnee],
        Joint.shoulder => left ? const [BodyPoint.leftHip, BodyPoint.leftShoulder, BodyPoint.leftElbow] : const [BodyPoint.rightHip, BodyPoint.rightShoulder, BodyPoint.rightElbow],
        Joint.elbow => left ? const [BodyPoint.leftShoulder, BodyPoint.leftElbow, BodyPoint.leftWrist] : const [BodyPoint.rightShoulder, BodyPoint.rightElbow, BodyPoint.rightWrist],
        Joint.ankle => left ? const [BodyPoint.leftKnee, BodyPoint.leftAnkle, BodyPoint.leftFootIndex] : const [BodyPoint.rightKnee, BodyPoint.rightAnkle, BodyPoint.rightFootIndex],
      };

  /// The side to measure: the programme's side, or for "both" the side the
  /// camera sees best.
  bool leftSide(BodyPose pose, [String side = 'both']) {
    if (side == 'left' || side == 'right') return side == 'left';
    double seen(bool l) => points(l).fold(0.0, (s, p) => s + (pose[p]?.likelihood ?? 0));
    return seen(true) >= seen(false);
  }

  /// The movement angle (degrees from rest), or null when the points are missing.
  double? measure(BodyPose pose, {String side = 'both'}) {
    final p = points(leftSide(pose, side));
    final a = pose.angle(p[0], p[1], p[2]);
    if (a == null) return null;
    return switch (this) {
      Joint.shoulder => a,
      Joint.ankle => (a - 90).abs(),
      _ => 180 - a,
    };
  }
}

/// Is the person in view? [ok] when every needed point is seen with
/// confidence and inside the frame; otherwise which part is out.
enum ViewState { ok, nobody, feetOut, partOut }

ViewState viewState(BodyPose? pose, Iterable<BodyPoint> needed, {double minLikelihood = 0.5, double margin = 0.02}) {
  if (pose == null || pose.points.isEmpty) return ViewState.nobody;
  bool seen(BodyPoint p) {
    final l = pose[p];
    return l != null && l.likelihood >= minLikelihood && l.x >= margin && l.x <= 1 - margin && l.y >= margin && l.y <= 1 - margin;
  }

  final missing = needed.where((p) => !seen(p)).toSet();
  if (missing.isEmpty) return ViewState.ok;
  if (missing.length == needed.length) return ViewState.nobody;
  const feet = {BodyPoint.leftAnkle, BodyPoint.rightAnkle, BodyPoint.leftFootIndex, BodyPoint.rightFootIndex};
  return missing.every(feet.contains) ? ViewState.feetOut : ViewState.partOut;
}

/// Points that must be seen for "whole body in view" (A03).
const wholeBody = [
  BodyPoint.leftShoulder, BodyPoint.rightShoulder, BodyPoint.leftHip, BodyPoint.rightHip, //
  BodyPoint.leftKnee, BodyPoint.rightKnee, BodyPoint.leftAnkle, BodyPoint.rightAnkle,
];

/// A counted repetition: the furthest angle reached and how long it was held
/// within reach of the target.
class Rep {
  const Rep(this.peak, this.holdMs);
  final int peak, holdMs;
}

/// Counts repetitions with hysteresis so jitter near a threshold never
/// double-counts. A rep starts when the angle passes [reach] of the way from
/// [rest] to [target] and is counted when it comes back below [release].
class RepCounter {
  RepCounter({required this.target, this.rest = 0, this.reach = 0.85, this.release = 0.35, this.smoothing = 0.4})
      : assert(release < reach);
  final double target, rest, reach, release;

  /// Exponential smoothing factor for raw angles (1 = none).
  final double smoothing;

  final reps = <Rep>[];
  double? _value;
  bool _out = false;
  double _peak = 0;
  Duration? _reachedAt;

  /// The smoothed angle.
  double get value => _value ?? rest;

  /// Progress from rest (0) to target (1).
  double progress(double v) => target == rest ? 0 : (v - rest) / (target - rest);

  /// Feed one frame. Returns the rep when one is completed.
  Rep? add(double raw, Duration at) {
    final v = _value = _value == null ? raw : _value! + smoothing * (raw - _value!);
    final p = progress(v);
    if (!_out) {
      if (p >= reach) {
        _out = true;
        _peak = v;
        _reachedAt = at;
      }
      return null;
    }
    if (p > progress(_peak)) _peak = v;
    if (p > release) return null;
    _out = false;
    final rep = Rep(_peak.round(), (at - _reachedAt!).inMilliseconds);
    reps.add(rep);
    return rep;
  }
}

/// A side-view seated figure with the given joint at [value] degrees from rest.
/// Drives the web/test simulation (and the unit tests) through the same
/// angle and rep maths as the camera.
BodyPose syntheticPose(Joint joint, double value, {double aspect = 0.75, double likelihood = 0.95}) {
  double rad(double d) => d * math.pi / 180;
  // Work in real units (height 1, width aspect), then normalise x.
  Offset step(Offset from, double deg, double len) => from + Offset(math.cos(rad(deg)) * len, math.sin(rad(deg)) * len);
  final hip = Offset(aspect * 0.38, 0.55);
  final shoulder = step(hip, -90, 0.27);
  final nose = step(shoulder, -90, 0.1);
  // Angles: 0° points right, 90° down. Seated: thigh forward, shin down.
  final hipFlex = joint == Joint.hip ? value : 90.0;
  final thigh = 90 - hipFlex; // 0 flex → thigh straight down
  final knee = step(hip, thigh, 0.2);
  final kneeFlex = joint == Joint.knee ? value : 90.0;
  final ankle = step(knee, thigh + kneeFlex, 0.2);
  final toe = step(ankle, thigh + kneeFlex - 90 - (joint == Joint.ankle ? value : 0), 0.06);
  final shoulderFlex = joint == Joint.shoulder ? value : 20.0;
  final elbow = step(shoulder, 90 - shoulderFlex, 0.13);
  final elbowFlex = joint == Joint.elbow ? value : 20.0;
  final wrist = step(elbow, 90 - shoulderFlex - elbowFlex, 0.12);
  Landmark l(Offset o) => Landmark(o.dx / aspect, o.dy, likelihood);
  return BodyPose({
    BodyPoint.nose: l(nose),
    for (final left in [true, false]) ...{
      left ? BodyPoint.leftShoulder : BodyPoint.rightShoulder: l(shoulder),
      left ? BodyPoint.leftElbow : BodyPoint.rightElbow: l(elbow),
      left ? BodyPoint.leftWrist : BodyPoint.rightWrist: l(wrist),
      left ? BodyPoint.leftHip : BodyPoint.rightHip: l(hip),
      left ? BodyPoint.leftKnee : BodyPoint.rightKnee: l(knee),
      left ? BodyPoint.leftAnkle : BodyPoint.rightAnkle: l(ankle),
      left ? BodyPoint.leftFootIndex : BodyPoint.rightFootIndex: l(toe),
    },
  }, aspect: aspect);
}

/// The camera and pose model. Android/iOS: camera + ML Kit pose detection.
/// Web and tests: [SimulatedPoseTracker].
abstract class PoseTracker {
  /// Landmarks per frame; null when no person is found.
  Stream<BodyPose?> get poses;

  /// Opens the camera (asks permission). False when it cannot be used.
  Future<bool> start();
  Future<void> stop();

  /// The camera picture with [overlay] drawn exactly on top of it.
  Widget preview(Widget overlay);

  /// True for the real camera: one tracker is kept open across the session
  /// screens (A03 → A04 → A05) instead of each screen opening the camera again.
  bool get shared;
}

/// Moves the measured joint between rest and just past the target, so the
/// screens, rep counter and overlay run without a camera.
class SimulatedPoseTracker implements PoseTracker {
  SimulatedPoseTracker({this.joint = Joint.knee, this.target = 90, this.period = const Duration(milliseconds: 2400)});
  final Joint joint;
  final double target;
  final Duration period;
  final _ctrl = StreamController<BodyPose?>.broadcast();
  static const _frame = Duration(milliseconds: 66);
  Timer? _timer;
  int _frames = 0;

  @override
  Stream<BodyPose?> get poses => _ctrl.stream;

  @override
  Future<bool> start() async {
    _timer ??= Timer.periodic(_frame, (_) {
      final phase = _frames++ * _frame.inMilliseconds / period.inMilliseconds * 2 * math.pi;
      _ctrl.add(syntheticPose(joint, target * 1.04 * (0.5 - 0.5 * math.cos(phase))));
    });
    return true;
  }

  @override
  Future<void> stop() async {
    _timer?.cancel();
    _timer = null;
  }

  @override
  Widget preview(Widget overlay) => overlay;

  @override
  bool get shared => false;
}
