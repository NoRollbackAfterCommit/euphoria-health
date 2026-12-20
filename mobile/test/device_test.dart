import 'dart:typed_data';

import 'package:euphoria_health/device/app_lock.dart';
import 'package:euphoria_health/device/document_camera.dart';
import 'package:euphoria_health/device/pose.dart';
import 'package:euphoria_health/device/push.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;

/// Fixture: ML Kit-style landmarks of a seated person seen from the side
/// (normalised, 3:4 portrait image), knee bent to a right angle.
BodyPose seatedRightAngle({double likelihood = 0.98, double ankleY = 0.75}) => BodyPose({
      BodyPoint.leftShoulder: Landmark(0.38, 0.28, likelihood),
      BodyPoint.leftHip: Landmark(0.38, 0.55, likelihood),
      BodyPoint.leftKnee: Landmark(0.38 + 0.2 / 0.75, 0.55, likelihood),
      BodyPoint.leftAnkle: Landmark(0.38 + 0.2 / 0.75, ankleY, likelihood),
      BodyPoint.rightKnee: const Landmark(0.5, 0.5, 0.1), // hidden side
    }, aspect: 0.75);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('pose angles', () {
    test('interior angle from landmarks respects the image aspect', () {
      final pose = seatedRightAngle();
      expect(pose.angle(BodyPoint.leftHip, BodyPoint.leftKnee, BodyPoint.leftAnkle), closeTo(90, 0.01));
      expect(Joint.knee.measure(pose), closeTo(90, 0.01), reason: 'knee bend = 180 − 90');
      expect(Joint.hip.measure(pose), closeTo(90, 0.01), reason: 'sitting = hip flexed 90°');
    });

    test('"both" sides measures the side the camera sees best', () {
      expect(Joint.knee.leftSide(seatedRightAngle()), isTrue);
      expect(Joint.knee.leftSide(seatedRightAngle(), 'right'), isFalse);
    });

    test('exercise keys map to joints', () {
      expect(Joint.forExercise('heel_slide'), Joint.knee);
      expect(Joint.forExercise('straight_leg_raise'), Joint.hip);
      expect(Joint.forExercise('arm_raise_side'), Joint.shoulder);
      expect(Joint.forExercise('ankle_pump'), Joint.ankle);
    });

    test('the exercise\'s joints_measured decides first; the key mapping is the fallback', () {
      expect(Joint.forExercise('heel_slide', joints: ['hip']), Joint.hip);
      expect(Joint.forExercise('anything', joints: ['Shoulder', 'elbow']), Joint.shoulder);
      expect(Joint.forExercise('ankle_pump', joints: ['wrist', 'spine']), Joint.ankle, reason: 'wrist and spine are not camera joints');
      expect(Joint.forExercise('rec_new_one', joints: ['neck']), Joint.knee);
      expect(Joint.byName('elbow'), Joint.elbow);
      expect(Joint.byName('neck'), isNull);
    });

    test('synthetic poses round-trip through the measurement for every joint', () {
      for (final j in Joint.values) {
        for (final v in [0.0, 30.0, if (j != Joint.ankle) 95.0 else 45.0]) {
          expect(j.measure(syntheticPose(j, v)), closeTo(v, 0.5), reason: '$j at $v');
        }
      }
    });
  });

  group('in view', () {
    test('ok, feet out, nobody', () {
      final knee = Joint.knee.points(true);
      expect(viewState(seatedRightAngle(), knee), ViewState.ok);
      expect(viewState(seatedRightAngle(ankleY: 1.05), knee), ViewState.feetOut);
      expect(viewState(seatedRightAngle(likelihood: 0.2), knee), ViewState.nobody);
      expect(viewState(null, knee), ViewState.nobody);
      expect(viewState(syntheticPose(Joint.knee, 40), wholeBody), ViewState.ok);
    });
  });

  group('rep counting', () {
    Duration ms(int t) => Duration(milliseconds: t);

    test('counts a rep once on the way back, with peak and hold', () {
      final c = RepCounter(target: 90, smoothing: 1);
      var t = 0;
      Rep? last;
      for (final a in [5, 30, 60, 80, 92, 95, 90, 60, 20, 5]) {
        last = c.add(a.toDouble(), ms(t += 100)) ?? last;
      }
      expect(c.reps, hasLength(1));
      expect(last!.peak, 95);
      expect(last.holdMs, 500, reason: 'from first frame ≥ 85 % of target (t=400) to release (t=900)');
    });

    test('jitter around a threshold does not double count (hysteresis)', () {
      final c = RepCounter(target: 100, smoothing: 1);
      var t = 0;
      for (final a in [0, 86, 84, 87, 83, 88, 50, 36, 34, 36, 30, 10]) {
        c.add(a.toDouble(), ms(t += 100));
      }
      expect(c.reps, hasLength(1));
    });

    test('not reaching the target is not a rep', () {
      final c = RepCounter(target: 110, smoothing: 1);
      for (final a in [0, 50, 80, 90, 40, 0]) {
        c.add(a.toDouble(), Duration.zero);
      }
      expect(c.reps, isEmpty);
    });

    test('fixture landmarks through measure + counter', () {
      final c = RepCounter(target: 95);
      var t = 0;
      for (var cycle = 0; cycle < 3; cycle++) {
        for (final v in [0, 20, 50, 80, 98, 100, 98, 70, 30, 5, 0, 0]) {
          c.add(Joint.knee.measure(syntheticPose(Joint.knee, v.toDouble()))!, Duration(milliseconds: t += 66));
        }
      }
      expect(c.reps, hasLength(3));
      expect(c.reps.first.peak, inInclusiveRange(85, 100));
    });

    test('decreasing targets work too (rest above target)', () {
      final c = RepCounter(target: 20, rest: 90, smoothing: 1);
      for (final a in [90, 60, 22, 18, 50, 85]) {
        c.add(a.toDouble(), Duration.zero);
      }
      expect(c.reps.single.peak, 18);
    });
  });

  group('document photo checks', () {
    Uint8List page({required bool sharp, int paper = 235, int table = 60}) {
      final im = img.Image(width: 320, height: 420);
      img.fill(im, color: img.ColorRgb8(table, table, table));
      img.fillRect(im, x1: 40, y1: 50, x2: 280, y2: 370, color: img.ColorRgb8(paper, paper, paper));
      for (var y = 80; y < 340; y += 14) {
        img.fillRect(im, x1: 60, y1: y, x2: 260, y2: y + 4, color: img.ColorRgb8(20, 20, 20));
      }
      return img.encodePng(sharp ? im : img.gaussianBlur(im, radius: 6));
    }

    test('a flat, sharp page passes', () {
      final q = assessPhoto(page(sharp: true))!;
      expect(q.sharp, isTrue, reason: 'sharpness ${q.sharpness}');
      expect(q.edgesFound, isTrue);
      expect(q.ok, isTrue);
    });

    test('a blurred page fails the blur check (A07)', () {
      final q = assessPhoto(page(sharp: false))!;
      expect(q.sharp, isFalse, reason: 'sharpness ${q.sharpness}');
      expect(q.checks.first, {'label': 'The print is blurred', 'passed': false});
    });

    test('a page filling the frame has no edges; a dark photo fails light', () {
      final full = img.Image(width: 200, height: 260);
      img.fill(full, color: img.ColorRgb8(30, 30, 30));
      expect(assessPhoto(img.encodePng(full))!.lit, isFalse);
      expect(assessPhoto(page(sharp: true, table: 240, paper: 250))!.edgesFound, isFalse);
    });

    test('undecodable bytes give null', () => expect(assessPhoto(Uint8List(16)), isNull));
  });

  test('push messages lead to their screen', () {
    expect(routeFor({'module': 'eldercare', 'kind': 'fall', 'alert_id': 7}), '/eldercare/alert/7');
    expect(routeFor({'route': '/claims/documents'}), '/claims/documents');
    expect(routeFor({'module': 'reports'}), isNull);
    expect(isFallAlert({'module': 'eldercare', 'kind': 'fall'}), isTrue);
  });

  test('app lock asks again only when enabled and supported', () async {
    final lock = _FakeLock();
    var enabled = false;
    final c = AppLockController(lock, enabled: () => enabled);
    await c.start();
    expect(c.locked, isFalse);
    enabled = true;
    lock.answer = false;
    c.lockIfEnabled();
    await Future<void>.delayed(Duration.zero);
    expect(c.locked, isTrue, reason: 'failed unlock keeps it locked');
    lock.answer = true;
    await c.unlock();
    expect(c.locked, isFalse);
    expect(lock.asked, 2);
    c.dispose();
  });
}

class _FakeLock implements AppLock {
  bool answer = true;
  int asked = 0;
  @override
  Future<bool> available() async => true;
  @override
  Future<bool> authenticate(String reason) async {
    asked++;
    return answer;
  }
}
