import 'dart:typed_data';

import '../../device/pose.dart';
import '../../ui/core/i18n.dart';
import '../../ui/core/widgets/figure_anim.dart';
import '../services/outbox.dart';
import 'repository.dart';

export '../services/outbox.dart' show Delivery;

/// One exercise in today's programme.
class PhysioExercise {
  PhysioExercise(
      {required this.id,
      required this.name,
      required this.sets,
      required this.reps,
      this.key = '',
      this.drawing = '',
      this.side = 'both',
      this.hold = 0,
      this.target = 90,
      this.changed = false,
      this.done = false,
      this.exerciseId = '',
      this.joints = const [],
      this.gifUrl = '',
      this.camera = ''});
  final String id;

  /// physio.exercise_setting.camera_position, e.g. "Side, hip height, 2 m" (empty when not set).
  final String camera;

  /// physio.exercise.id (the programme row is [id]).
  final String exerciseId;

  /// physio.exercise.joints_measured: the first one the camera can measure decides the joint ([joint]).
  final List<String> joints;

  /// Signed link to the animated GIF (opens without signing in), relative to the server.
  final String gifUrl;

  /// The joint the camera measures for this exercise.
  Joint get joint => Joint.forExercise(key, joints: joints);

  /// physio.exercise.key (decides the joint measured) and the side to watch.
  final String key, side;

  /// physio.exercise.drawing_key: the line figure shown for it (ExerciseFigure).
  final String drawing;
  final L name;
  final int sets, reps, hold, target;
  final bool changed;
  bool done;
}

/// The session in progress, kept in memory while the patient moves between
/// set-up, exercise and rest screens. Only numbers are kept — never video.
class PhysioSession {
  PhysioSession(this.exercises);
  final List<PhysioExercise> exercises;
  /// Server id, once the server has created the session.
  String? id;

  /// Set when the session was created offline: the outbox creates it later and
  /// its sets refer to it as `@ref:<localRef>` until then.
  String? localRef;

  /// Started from bundled sample exercises (no programme from the server, for
  /// example signed in as staff): counted on the phone but never sent.
  bool practice = false;
  int index = 0, setNo = 1, repsCounted = 0, repsPlanned = 0, bestAngle = 0;
  final DateTime started = DateTime.now();

  PhysioExercise get current => exercises[index];
  bool get lastSet => setNo >= current.sets;
  bool get lastExercise => index >= exercises.length - 1;
  int get minutes => DateTime.now().difference(started).inMinutes.clamp(1, 600);
}

/// Physio for the patient's phone (A01–A09). Pose estimation runs on the phone;
/// only angles and counts are uploaded. API: docs/api/physio.md (/physio/me/...).
class PhysioRepository extends Repository {
  PhysioRepository(super.api, super.outbox);

  PhysioSession? session;
  String physio = 'Debjani Mitra';

  // ------------------------------------------------------------------ A01
  Future<Loaded<Json>> today() => fetch('/physio/me/today', demoToday(), parse: (j) {
        final m = asJson(j);
        final msg = m.mOrNull('new_message');
        final prog = m.m('programme');
        if (prog.s('prescribed_by').isNotEmpty) physio = prog.s('prescribed_by');
        return {
          'state': m.s('state', 'due'),
          'physio': physio,
          'exercises': [
            for (final e in m.l('exercises'))
              PhysioExercise(
                id: e.s('programme_exercise_id'),
                key: e.s('key'),
                exerciseId: e.s('exercise_id'),
                joints: [for (final j in (e['joints_measured'] as List? ?? const [])) '$j'],
                gifUrl: e.s('gif_url'),
                camera: e.s('camera_position'),
                drawing: e.s('drawing_key'),
                side: e.s('side', 'both'),
                name: L(e.s('name'), e.s('name_bn', e.s('name'))),
                sets: e.i('sets', 2),
                reps: e.i('repetitions', 10),
                hold: e.i('hold_seconds'),
                target: e.i('target_angle', 90),
                changed: e.b('changed'),
                done: e.b('done_today'),
              )
          ],
          'message': msg == null ? null : {'id': msg.s('id'), 'body': L(msg.s('body'), msg.s('body_bn', msg.s('body')))},
        };
      });

  static Json demoToday() => {
        'state': 'due',
        'physio': 'Debjani Mitra',
        'exercises': [
          PhysioExercise(id: 'pe-1', key: 'ankle_pump', drawing: 'ankle_pump', name: const L('Ankle pumps', 'গোড়ালি ওঠানো-নামানো', 'टखना ऊपर-नीचे'), sets: 2, reps: 15, target: 30),
          PhysioExercise(id: 'pe-2', key: 'knee_bend_seated', drawing: 'knee_bend', name: const L('Seated knee bend', 'বসে হাঁটু ভাঁজ', 'बैठकर घुटना मोड़ना'), sets: 3, reps: 10, target: 110),
          PhysioExercise(id: 'pe-3', key: 'heel_slide', drawing: 'heel_slide', name: const L('Heel slides', 'গোড়ালি টেনে হাঁটু ভাঁজ', 'एड़ी खींचकर घुटना मोड़ना'), sets: 2, reps: 10, target: 95, changed: true),
          PhysioExercise(id: 'pe-4', key: 'straight_leg_raise', drawing: 'leg_raise', name: const L('Straight leg raise', 'পা সোজা রেখে তোলা', 'पैर सीधा रखकर उठाना'), sets: 2, reps: 10, target: 45),
        ],
        'message': {'id': 'm-1', 'body': const L('Fewer exercises from today', 'আজ থেকে ব্যায়াম একটু কম', 'आज से व्यायाम थोड़ा कम')},
      };

