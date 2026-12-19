import 'repository.dart';

/// Scribe for the doctor's phone (A01–A07). Speech to text runs on the phone;
/// transcript segments go to the clinic server, which drafts the note.
/// API: docs/api/scribe.md (/scribe/app/today, /scribe/consultations, /scribe/notes/...).
class ScribeRepository extends Repository {
  ScribeRepository(super.api, super.outbox);

  static String _hm(String iso) {
    final d = DateTime.tryParse(iso)?.toLocal();
    if (d == null) return iso;
    return '${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
  }

  static const _why = {
    'ask_consent': 'Not started. Ask for consent first.',
    'medicine_not_in_formulary': 'One medicine name is not in the formulary.',
    'follow_up_unclear': 'Follow-up date was not heard clearly.',
    'words_unclear': 'Some words were not clear.',
    'read_and_sign': 'Nothing marked. Read and sign.',
    'export_failed': 'Signed. Not sent to clinic software yet.',
    'sent': 'Signed and sent.',
    'listening': 'Recording now.',
  };

  // ------------------------------------------------------------------ A01 today
  Future<Loaded<Json>> today() => fetch('/scribe/app/today', demoToday, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final c = Map<String, dynamic>.from((m['counts'] ?? {}) as Map);
        return {
          'room': m.s('room', 'Medicine clinic, Room 4'),
          'unread': m.i('unread_notifications'),
          'counts': {'all': c.i('all'), 'to_check': c.i('needs_check'), 'signed': c.i('signed_all')},
          'items': [
            for (final i in m.l('items'))
              {
                'id': i.s('id'),
                'encounter_id': i.s('encounter_id'),
                'note_id': i.s('note_id'),
                'state': i.s('state'),
                'time': _hm(i.s('time')),
                'name': '${(i['patient'] as Map?)?['name'] ?? ''}, ${(i['patient'] as Map?)?['age'] ?? ''}',
                'why': _why[i.s('why')] ?? i.s('complaint'),
              }
          ],
        };
      });

  static final Json demoToday = {
    'room': 'Medicine clinic, Room 4',
    'unread': 1,
    'counts': {'all': 8, 'to_check': 2, 'signed': 3},
    'items': [
      {'id': '', 'encounter_id': 'v-sharmila', 'note_id': '', 'state': 'not_started', 'time': '11:40', 'name': 'Sharmila Dutta, 38', 'why': _why['ask_consent']},
      {'id': 'c-priya', 'encounter_id': '', 'note_id': 'n-priya', 'state': 'needs_check', 'time': '10:40', 'name': 'Priya Das, 41', 'why': _why['medicine_not_in_formulary']},
      {'id': 'c-subhash', 'encounter_id': '', 'note_id': 'n-subhash', 'state': 'needs_check', 'time': '10:15', 'name': 'Subhash Ghosh, 67', 'why': _why['follow_up_unclear']},
      {'id': 'c-mitali', 'encounter_id': '', 'note_id': 'n-mitali', 'state': 'draft_ready', 'time': '09:50', 'name': 'Mitali Roy, 34', 'why': _why['read_and_sign']},
      {'id': 'c-amal', 'encounter_id': '', 'note_id': 'n-amal', 'state': 'signed', 'time': '09:20', 'name': 'Amal Sen, 59', 'why': _why['sent']},
    ],
  };

  // ------------------------------------------------------------------ A02 consent
  /// Records consent and starts a consultation. Returns the consultation id (or a local id offline).
  Future<String?> start({required String visitId, required bool agreed, String language = 'bn'}) async {
    final body = {'encounter_id': visitId, 'agreed': agreed, 'language': language, 'method': 'tap'};
    if (!online || visitId.startsWith('v-')) {
      if (agreed) await outbox.queue('POST', '/scribe/consultations', body, 'Consent recorded');
      return agreed ? 'local-$visitId' : null;
    }
    try {
      final r = Map<String, dynamic>.from(await api.post('/scribe/consultations', body) as Map);
      return r['id']?.toString();
    } catch (_) {
      if (agreed) await outbox.queue('POST', '/scribe/consultations', body, 'Consent recorded');
      return agreed ? 'local-$visitId' : null;
    }
  }

  // ------------------------------------------------------------------ A03 recording
  static const demoHeard = [
    ('patient', 'bn', 'দু সপ্তাহ ধরে মাথা ধরছে, বিশেষ করে সকালের দিকে।', 'Headache for two weeks, mostly in the morning.'),
    ('doctor', 'en', 'Any vomiting or blurred vision?', 'Any vomiting or blurred vision?'),
    ('patient', 'bn', 'না, বমি নেই। চোখে একটু ঝাপসা লাগে।', 'No vomiting. Vision is a little blurred.'),
    ('doctor', 'en', 'Blood pressure is 150 over 96. Let us check sugar and get an eye test.', 'BP 150/96. Check sugar and an eye test.'),
  ];

  /// Push what the phone heard, then stop. Returns {status, note_id} or {offline: true}.
  Future<Json> stop(String consultationId, int seconds) async {
    final segs = [
      for (final (i, s) in demoHeard.indexed) {'seq': i + 1, 'speaker': s.$1, 'language': s.$2, 'start_ms': i * 30000, 'text': s.$3}
    ];
    if (!online || consultationId.startsWith('local-')) {
      await outbox.queue('POST', '/scribe/consultations/$consultationId/upload', {'segments': segs, 'duration_s': seconds, 'stop': true}, 'Recording upload');
      return {'offline': true};
    }
    try {
      await api.post('/scribe/consultations/$consultationId/segments', {'segments': segs});
      final r = Map<String, dynamic>.from(await api.post('/scribe/consultations/$consultationId/recording', {'action': 'stop', 'duration_s': seconds, 'stored_on': 'server'}) as Map);
      return {'status': r['status'], 'note_id': '${r['note_id']}'};
    } catch (_) {
      await outbox.queue('POST', '/scribe/consultations/$consultationId/upload', {'segments': segs, 'duration_s': seconds, 'stop': true}, 'Recording upload');
      return {'offline': true};
    }
  }

  Future<bool> pause(String consultationId, bool paused) =>
      act('POST', '/scribe/consultations/$consultationId/recording', {'action': paused ? 'pause' : 'resume'}, paused ? 'Pause recording' : 'Resume recording');

  /// A07: is the clinic server reachable again?
  Future<bool> ping() async {
    if (!online) return false;
    try {
      await api.get('/scribe/app/sync-status');
      return true;
    } catch (_) {
      return false;
    }
  }

  // ------------------------------------------------------------------ A04 note
  Future<Loaded<Json>> note(String id) => fetch('/scribe/notes/$id', demoNote, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final p = Map<String, dynamic>.from((m['patient'] ?? {}) as Map);
        return {
          'id': m.s('id'),
          'patient': '${p.s('name')}, ${p.s('age')}',
          'time': _hm(m.s('started_at')),
          'to_check': (m['counts'] as Map?)?['to_check'] ?? 0,
          'sections': [
            for (final s in m.l('sections'))
              {
                'key': s.s('key'),
                'title': s.s('title'),
                'lines': [
                  for (final l in s.l('lines')) {'id': l.s('id'), 'text': l.s('text'), 'check': l.b('check'), 'source': l.s('source_label')}
                ],
              }
          ],
        };
      });

  static final Json demoNote = {
    'id': 'n-priya',
    'patient': 'Priya Das, 41',
    'time': '10:40',
    'to_check': 1,
    'sections': [
      {
        'key': 'complaints',
        'title': 'Complaints',
        'lines': [
          {'id': 'l1', 'text': 'Fever for four days. Dry cough and body ache.', 'check': false, 'source': 'Patient, 00:42', 'said': '“চার দিন ধরে জ্বর, শুকনো কাশি আর গা ব্যথা।”'},
        ],
      },
      {
        'key': 'history',
        'title': 'History',
        'lines': [
          {'id': 'l2', 'text': 'No diabetes or high blood pressure. No known medicine allergy. Took paracetamol at home for two days.', 'check': true, 'source': 'Patient, 01:15', 'unclear': 'two days', 'said': '“বাড়িতে দু… দিন প্যারাসিটামল খেয়েছি।”'},
        ],
      },
      {
        'key': 'examination',
        'title': 'Examination',
        'lines': [
          {'id': 'l3', 'text': 'Temp 100 °F. Chest clear, throat congested.', 'check': false, 'source': 'Doctor, 02:40'},
        ],
      },
      {
        'key': 'assessment',
        'title': 'Assessment',
        'lines': [
          {'id': 'l4', 'text': 'Viral fever, likely. Dengue to be ruled out.', 'check': false, 'source': 'Doctor, 03:20', 'said': '“This looks like a viral fever.”'},
        ],
      },
      {
        'key': 'plan',
        'title': 'Plan',
        'lines': [
          {'id': 'l5', 'text': '3 medicines, 2 blood tests, review in 5 days.', 'check': false, 'source': 'Doctor, 04:12'},
        ],
      },
    ],
  };

  Future<bool> editLine(String noteId, String lineId, String text) => act('PATCH', '/scribe/notes/$noteId/lines/$lineId', {'text': text}, 'Edit note line');
  Future<bool> confirmNote(String noteId) => act('POST', '/scribe/notes/$noteId/confirm-note', {}, 'Note checked');

  // ------------------------------------------------------------------ A05 medicines
  Future<Loaded<Json>> prescription(String noteId) => fetch('/scribe/notes/$noteId/prescription', demoRx, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final p = Map<String, dynamic>.from((m['patient'] ?? {}) as Map);
        return {
          'patient': '${p.s('name')}, ${p.s('age')}',
          'items': [
            for (final i in m.l('items'))
              {
                'id': i.s('id'),
                'spoken': i.s('medicine_as_spoken'),
                'name': i['formulary'] is Map ? '${i['formulary']['generic_name']} ${i['formulary']['form'] ?? ''}'.trim() : '“${i.s('medicine_as_spoken')}”',
                'state': i.s('match_state'),
                'dose': [i.s('strength', '[DOSE]'), i.s('frequency', '[DOSE]'), i.s('duration')].where((x) => x.isNotEmpty).join(', '),
                'source': (i['source'] as Map?)?['label'] ?? '',
                'suggestions': [for (final s in i.l('suggestions')) {'id': s.s('id'), 'name': s.s('generic_name'), 'form': s.s('form')}],
              }
          ],
        };
      });

  static final Json demoRx = {
    'patient': 'Priya Das, 41',
    'items': [
      {
        'id': 'rx1',
        'spoken': 'ambroxil',
        'name': '“Ambroxil” syrup',
        'state': 'unmatched',
        'dose': '[DOSE], [DOSE], 5 days',
        'source': 'Doctor, 04:12',
        'suggestions': [
          {'id': 'f1', 'name': 'Ambroxol', 'form': 'Syrup'},
          {'id': 'f2', 'name': 'Ambroxol with salbutamol', 'form': 'Syrup'},
          {'id': 'f3', 'name': 'Ambroxol', 'form': 'Tablet'},
        ],
      },
      {'id': 'rx2', 'spoken': 'paracetamol', 'name': 'Paracetamol tablet', 'state': 'matched', 'dose': '[DOSE], [DOSE], 5 days', 'source': 'Doctor, 03:40', 'suggestions': []},
      {'id': 'rx3', 'spoken': 'cetirizine', 'name': 'Cetirizine tablet', 'state': 'matched', 'dose': '[DOSE], [DOSE], 5 days', 'source': 'Doctor, 03:58', 'suggestions': []},
    ],
  };

  Future<List<Json>> formulary(String q) async {
    if (!online || q.isEmpty) return const [];
    try {
      final m = Map<String, dynamic>.from(await api.get('/scribe/formulary', query: {'search': q, 'limit': '8'}) as Map);
      return [for (final f in m.l('items')) {'id': f.s('id'), 'name': f.s('generic_name'), 'form': f.s('form')}];
    } catch (_) {
      return const [];
    }
  }

  Future<bool> chooseMedicine(String itemId, String formularyId) => act('PATCH', '/scribe/prescription-items/$itemId', {'formulary_item_id': formularyId}, 'Choose formulary medicine');
  Future<bool> keepAsSpoken(String itemId) => act('PATCH', '/scribe/prescription-items/$itemId', {'keep_as_spoken': true}, 'Keep medicine as spoken');
  Future<bool> confirmRx(String noteId) => act('POST', '/scribe/notes/$noteId/confirm-prescription', {}, 'Medicines checked');

  // ------------------------------------------------------------------ A06 sign
  Future<Loaded<Json>> signPreview(String noteId) => fetch('/scribe/notes/$noteId/sign-preview', demoSign, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final p = Map<String, dynamic>.from((m['patient'] ?? {}) as Map);
        final rx = Map<String, dynamic>.from((m['prescription'] ?? {}) as Map);
        final lines = m.l('sections').fold<int>(0, (a, s) => a + ((s['lines'] as List?)?.length ?? 0));
        return {
          'patient': '${p.s('name')}, ${p.s('age')}',
          'time': _hm(m.s('date')),
          'lines': lines,
          'medicines': (rx['items'] as List?)?.length ?? 0,
          'tests': (rx['investigations'] as List?)?.length ?? 0,
          'follow_up': rx['follow_up_on'] ?? 'Not set',
          'summary_bn': ((m['summaries'] as Map?)?['bn'] as Map?)?['body'] ?? '',
          'signer': m.s('signer'),
        };
      });

  static final Json demoSign = {
    'patient': 'Priya Das, 41',
    'time': '10:40',
    'lines': 12,
    'medicines': 3,
    'tests': 2,
    'follow_up': 'Thursday 24 December',
    'summary_bn': 'আপনার ভাইরাল জ্বর হয়েছে বলে মনে হচ্ছে। ৩টি ওষুধ ৫ দিন খাবেন। আজ ২টি রক্ত পরীক্ষা। বৃহস্পতিবার ২৪ ডিসেম্বর আবার আসবেন।',
    'signer': 'Dr. Arindam Bose',
  };

  Future<bool> sign(String noteId, {required bool send, required bool print}) => act('POST', '/scribe/notes/$noteId/sign', {'send_to_patient': send, 'print': print}, 'Sign note');
}
