import 'dart:math' as math;

import '../ui/core/widgets/figure_anim.dart';
import 'pose.dart';

/// Turning a camera recording into an animated stick figure (a physiotherapist
/// records a new exercise). Pure functions, tested in test/recording_test.dart.
///
/// Only landmarks are kept, frame by frame (normalised 0..1, as the pose model
/// gives them): the camera picture is never stored or sent. Steps: drop frames
/// without a person, smooth (moving average), find the joint that moves most,
/// trim the still start and end, pick keyframes (start, half way, the peak of
/// the movement, half way back), and draw them in the 120×120 figure box.

/// One recorded frame: when, and the landmarks.
class TimedPose {
  const TimedPose(this.at, this.pose);
  final Duration at;
  final BodyPose pose;
}

/// The points a recorded figure uses.
const recordedPoints = BodyPoint.values;

/// Keeps frames that found a person; a point missing in one frame is filled in
/// from the frame before (frames before a point is first seen are dropped).
List<TimedPose> cleanFrames(List<TimedPose?> raw, {double minLikelihood = 0.3}) {
  final out = <TimedPose>[];
  Map<BodyPoint, Landmark>? last;
  for (final f in raw) {
    if (f == null || f.pose.points.isEmpty) continue;
    final pts = <BodyPoint, Landmark>{};
    for (final p in recordedPoints) {
      final l = f.pose[p];
      if (l != null && l.likelihood >= minLikelihood) {
        pts[p] = l;
      } else if (last?[p] case final prev?) {
        pts[p] = prev;
      }
    }
    if (pts.length < recordedPoints.length) {
      // Not every point seen yet.
      if (pts.isNotEmpty) last = {...?last, ...pts};
      continue;
    }
    last = pts;
    out.add(TimedPose(f.at, BodyPose(pts, aspect: f.pose.aspect)));
  }
  return out;
}

/// Centred moving average of every point over [window] frames (odd; ends use what there is).
List<TimedPose> smoothFrames(List<TimedPose> frames, {int window = 5}) {
  final h = window ~/ 2;
  return [
    for (var i = 0; i < frames.length; i++)
      () {
        final lo = math.max(0, i - h), hi = math.min(frames.length - 1, i + h);
        final n = hi - lo + 1;
        return TimedPose(
            frames[i].at,
            BodyPose({
              for (final p in recordedPoints)
                p: Landmark(
                  [for (var k = lo; k <= hi; k++) frames[k].pose[p]!.x].fold(0.0, (a, b) => a + b) / n,
                  [for (var k = lo; k <= hi; k++) frames[k].pose[p]!.y].fold(0.0, (a, b) => a + b) / n,
                  frames[i].pose[p]!.likelihood,
                ),
            }, aspect: frames[i].pose.aspect));
      }(),
  ];
}

/// Moving average of a plain series (same rule as [smoothFrames]).
List<double> smoothSeries(List<double> v, {int window = 5}) {
  final h = window ~/ 2;
  return [
    for (var i = 0; i < v.length; i++)
      () {
        final lo = math.max(0, i - h), hi = math.min(v.length - 1, i + h);
        return v.sublist(lo, hi + 1).fold(0.0, (a, b) => a + b) / (hi - lo + 1);
      }(),
  ];
}

/// The joint angle (degrees from rest, as the exercise screen measures it) in every frame.
List<double> angleSeries(List<TimedPose> frames, Joint joint, bool left) {
  final side = left ? 'left' : 'right';
  return [for (final f in frames) joint.measure(f.pose, side: side) ?? 0];
}

/// The joint and side that move most, with the angle range seen.
class JointSuggestion {
  const JointSuggestion(this.joint, this.left, this.range);
  final Joint joint;
  final bool left;
  final double range;
}

JointSuggestion suggestJoint(List<TimedPose> frames) {
  var best = const JointSuggestion(Joint.knee, true, 0);
  for (final j in Joint.values) {
    for (final left in const [true, false]) {
      final s = angleSeries(frames, j, left);
      if (s.isEmpty) continue;
      final range = s.reduce(math.max) - s.reduce(math.min);
      if (range > best.range + 0.01) best = JointSuggestion(j, left, range);
    }
  }
  return best;
}