  // ------------------------------------------------------------------ session
  Future<PhysioSession> startSession(List<PhysioExercise> exercises, {bool live = true}) async {
    final todo = exercises.where((e) => !e.done).toList();
    final s = PhysioSession(todo.isEmpty ? exercises : todo)..practice = !live;
    // Demo: start on the changed exercise so the knee-bend screen shows first.
    final changed = s.exercises.indexWhere((e) => e.changed);
    if (!online) s.index = changed < 0 ? 0 : changed;
    session = s;
    if (s.practice) return s;
    s.id = await attempt(() async => '${asJson(await api.post('/physio/me/sessions', {'started_at': DateTime.now().toUtc().toIso8601String()}))['id']}', null);
    return s;
  }

  PhysioSession ensureSession() => session ??= (PhysioSession((demoToday()['exercises'] as List).cast<PhysioExercise>())
    ..index = 2
    ..practice = true);

  /// Uploads one set: numbers only (peak angle and hold per rep), never video.
  Future<bool> uploadSet(List<Rep> reps) async {
    final s = ensureSession();
    s.repsCounted += reps.length;
    s.repsPlanned += s.current.reps;
    for (final r in reps) {
      if (r.peak > s.bestAngle) s.bestAngle = r.peak;
    }
    if (s.practice) return false;
    final body = {
      'programme_exercise_id': s.current.id,
      'set_no': s.setNo,
      'repetitions': [
        for (final (i, r) in reps.indexed) {'rep_no': i + 1, 'peak_angle': r.peak, 'hold_ms': r.holdMs, 'within_limits': r.peak <= s.current.target + 15},
      ],
    };
    if (s.id == null) {
      // No session on the server yet: queue the session, then this set after it.
      await outbox.queue('POST', '${await _offlineSessionPath(s)}/sets', body, 'Exercise set');
      return false;
    }
    return outbox.send('POST', '/physio/me/sessions/${s.id}/sets', body, label: 'Exercise set');
  }

  /// Queues "create session" once (with the time it really started) and
  /// returns the session path the later outbox items use.
  Future<String> _offlineSessionPath(PhysioSession s) async {
    if (s.localRef == null) {
      s.localRef = 'physio-session-${s.started.microsecondsSinceEpoch}';
      await outbox.queue('POST', '/physio/me/sessions', {'started_at': s.started.toUtc().toIso8601String()}, 'Exercise session',
          localRef: s.localRef);
    }
    return '/physio/me/sessions/@ref:${s.localRef}';
  }

  /// Moves to the next set or exercise. Returns false when everything is done.
  bool advance() {
    final s = ensureSession();
    if (!s.lastSet) {
      s.setNo++;
      return true;
    }
    s.current.done = true;
    if (s.lastExercise) return false;
    s.index++;
    s.setNo = 1;
    return true;
  }

  /// Sends the end of the session. Null for a practice session (nothing is sent).
  Future<Delivery?> finish(int pain, String difficulty, {String status = 'completed'}) async {
    final s = session;
    final body = {'pain_score': pain, 'difficulty': difficulty, 'status': status};
    session = null;
    if (s == null || s.practice) return null;
    if (s.id == null) {
      // The session could not be created on the server just now: queue it with its sets.
      await outbox.queue('POST', '${await _offlineSessionPath(s)}/done', body, 'Session done');
      return Delivery.queued;
    }
    return outbox.deliver('POST', '/physio/me/sessions/${s.id}/done', body, label: 'Session done');
  }

  // ------------------------------------------------------------------ A07
  Future<Loaded<Json>> progress() => fetch('/physio/me/progress', demoProgress, parse: (j) {
        final m = asJson(j);
        final weeks = m.l('weeks');
        if (weeks.isEmpty) return demoProgress;
        final tw = weeks.last;
        return {
          'angles': [for (final w in weeks) w.i('best_angle')],
          'done': tw.i('sessions_done'),
          'planned': tw.i('sessions_planned', 6),
          'target': m.i('target_angle', 110),
          'days': [for (var i = 0; i < 6; i++) i < tw.i('sessions_done')],
          'review_day': L(m.s('review_day', 'Friday'), m.s('review_day_bn', 'শুক্রবার')),
          'next_review': '2026-12-25',
          'enough': m.b('enough_data'),
        };
      });

