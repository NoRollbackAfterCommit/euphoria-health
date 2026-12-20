import 'dart:math' as math;

/// Animated exercise figures: keyframes of a stick figure in a 120×120 box,
/// played 0 → 1 → … → last → 0 in a loop with holds and easing.
///
/// Library figures are in exercise_figures.g.dart, generated from
/// backend/library/figures.json (the one source the web portal and the GIF
/// endpoint use too); recorded exercises (`rec:<id>`) come from
/// GET /physio/exercises/{id}/figure in the same shape. The maths is the same as
/// backend/app/figures.py and web/src/modules/physio/figure.ts.

/// One line: x1, y1, x2, y2.
typedef FigLine = List<double>;

class FigureFrame {
  const FigureFrame({required this.head, required this.body, required this.move, this.prop = const [], this.ball, this.face});
  final List<double> head;
  final List<FigLine> body, move, prop;

  /// A ball or weight: cx, cy, r.
  final List<double>? ball;

  /// A light dot on the head (which way the face looks): dx, dy from the head centre.
  final List<double>? face;

  List<FigLine> get lines => [...body, ...move, ...prop];

  factory FigureFrame.fromJson(Map<String, dynamic> j) => FigureFrame(
        head: _nums(j['head']),
        body: _lines(j['body']),
        move: _lines(j['move']),
        prop: _lines(j['prop']),
        ball: j['ball'] == null ? null : _nums(j['ball']),
        face: j['face'] == null ? null : _nums(j['face']),
      );

  Map<String, dynamic> toJson() => {'head': head, 'body': body, 'move': move, 'prop': prop, 'ball': ball, 'face': face};
}

class FigureScene {
  const FigureScene({this.ground, this.chair = false, this.bed = false, this.box, this.arc});
  final double? ground;
  final bool chair, bed;

  /// A step, wall or table: x, y, width, height.
  final List<double>? box;

  /// Dashed movement arc: centre x, centre y, radius, start and end angle in degrees (clockwise, 0 = right).
  final List<double>? arc;

  factory FigureScene.fromJson(Map<String, dynamic> j) => FigureScene(
        ground: (j['ground'] as num?)?.toDouble(),
        chair: j['chair'] == true,
        bed: j['bed'] == true,
        box: j['box'] == null ? null : _nums(j['box']),
        arc: j['arc'] == null ? null : _nums(j['arc']),
      );

  Map<String, dynamic> toJson() => {
        if (ground != null) 'ground': ground,
        if (chair) 'chair': true,
        if (bed) 'bed': true,
        if (box != null) 'box': box,
        if (arc != null) 'arc': arc,
      };
}

/// Which line end each line hangs from (so limbs turn instead of shrinking).
class FigureRig {
  const FigureRig({required this.order, required this.pivot, required this.pin, this.head});
  final List<int> order;
  final List<(int, int)?> pivot;
  final List<bool> pin;
  final (int, int)? head;

  factory FigureRig.fromJson(Map<String, dynamic> j) => FigureRig(
        order: [for (final v in j['order'] as List) (v as num).toInt()],
        pivot: [for (final p in j['pivot'] as List) _pair(p)],
        pin: [for (final v in j['pin'] as List) v == true],
        head: _pair(j['head']),
      );

  static (int, int)? _pair(Object? v) => v is List && v.length == 2 ? ((v[0] as num).toInt(), (v[1] as num).toInt()) : null;

  Map<String, dynamic> toJson() => {
        'order': order,
        'pivot': [for (final p in pivot) p == null ? null : [p.$1, p.$2]],
        'pin': pin,
        'head': head == null ? null : [head!.$1, head!.$2],
      };

  @override
  bool operator ==(Object other) =>
      other is FigureRig && _eq(order, other.order) && _eq(pivot, other.pivot) && _eq(pin, other.pin) && head == other.head;

  @override
  int get hashCode => Object.hash(Object.hashAll(order), Object.hashAll(pivot), Object.hashAll(pin), head);

  @override
  String toString() => 'FigureRig(${toJson()})';
}

bool _eq<T>(List<T> a, List<T> b) => a.length == b.length && [for (var i = 0; i < a.length; i++) a[i] == b[i]].every((x) => x);