/// Trims the still start and end: the first and last frames where the angle has
/// moved more than [minMove] degrees (or 12 % of its range, if larger) from where
/// it started / ended, widened by [margin] frames. Returns (first, last), inclusive.
(int, int) trimIdle(List<double> angles, {double minMove = 5, int margin = 3}) {
  if (angles.length < 3) return (0, angles.length - 1);
  final range = angles.reduce(math.max) - angles.reduce(math.min);
  final th = math.max(minMove, 0.12 * range);
  final a0 = angles.first, a1 = angles.last;
  var first = angles.indexWhere((v) => (v - a0).abs() > th);
  var last = angles.lastIndexWhere((v) => (v - a1).abs() > th);
  if (first < 0 || last < 0 || last < first) return (0, angles.length - 1);
  first = math.max(0, first - margin);
  last = math.min(angles.length - 1, last + margin);
  return (first, last);
}

/// Keyframe positions (frame indexes) in a trimmed recording.
class Keyframes {
  const Keyframes({required this.start, required this.up, required this.peak, required this.down, required this.back, required this.holdFrames});
  final int start, up, peak, down, back;

  /// Frames the peak was held (within 8 % of it).
  final int holdFrames;

  List<int> get figureFrames => [start, up, peak, down];
}

/// Start, the peak of the first repetition, the way back, and the half-way
/// points between them, on the main joint's angle.
Keyframes pickKeyframes(List<double> angles) {
  final n = angles.length;
  if (n < 4) return Keyframes(start: 0, up: math.min(1, n - 1), peak: math.min(2, n - 1), down: math.min(2, n - 1), back: n - 1, holdFrames: 0);
  final a0 = angles.first;
  final exc = [for (final v in angles) (v - a0).abs()];
  final maxExc = exc.reduce(math.max);
  if (maxExc <= 0) return Keyframes(start: 0, up: n ~/ 3, peak: n ~/ 2, down: 2 * n ~/ 3, back: n - 1, holdFrames: 0);
  // The first repetition: from where it first gets 80 % of the way, to where it drops below half again.
  final i80 = exc.indexWhere((e) => e >= 0.8 * maxExc);
  var j = exc.indexWhere((e) => e < 0.5 * maxExc, i80);
  if (j < 0) j = n;
  var peak = i80;
  for (var i = i80; i < j; i++) {
    if (exc[i] > exc[peak]) peak = i;
  }
  final th = math.max(3.0, 0.12 * maxExc);
  var back = exc.indexWhere((e) => e <= th, peak);
  if (back < 0) back = n - 1;
  int nearest(int from, int to, double value) {
    var k = from;
    for (var i = from; i <= to; i++) {
      if ((exc[i] - value).abs() < (exc[k] - value).abs()) k = i;
    }
    return k;
  }

  final up = peak > 0 ? nearest(0, peak, exc[peak] / 2) : 0;
  final down = back > peak ? nearest(peak, back, exc[peak] / 2) : peak;
  var hold = 0;
  for (var i = peak; i < n && exc[i] >= 0.92 * exc[peak]; i++) {
    hold++;
  }
  for (var i = peak - 1; i >= 0 && exc[i] >= 0.92 * exc[peak]; i--) {
    hold++;
  }
  return Keyframes(start: 0, up: up, peak: peak, down: down, back: back, holdFrames: hold);
}

/// Bones of the recorded figure, as point pairs. "mid" points are the middle of left and right.
enum _Pt { shoulderMid, hipMid }

typedef _Bone = (Object, Object);
const _bones = <_Bone>[
  (_Pt.hipMid, _Pt.shoulderMid),
  (BodyPoint.leftShoulder, BodyPoint.rightShoulder),
  (BodyPoint.leftHip, BodyPoint.rightHip),
  (BodyPoint.leftShoulder, BodyPoint.leftElbow), (BodyPoint.leftElbow, BodyPoint.leftWrist), //
  (BodyPoint.rightShoulder, BodyPoint.rightElbow), (BodyPoint.rightElbow, BodyPoint.rightWrist),
  (BodyPoint.leftHip, BodyPoint.leftKnee), (BodyPoint.leftKnee, BodyPoint.leftAnkle), (BodyPoint.leftAnkle, BodyPoint.leftFootIndex),
  (BodyPoint.rightHip, BodyPoint.rightKnee), (BodyPoint.rightKnee, BodyPoint.rightAnkle), (BodyPoint.rightAnkle, BodyPoint.rightFootIndex),
];

