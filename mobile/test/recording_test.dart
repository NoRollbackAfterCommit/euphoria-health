import 'dart:math' as math;

import 'package:euphoria_health/device/pose.dart';
import 'package:euphoria_health/device/recording.dart';
import 'package:flutter_test/flutter_test.dart';

/// A recording at 15 frames a second of the knee moving between [rest] and [peak]:
/// still for [idle] seconds, then [reps] repetitions of [repSeconds], then still again.
List<TimedPose?> kneeRecording({double rest = 10, double peak = 90, double idle = 1, int reps = 2, double repSeconds = 2, Joint joint = Joint.knee}) {
  const fps = 15;
  final out = <TimedPose?>[];
  var t = 0;
  void add(double v) => out.add(TimedPose(Duration(milliseconds: (t++ * 1000 / fps).round()), syntheticPose(joint, v)));
  for (var i = 0; i < idle * fps; i++) {
    add(rest);
  }
  for (var r = 0; r < reps; r++) {
    final n = (repSeconds * fps).round();
    for (var i = 0; i < n; i++) {
      add(rest + (peak - rest) * (0.5 - 0.5 * math.cos(2 * math.pi * i / n)));
    }
  }
  for (var i = 0; i < idle * fps; i++) {
    add(rest);
  }
  return out;
}

void main() {
  test('moving average smooths jitter and keeps the ends', () {
    expect(smoothSeries([0, 10, 0, 10, 0], window: 3), [5, 10 / 3, 20 / 3, 10 / 3, 5]);
    expect(smoothSeries([4, 4, 4]), [4, 4, 4]);
    final frames = kneeRecording().whereType<TimedPose>().toList();
    final s = smoothFrames(frames);
    expect(s.length, frames.length);
    expect(Joint.knee.measure(s.first.pose), closeTo(10, 0.5));
  });

  test('idle start and end are trimmed', () {
    final angles = [for (var i = 0; i < 10; i++) 10.0, for (var i = 0; i < 20; i++) 10 + 80 * math.sin(math.pi * i / 20), for (var i = 0; i < 10; i++) 10.0];
    final (a, b) = trimIdle(angles, margin: 2);
    expect(a, inInclusiveRange(8, 11));
    expect(b, inInclusiveRange(28, 32));
    // Nothing moves: nothing to trim.
    expect(trimIdle([5, 5, 5, 5]), (0, 3));
  });

  test('keyframes: start, half way, the first peak, half way back', () {
    final angles = [
      for (var r = 0; r < 2; r++)
        for (var i = 0; i < 30; i++) 80 * (0.5 - 0.5 * math.cos(2 * math.pi * i / 30)) * (r == 0 ? 1 : 1.05)
    ];
    final k = pickKeyframes(angles);
    expect(k.start, 0);
    expect(k.peak, 15, reason: 'the first repetition, not the slightly bigger second one');
    expect(angles[k.up], closeTo(40, 10));
    expect(angles[k.down], closeTo(40, 10));
    expect(k.up, lessThan(k.peak));
    expect(k.down, greaterThan(k.peak));
    expect(k.back, inInclusiveRange(26, 32));
    expect(k.figureFrames, [k.start, k.up, k.peak, k.down]);
  });

  test('the joint that moves most is suggested', () {
    for (final j in [Joint.knee, Joint.hip, Joint.shoulder, Joint.elbow]) {
      final frames = smoothFrames(cleanFrames(kneeRecording(joint: j, rest: 10, peak: 80)));
      final s = suggestJoint(frames);
      expect(s.joint, j);
      expect(s.range, closeTo(70, 6));
    }
  });

  test('missing points are filled from the frame before; frames without a person are dropped', () {
    final raw = kneeRecording();
    final p = raw[5]!.pose;
    raw[5] = TimedPose(raw[5]!.at, BodyPose({...p.points}..remove(BodyPoint.leftWrist), aspect: p.aspect));
    raw[6] = null;
    final clean = cleanFrames(raw);
    expect(clean.length, raw.length - 1);
    expect(clean[5].pose[BodyPoint.leftWrist]!.x, raw[4]!.pose[BodyPoint.leftWrist]!.x);
  });

  test('a recording becomes a looping figure in the 120 box, with joint and limits', () {
    final r = processRecording(kneeRecording());
    expect(r.joint, Joint.knee);
    expect(r.angleMin, inInclusiveRange(8, 16));
    expect(r.angleMax, inInclusiveRange(84, 91));
    expect(r.figure.frames.length, 4);
    expect(r.framesKept, lessThan(r.framesSeen), reason: 'still start and end trimmed');
    expect(r.view, 'side');
    final f = r.figure;
    expect(f.frames.first.move, isNotEmpty, reason: 'the shins are the moving lines');
    expect(f.rig.order.length, f.frames.first.lines.length);
    final all = [for (final fr in f.frames) for (final s in fr.lines) ...s, for (final fr in f.frames) ...fr.head];
    expect(all.every((v) => v >= -15 && v <= 135), isTrue);
    final ys = [for (final fr in f.frames) for (final s in fr.lines) ...[s[1], s[3]]];
    expect(ys.reduce(math.max), closeTo(104, 0.2), reason: 'feet on the floor line');
    final height = ys.reduce(math.max) - ys.reduce(math.min);
    final xs = [for (final fr in f.frames) for (final s in fr.lines) ...[s[0], s[2]]];
    expect(math.max(height, xs.reduce(math.max) - xs.reduce(math.min)), greaterThan(60), reason: 'scaled up to the box');
    expect(f.duration, inInclusiveRange(1.5, 8));
    // The peak keyframe is held; the half-way ones pass through.
    expect(f.hold[2], greaterThan(0));
    expect(f.hold[1], 0);
    // Limits for another joint from the same frames.
    expect(r.limitsFor(Joint.hip).$2, closeTo(90, 2));
  });

  test('unusable recordings say why', () {
    expect(() => processRecording(kneeRecording(idle: 0.5, reps: 1, repSeconds: 1)), throwsA(isA<RecordingProblem>().having((p) => p.reason, 'reason', 'too_short')));
    expect(() => processRecording(kneeRecording(peak: 12)), throwsA(isA<RecordingProblem>().having((p) => p.reason, 'reason', 'no_movement')));
    expect(() => processRecording(List.filled(60, null)), throwsA(isA<RecordingProblem>().having((p) => p.reason, 'reason', 'nobody')));
  });
}