class Figure {
  const Figure({required this.scene, required this.frames, required this.hold, required this.tween, required this.rig});
  final FigureScene scene;
  final List<FigureFrame> frames;

  /// Seconds held at each keyframe.
  final List<double> hold;

  /// Seconds per transition between keyframes.
  final double tween;
  final FigureRig rig;

  /// A figure from the API; the rig is worked out here when it is missing.
  factory Figure.fromJson(Map<String, dynamic> j) {
    final frames = [for (final f in j['frames'] as List) FigureFrame.fromJson(Map<String, dynamic>.from(f as Map))];
    return Figure(
      scene: FigureScene.fromJson(Map<String, dynamic>.from((j['scene'] ?? const {}) as Map)),
      frames: frames,
      hold: _nums(j['hold']),
      tween: (j['tween'] as num).toDouble(),
      rig: j['rig'] == null ? buildRig(frames) : FigureRig.fromJson(Map<String, dynamic>.from(j['rig'] as Map)),
    );
  }

  Map<String, dynamic> toJson() => {'scene': scene.toJson(), 'frames': [for (final f in frames) f.toJson()], 'hold': hold, 'tween': tween, 'rig': rig.toJson()};

  /// Stretches between held keyframes: (start frame, number of transitions). Easing runs over a whole stretch.
  List<(int, int)> get legs {
    final n = frames.length;
    final stops = [for (var i = 0; i < n; i++) if (hold[i] > 0) i];
    if (stops.isEmpty) stops.add(0);
    return [
      for (var i = 0; i < stops.length; i++) (stops[i], ((stops[(i + 1) % stops.length] - stops[i]) % n) == 0 ? n : (stops[(i + 1) % stops.length] - stops[i]) % n)
    ];
  }

  /// Seconds for one loop.
  double get duration => legs.fold(0.0, (t, l) => t + hold[l.$1] + l.$2 * tween);

  /// The figure at [t] seconds.
  FigureFrame at(double t) {
    final n = frames.length, total = duration;
    if (n < 2 || total <= 0) return frames.first;
    var tm = t % total;
    final ls = legs;
    for (var i = 0; i < ls.length; i++) {
      final (s, m) = ls[i];
      if (tm < hold[s]) return frames[s];
      tm -= hold[s];
      final d = m * tween;
      if (tm < d || i == ls.length - 1) {
        final x = _ease(math.min(tm / d, 1.0)) * m;
        final k = math.min(x.floor(), m - 1);
        return interp(frames[(s + k) % n], frames[(s + k + 1) % n], x - k);
      }
      tm -= d;
    }
    return frames.first;
  }

  /// The pose a fraction [f] of the way from [a] to [b]: lines turn about the
  /// end they hang from (limbs keep their length), props and pinned ends slide,
  /// the head follows its line end.
  FigureFrame interp(FigureFrame a, FigureFrame b, double f) {
    final sa = a.lines, sb = b.lines;
    final nlimb = a.body.length + a.move.length;
    final out = List<FigLine?>.filled(sa.length, null);
    for (final k in rig.order) {
      final p = sa[k], q = sb[k], pv = rig.pivot[k];
      final (sx, sy) = pv != null ? _pt(out[pv.$1]!, pv.$2) : (_lerp(p[0], q[0], f), _lerp(p[1], q[1], f));
      double ex, ey;
      if (k >= nlimb || rig.pin[k]) {
        ex = _lerp(p[2], q[2], f);
        ey = _lerp(p[3], q[3], f);
      } else {
        final ax = p[2] - p[0], ay = p[3] - p[1], bx = q[2] - q[0], by = q[3] - q[1];
        final ta = math.atan2(ay, ax), tb = math.atan2(by, bx);
        var d = tb - ta;
        while (d > math.pi) {
          d -= 2 * math.pi;
        }
        while (d < -math.pi) {
          d += 2 * math.pi;
        }
        final t = ta + d * f, len = _lerp(math.sqrt(ax * ax + ay * ay), math.sqrt(bx * bx + by * by), f);
        ex = sx + math.cos(t) * len;
        ey = sy + math.sin(t) * len;
      }
      out[k] = [sx, sy, ex, ey];
    }
    List<double> head;
    if (rig.head case (final j, final e)?) {
      final (bx, by) = _pt(out[j]!, e);
      final pa = _pt(sa[j], e), pb = _pt(sb[j], e);
      head = [bx + _lerp(a.head[0] - pa.$1, b.head[0] - pb.$1, f), by + _lerp(a.head[1] - pa.$2, b.head[1] - pb.$2, f)];
    } else {
      head = [_lerp(a.head[0], b.head[0], f), _lerp(a.head[1], b.head[1], f)];
    }
    List<double>? mix(List<double>? x, List<double>? y) => x != null && y != null ? [for (var i = 0; i < x.length; i++) _lerp(x[i], y[i], f)] : x;
    final lines = out.cast<FigLine>();
    final nb = a.body.length, nm = a.move.length;
    return FigureFrame(
        head: head,
        body: lines.sublist(0, nb),
        move: lines.sublist(nb, nb + nm),
        prop: lines.sublist(nb + nm),
        ball: mix(a.ball, b.ball),
        face: mix(a.face, b.face));
  }
}

