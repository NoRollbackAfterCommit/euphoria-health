import '../../device/pose.dart';
import '../../ui/core/i18n.dart';
import 'repository.dart';

/// One exercise in today's programme.
class PhysioExercise {
  PhysioExercise({required this.id, required this.name, required this.sets, required this.reps, this.key = '', this.side = 'both', this.hold = 0, this.target = 90, this.changed = false, this.done = false});
  final String id;

  /// physio.exercise.key (decides the joint measured) and the side to watch.
  final String key, side;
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
        final m = Map<String, dynamic>.from(j as Map);
        final msg = m['new_message'] is Map ? Map<String, dynamic>.from(m['new_message'] as Map) : null;
        final prog = m['programme'] is Map ? Map<String, dynamic>.from(m['programme'] as Map) : <String, dynamic>{};
        if (prog.s('prescribed_by').isNotEmpty) physio = prog.s('prescribed_by');
        return {
          'state': m.s('state', 'due'),
          'physio': physio,
          'exercises': [
            for (final e in m.l('exercises'))
              PhysioExercise(
                id: e.s('programme_exercise_id'),
                key: e.s('key'),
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
          PhysioExercise(id: 'pe-1', key: 'ankle_pump', name: const L('Ankle pumps', 'গোড়ালি ওঠানো-নামানো', 'टखना ऊपर-नीचे'), sets: 2, reps: 15, target: 30),
          PhysioExercise(id: 'pe-2', key: 'knee_bend_seated', name: const L('Seated knee bend', 'বসে হাঁটু ভাঁজ', 'बैठकर घुटना मोड़ना'), sets: 3, reps: 10, target: 110),
          PhysioExercise(id: 'pe-3', key: 'heel_slide', name: const L('Heel slides', 'গোড়ালি টেনে হাঁটু ভাঁজ', 'एड़ी खींचकर घुटना मोड़ना'), sets: 2, reps: 10, target: 95, changed: true),
          PhysioExercise(id: 'pe-4', key: 'straight_leg_raise', name: const L('Straight leg raise', 'পা সোজা রেখে তোলা', 'पैर सीधा रखकर उठाना'), sets: 2, reps: 10, target: 45),
        ],
        'message': {'id': 'm-1', 'body': const L('Fewer exercises from today', 'আজ থেকে ব্যায়াম একটু কম', 'आज से व्यायाम थोड़ा कम')},
      };

  // ------------------------------------------------------------------ session
  Future<PhysioSession> startSession(List<PhysioExercise> exercises) async {
    final todo = exercises.where((e) => !e.done).toList();
    final s = PhysioSession(todo.isEmpty ? exercises : todo);
    // Demo: start on the changed exercise so the knee-bend screen shows first.
    final changed = s.exercises.indexWhere((e) => e.changed);
    if (!online) s.index = changed < 0 ? 0 : changed;
    session = s;
    if (online) {
      try {
        final r = Map<String, dynamic>.from(await api.post('/physio/me/sessions', {'started_at': DateTime.now().toUtc().toIso8601String()}) as Map);
        s.id = '${r['id']}';
      } catch (_) {}
    }
    return s;
  }

  PhysioSession ensureSession() => session ??= (PhysioSession((demoToday()['exercises'] as List).cast<PhysioExercise>())..index = 2);

  /// Uploads one set: numbers only (peak angle and hold per rep), never video.
  Future<bool> uploadSet(List<Rep> reps) async {
    final s = ensureSession();
    s.repsCounted += reps.length;
    s.repsPlanned += s.current.reps;
    for (final r in reps) {
      if (r.peak > s.bestAngle) s.bestAngle = r.peak;
    }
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

  Future<bool> finish(int pain, String difficulty, {String status = 'completed'}) async {
    final s = session;
    final body = {'pain_score': pain, 'difficulty': difficulty, 'status': status};
    session = null;
    if (s == null) return false;
    if (s.id == null) {
      // Nothing recorded offline means there is nothing to report.
      if (s.localRef == null) return false;
      await outbox.queue('POST', '${await _offlineSessionPath(s)}/done', body, 'Session done');
      return false;
    }
    return outbox.send('POST', '/physio/me/sessions/${s.id}/done', body, label: 'Session done');
  }

  // ------------------------------------------------------------------ A07
  Future<Loaded<Json>> progress() => fetch('/physio/me/progress', demoProgress, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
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
        final m = Map<String, dynamic>.from(j as Map);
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

  Future<bool> markRead(String id) => id.startsWith('m-') ? Future.value(false) : act('POST', '/physio/me/messages/$id/read', {}, 'Message read');
}
