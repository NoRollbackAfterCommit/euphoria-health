import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;

import 'package:euphoria_health/ui/core/widgets/exercise_figure.dart';
import 'package:euphoria_health/ui/core/widgets/exercise_figures.g.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// backend/library/figures.json: the one source of the figures (web, phone, GIF).
Map<String, dynamic> source() => jsonDecode(File('../backend/library/figures.json').readAsStringSync()) as Map<String, dynamic>;

double len(List<double> s) => math.sqrt(math.pow(s[2] - s[0], 2) + math.pow(s[3] - s[1], 2));

void main() {
  test('the phone has the same figures as backend/library/figures.json (regenerate: python -m app.figures gen)', () {
    final src = source();
    final figs = src['figures'] as Map<String, dynamic>;
    expect(libraryFigures.keys.toSet(), figs.keys.toSet());
    expect(figuresVersion, src['version']);
    for (final MapEntry(:key, :value) in figs.entries) {
      final f = libraryFigures[key]!;
      final keys = (value as Map<String, dynamic>)['keys'] as List;
      expect(f.frames.length, 1 + keys.length, reason: key);
      expect(f.frames.first.head, [for (final v in (value['pose'] as Map)['head'] as List) (v as num).toDouble()], reason: key);
    }
  });

  test('every drawing key the exercise library uses has a figure', () {
    final pack = jsonDecode(File('../backend/library/packs/exercises.json').readAsStringSync()) as Map<String, dynamic>;
    final keys = {for (final i in pack['items'] as List) ((i as Map)['properties'] as Map)['drawing_key'] as String};
    expect(libraryFigures.keys.toSet().containsAll(keys), isTrue, reason: '${keys.difference(libraryFigures.keys.toSet())}');
    expect(libraryFigures.length, 44);
  });

  test('the rig worked out on the phone is the server one, for every library figure', () {
    for (final MapEntry(:key, value: f) in libraryFigures.entries) {
      expect(buildRig(f.frames), f.rig, reason: key);
    }
  });

  test('playback: still drawing first, limbs keep their length, the loop closes', () {
    for (final MapEntry(:key, value: f) in libraryFigures.entries) {
      if (f.hold.first > 0) expect(identical(f.at(0), f.frames.first), isTrue, reason: key);
      expect(f.duration, inInclusiveRange(1.5, 6), reason: key);
      for (var i = 0; i < 24; i++) {
        final p = f.at(i * f.duration / 24);
        expect(p.move.length, f.frames.first.move.length, reason: key);
        for (final s in [...p.body, ...p.move]) {
          for (final v in s) {
            expect(v.isFinite && v > -25 && v < 145, isTrue, reason: key);
          }
        }
      }
    }
    final k = libraryFigures['knee_bend']!;
    final a = k.frames[0].move[0], b = k.frames[1].move[0];
    final mid = k.at(k.hold[0] + k.tween / 2).move[0];
    expect(mid[0], closeTo(a[0], 1e-9));
    expect(len(mid), closeTo((len(a) + len(b)) / 2, 0.01));
  });

  test('figures read from the API come back the same', () {
    final f = libraryFigures['shoulder_rotation']!;
    final back = Figure.fromJson(jsonDecode(jsonEncode(f.toJson())) as Map<String, dynamic>);
    expect(back.rig, f.rig);
    expect(back.frames.length, f.frames.length);
    expect(back.at(1.1).move.first, f.at(1.1).move.first);
    // A figure without a rig gets one.
    final noRig = f.toJson()..remove('rig');
    expect(Figure.fromJson(noRig).rig, f.rig);
  });

  testWidgets('figures paint for every key, an unknown key and a recorded figure', (tester) async {
    await tester.pumpWidget(Directionality(
        textDirection: TextDirection.ltr,
        child: Wrap(children: [
          for (final k in [...libraryFigures.keys, 'not_a_key', 'rec:123', null]) ExerciseFigure(drawing: k, size: 40),
          ExerciseFigure(figure: libraryFigures['squat'], size: 120),
        ])));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.byType(ExerciseFigure), findsNWidgets(libraryFigures.length + 4));
    expect(tester.takeException(), isNull);
  });

  testWidgets('large figures play and pause on tap; still when animations are off', (tester) async {
    await tester.pumpWidget(const Directionality(textDirection: TextDirection.ltr, child: Center(child: ExerciseFigure(drawing: 'knee_bend', size: 200))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(tester.hasRunningAnimations, isTrue);
    await tester.tap(find.byType(ExerciseFigure));
    await tester.pump();
    expect(tester.hasRunningAnimations, isFalse);
    await tester.tap(find.byType(ExerciseFigure));
    await tester.pump();
    expect(tester.hasRunningAnimations, isTrue);

    await tester.pumpWidget(const MediaQuery(
        data: MediaQueryData(disableAnimations: true),
        child: Directionality(textDirection: TextDirection.ltr, child: Center(child: ExerciseFigure(drawing: 'knee_bend', size: 200)))));
    await tester.pump();
    expect(tester.hasRunningAnimations, isFalse);
  });
}