const joinPx = 3.0, headReachPx = 16.0;

/// Which line end each line follows: the same rules as backend/app/figures.py
/// build_rig (a test compares them on every library figure).
FigureRig buildRig(List<FigureFrame> frames) {
  final segs = [for (final f in frames) f.lines];
  final n = segs.first.length;
  bool coincide(int k, int j, int e) => segs.every((s) => _dist(_pt(s[k], 0), _pt(s[j], e)) <= joinPx);
  bool still(int k, int e) => segs.every((s) => _dist(_pt(s[k], e), _pt(segs.first[k], e)) <= 0.01);
  final pivot = List<(int, int)?>.filled(n, null);
  final order = <int>[];
  final done = <int>{};
  while (order.length < n) {
    var added = false;
    for (var k = 0; k < n; k++) {
      if (done.contains(k)) continue;
      for (final j in List.of(order)) {
        final hit = coincide(k, j, 1) ? 1 : (coincide(k, j, 0) ? 0 : null);
        if (hit != null) {
          pivot[k] = (j, hit);
          order.add(k);
          done.add(k);
          added = true;
          break;
        }
      }
    }
    if (added) continue;
    final rest = [for (var k = 0; k < n; k++) if (!done.contains(k)) k];
    var root = rest.where((k) => still(k, 0)).firstOrNull;
    root ??= rest.where((k) => !rest.any((j) => j != k && (coincide(k, j, 0) || coincide(k, j, 1)))).firstOrNull ?? rest.first;
    order.add(root);
    done.add(root);
  }
  final pin = [for (var k = 0; k < n; k++) still(k, 1)];
  final nlimb = frames.first.body.length + frames.first.move.length;
  (int, int)? head;
  double? best;
  for (var k = 0; k < nlimb; k++) {
    for (final e in const [0, 1]) {
      final ds = [for (var i = 0; i < frames.length; i++) _dist((frames[i].head[0], frames[i].head[1]), _pt(segs[i][k], e))];
      if (ds.reduce(math.max) > headReachPx) continue;
      final mean = ds.fold(0.0, (a, b) => a + b) / ds.length;
      if (best == null || mean < best) {
        head = (k, e);
        best = mean;
      }
    }
  }
  return FigureRig(order: order, pivot: pivot, pin: pin, head: head);
}

double _lerp(double a, double b, double f) => a + (b - a) * f;
double _ease(double u) => 0.5 - 0.5 * math.cos(math.pi * u);
(double, double) _pt(List<double> s, int e) => e == 0 ? (s[0], s[1]) : (s[2], s[3]);
double _dist((double, double) p, (double, double) q) {
  final dx = p.$1 - q.$1, dy = p.$2 - q.$2;
  return math.sqrt(dx * dx + dy * dy);
}

List<double> _nums(Object? v) => [for (final x in (v as List? ?? const [])) (x as num).toDouble()];
List<FigLine> _lines(Object? v) => [for (final s in (v as List? ?? const [])) _nums(s)];