/// A point in real proportions (x scaled by the image aspect, y as is).
(double, double) _real(BodyPose p, Object point) {
  (double, double) at(BodyPoint b) => (p[b]!.x * p.aspect, p[b]!.y);
  (double, double) mid(BodyPoint a, BodyPoint b) => ((at(a).$1 + at(b).$1) / 2, (at(a).$2 + at(b).$2) / 2);
  return switch (point) {
    _Pt.shoulderMid => mid(BodyPoint.leftShoulder, BodyPoint.rightShoulder),
    _Pt.hipMid => mid(BodyPoint.leftHip, BodyPoint.rightHip),
    final BodyPoint b => at(b),
    _ => (0, 0),
  };
}

/// Draws the keyframe poses in the 120×120 box: scaled to the body's size, centred,
/// feet on the floor line. Bones that turn more than [moveDegrees] between keyframes
/// are the green "moving" lines.
Figure figureFromPoses(List<BodyPose> poses, {double holdSeconds = 1, double tweenSeconds = 0.9, double moveDegrees = 15}) {
  assert(poses.length >= 2);
  final pts = [
    for (final p in poses) [for (final (a, b) in _bones) (_real(p, a), _real(p, b))]
  ];
  final heads = [for (final p in poses) _real(p, BodyPoint.nose)];
  final xs = [for (final f in pts) for (final (a, b) in f) ...[a.$1, b.$1], for (final h in heads) h.$1];
  final ys = [for (final f in pts) for (final (a, b) in f) ...[a.$2, b.$2], for (final h in heads) h.$2];
  final minX = xs.reduce(math.min), maxX = xs.reduce(math.max), minY = ys.reduce(math.min), maxY = ys.reduce(math.max);
  final w = math.max(maxX - minX, 1e-6), h = math.max(maxY - minY, 1e-6);
  // Leave room for the head circle (radius 9) above and the floor below.
  final s = math.min(84 / h, 100 / w);
  const floor = 104.0;
  final cx = (minX + maxX) / 2;
  double fx(double x) => (60 + (x - cx) * s).clamp(-15, 135).toDouble();
  double fy(double y) => (floor - (maxY - y) * s).clamp(-15, 135).toDouble();
  double r1(double v) => (v * 10).roundToDouble() / 10;
  FigLine line(((double, double), (double, double)) b) => [r1(fx(b.$1.$1)), r1(fy(b.$1.$2)), r1(fx(b.$2.$1)), r1(fy(b.$2.$2))];

  // Which bones move: the largest change of direction across the keyframes.
  final moving = <int>{};
  for (var k = 0; k < _bones.length; k++) {
    double dir(int f) => math.atan2(pts[f][k].$2.$2 - pts[f][k].$1.$2, pts[f][k].$2.$1 - pts[f][k].$1.$1);
    var turn = 0.0;
    for (var f = 1; f < poses.length; f++) {
      var d = (dir(f) - dir(0)).abs();
      if (d > math.pi) d = 2 * math.pi - d;
      turn = math.max(turn, d * 180 / math.pi);
    }
    if (turn >= moveDegrees) moving.add(k);
  }
  if (moving.isEmpty) moving.add(_bones.length - 4); // right shin: something is always green
  final frames = [
    for (var f = 0; f < poses.length; f++)
      FigureFrame(
        head: [r1(fx(heads[f].$1)), r1(fy(heads[f].$2) - 2)],
        body: [for (var k = 0; k < _bones.length; k++) if (!moving.contains(k)) line(pts[f][k])],
        move: [for (var k = 0; k < _bones.length; k++) if (moving.contains(k)) line(pts[f][k])],
      ),
  ];
  final hold = [for (var i = 0; i < frames.length; i++) i == 0 ? 0.6 : 0.0];
  if (frames.length >= 3) hold[frames.length ~/ 2] = holdSeconds.clamp(0.3, 2.5).toDouble();
  if (frames.length == 2) hold[1] = holdSeconds.clamp(0.3, 2.5).toDouble();
  return Figure(scene: const FigureScene(ground: floor), frames: frames, hold: hold, tween: tweenSeconds.clamp(0.35, 2.0).toDouble(), rig: buildRig(frames));
}