  static final Json demoProgress = {
    'angles': [74, 83, 95, 94],
    'done': 4,
    'planned': 6,
    'target': 110,
    'days': [true, true, false, true, true, false],
    'review_day': const L('Friday', 'শুক্রবার', 'शुक्रवार'),
    'next_review': '2026-12-25',
    'enough': true,
  };

  // ------------------------------------------------------------------ A08
  Future<Loaded<Json>> latestMessage() => fetch('/physio/me/messages', demoMessage, parse: (j) {
        final m = asJson(j);
        final items = m.l('items');
        if (items.isEmpty) return demoMessage;
        final i = items.first;
        return {
          'id': i.s('id'),
          'from': i.s('from_name', physio),
          'body': L(i.s('body'), i.s('body_bn', i.s('body'))),
          'sent_at': i.s('sent_at'),
          'changes': [
            for (final c in m.l('changes'))
              {'name': L(c.s('en'), c.s('bn', c.s('en'))), 'change': c.b('paused') ? const L('Paused for now', 'আপাতত বন্ধ', 'अभी बंद') : const L('Updated', 'বদলেছে', 'बदला')}
          ],
          'phone': m.s('clinic_phone', '[PHONE]'),
        };
      });

  static final Json demoMessage = {
    'id': 'm-1',
    'from': 'Debjani Mitra',
    'body': const L(
      'Mitali Das, your pain was higher yesterday, so I have reduced the exercises a little. I will call you this afternoon.',
      'মিতালী দাস, কাল ব্যথা বেশি ছিল, তাই ব্যায়াম একটু কমালাম। আজ বিকেলে আমি ফোন করব।',
      'मिताली दास, कल दर्द ज़्यादा था, इसलिए व्यायाम थोड़ा कम किया है। आज शाम मैं फ़ोन करूँगी।',
    ),
    'sent_at': const L('Today 10:15 am', 'আজ সকাল ১০টা ১৫', 'आज सुबह 10:15'),
    'changes': [
      {'name': const L('Heel slides', 'গোড়ালি টেনে হাঁটু ভাঁজ', 'एड़ी खींचकर घुटना मोड़ना'), 'change': const L('Now 2 sets instead of 3', '৩ সেটের বদলে এখন ২ সেট', '3 की जगह अब 2 सेट')},
      {'name': const L('Sit to stand from a chair', 'চেয়ার থেকে ওঠা-বসা', 'कुर्सी से उठना-बैठना'), 'change': const L('Paused for now', 'আপাতত বন্ধ', 'अभी बंद')},
    ],
    'phone': '[PHONE]',
  };

  // ------------------------------------------------------------------ animated figures
  final _figures = <String, Figure>{};

  /// The figure of a recorded exercise (`rec:<id>`) from the server;
  /// null for library drawings (the app has those) or when it cannot be fetched.
  Future<Figure?> recordedFigure(String drawing) async {
    if (!drawing.startsWith('rec:')) return null;
    final id = drawing.substring(4);
    if (_figures[id] case final f?) return f;
    final r = await fetch<Figure?>('/physio/exercises/$id/figure', null, parse: (j) => Figure.fromJson(asJson(j).m('figure')));
    if (r.data case final f?) _figures[id] = f;
    return r.data;
  }

  /// A server path ("/api/...") as a full link.
  String absoluteUrl(String path) => path.startsWith('http') ? path : '${api.baseUrl.replaceFirst(RegExp(r'/api$'), '')}$path';

  /// The animated GIF of an exercise, to open or share (WhatsApp, print). The
  /// server's signed link when there is one, else the public library figure.
  String gifUrl(PhysioExercise e) => absoluteUrl(e.gifUrl.isNotEmpty
      ? e.gifUrl
      : '/api/library/figures/${e.drawing.isEmpty || e.drawing.startsWith('rec:') ? 'generic' : e.drawing}.gif');

  /// Downloads an exercise GIF to share as a file; null when it cannot be had
  /// (offline, server error, or the answer is not a GIF).
  Future<Uint8List?> gifBytes(String url) async {
    try {
      final b = await api.download(url);
      // "GIF87a" / "GIF89a"
      final isGif = b.length > 6 && b[0] == 0x47 && b[1] == 0x49 && b[2] == 0x46 && b[3] == 0x38;
      return isGif ? b : null;
    } catch (_) {
      return null;
    }
  }

  // ------------------------------------------------------------------ record a new exercise (staff)
  /// Sends a recorded exercise (stick-figure keyframes and numbers only, never
  /// video). It becomes a draft until a physiotherapist approves it on the web.
  /// Null when it could not be sent now: it then waits in the outbox.
  Future<Json?> saveRecorded(Json body) => postOrQueue('/physio/exercises/recorded', body, 'Recorded exercise');

  Future<bool> markRead(String id) => id.startsWith('m-') ? Future.value(false) : act('POST', '/physio/me/messages/$id/read', {}, 'Message read');
}