/// Everything worked out from one recording, for the review form.
class RecordedExercise {
  const RecordedExercise(
      {required this.figure,
      required this.joint,
      required this.left,
      required this.angleMin,
      required this.angleMax,
      required this.holdSeconds,
      required this.seconds,
      required this.framesSeen,
      required this.framesKept,
      required this.view,
      required this.frames});
  final Figure figure;
  final Joint joint;
  final bool left;
  final int angleMin, angleMax, holdSeconds;
  final double seconds;
  final int framesSeen, framesKept;

  /// "side" or "front", from how wide the shoulders look against the trunk.
  final String view;

  /// The trimmed, smoothed frames (kept so the limits can be worked out again for another joint).
  final List<TimedPose> frames;

  /// Angle limits for [j] from the same recording.
  (int, int) limitsFor(Joint j) => angleLimits(frames, j, left);
}

(int, int) angleLimits(List<TimedPose> frames, Joint j, bool left) {
  final s = angleSeries(frames, j, left);
  if (s.isEmpty) return (0, 0);
  return (math.max(0, s.reduce(math.min).round()), s.reduce(math.max).round());
}

/// Why a recording cannot be used.
class RecordingProblem implements Exception {
  const RecordingProblem(this.reason);

  /// `too_short`, `nobody`, `no_movement`.
  final String reason;
  @override
  String toString() => 'RecordingProblem($reason)';
}

/// The whole pipeline: raw frames → figure, joint, limits. Throws [RecordingProblem].
RecordedExercise processRecording(List<TimedPose?> raw, {double minSeconds = 3}) {
  final seen = raw.whereType<TimedPose>().toList();
  if (seen.isEmpty) throw const RecordingProblem('nobody');
  final secs = (seen.last.at - seen.first.at).inMilliseconds / 1000;
  if (secs < minSeconds - 0.25) throw const RecordingProblem('too_short');
  final clean = cleanFrames(raw);
  if (clean.length < 8) throw const RecordingProblem('nobody');
  final smooth = smoothFrames(clean);
  final sug = suggestJoint(smooth);
  if (sug.range < 8) throw const RecordingProblem('no_movement');
  final angles = smoothSeries(angleSeries(smooth, sug.joint, sug.left));
  final (a, b) = trimIdle(angles);
  final kept = smooth.sublist(a, b + 1);
  final ka = angles.sublist(a, b + 1);
  final k = pickKeyframes(ka);
  final dt = kept.length > 1 ? (kept.last.at - kept.first.at).inMilliseconds / 1000 / (kept.length - 1) : 1 / 15;
  final hold = k.holdFrames * dt;
  final figure = figureFromPoses([for (final i in k.figureFrames) kept[i].pose],
      holdSeconds: hold < 0.3 ? 0.8 : hold, tweenSeconds: math.max(1, k.peak - k.start) * dt / 2);
  final (lo, hi) = angleLimits(kept, sug.joint, sug.left);
  final p = kept[k.start].pose;
  final shoulders = ((p[BodyPoint.leftShoulder]!.x - p[BodyPoint.rightShoulder]!.x) * p.aspect).abs();
  final trunk = (_real(p, _Pt.shoulderMid).$2 - _real(p, _Pt.hipMid).$2).abs();
  return RecordedExercise(
    figure: figure,
    joint: sug.joint,
    left: sug.left,
    angleMin: lo,
    angleMax: hi,
    holdSeconds: hold.round(),
    seconds: secs,
    framesSeen: raw.length,
    framesKept: kept.length,
    view: trunk > 0 && shoulders < 0.4 * trunk ? 'side' : 'front',
    frames: kept,
  );
}
