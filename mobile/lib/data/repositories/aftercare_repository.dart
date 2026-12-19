import '../../ui/core/i18n.dart';
import 'repository.dart';

/// Aftercare: coordinator callbacks (A01–A03) and patient check-in and plan (A04–A07).
/// API: docs/api/aftercare.md (/aftercare/app/callbacks, /aftercare/tasks/..., /aftercare/me/...).
class AftercareRepository extends Repository {
  AftercareRepository(super.api, super.outbox);

  static String _waiting(int min) => min < 60 ? '$min min' : '${min ~/ 60} h';

  // ------------------------------------------------------------------ A01 callbacks
  Future<Loaded<Json>> callbacks(String view) => fetch('/aftercare/app/callbacks', view == 'done' ? demoDone : demoCallbacks, query: {'view': view}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final c = Map<String, dynamic>.from((m['counts'] ?? {}) as Map);
        return {
          'counts': {'to_call': c.i('to_call'), 'done': c.i('done')},
          'unread': m.i('unread_notifications'),
          'items': [
            for (final t in m.l('items'))
              {
                'id': t.s('task_id'),
                'kind': t.s('kind'),
                'name': '${(t['patient'] as Map?)?['name'] ?? ''}${(t['patient'] as Map?)?['age'] != null ? ', ${(t['patient'] as Map)['age']}' : ''}',
                'condition': 'Day ${(t['call'] as Map?)?['day'] ?? '-'}, ${t.s('condition').toLowerCase()}',
                'detail': t.s('heard_en').isNotEmpty ? t.s('heard_en') : t.s('detail', t.s('title')),
                'waiting': _waiting(t.i('waiting_min')),
                'outcome': t.s('outcome'),
              }
          ],
        };
      });

  static final Json demoCallbacks = {
    'counts': {'to_call': 7, 'done': 3},
    'unread': 1,
    'items': [
      {'id': 'rahim', 'kind': 'red_flag', 'name': 'Rahim Sheikh, 64', 'condition': 'Day 3, bypass surgery', 'detail': 'Breathless when lying down.', 'waiting': '25 min'},
      {'id': 'shefali', 'kind': 'red_flag', 'name': 'Shefali Mondal, 57', 'condition': 'Day 7, knee replacement', 'detail': 'Wound is swollen and leaking.', 'waiting': '8 min'},
      {'id': 'tapan', 'kind': 'unclear_reply', 'name': 'Tapan Ghosh, 71', 'condition': 'Day 1, heart failure', 'detail': 'Fever question not understood twice.', 'waiting': '40 min'},
      {'id': 'bikash', 'kind': 'routine', 'name': 'Bikash Das, 45', 'condition': 'Day 7, appendix surgery', 'detail': 'Cannot come on the follow-up date.', 'waiting': '2 h'},
    ],
  };

  static final Json demoDone = {
    'counts': {'to_call': 7, 'done': 3},
    'unread': 0,
    'items': [
      {'id': 'd1', 'kind': 'done', 'name': 'Purnima Halder, 38', 'condition': 'Day 3, caesarean section', 'detail': 'Spoke to patient. Keep the plan.', 'waiting': '09:40'},
      {'id': 'd2', 'kind': 'done', 'name': 'Abdul Karim, 64', 'condition': 'Day 1, heart failure', 'detail': 'Visit moved to tomorrow.', 'waiting': '10:15'},
      {'id': 'd3', 'kind': 'done', 'name': 'Rekha Paul, 69', 'condition': 'Day 7, hip surgery', 'detail': 'No answer. Call again tomorrow.', 'waiting': '11:05'},
    ],
  };

  // ------------------------------------------------------------------ A02 one task
  Future<Loaded<Json>> task(String id) => fetch('/aftercare/tasks/$id', demoTask, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final p = Map<String, dynamic>.from((m['patient'] ?? {}) as Map);
        final call = m['call_detail'] is Map ? Map<String, dynamic>.from(m['call_detail'] as Map) : <String, dynamic>{};
        final answers = call.l('answers');
        final flaggedId = m.s('flagged_answer_id');
        final a = answers.firstWhere((x) => x.s('id') == flaggedId, orElse: () => answers.isEmpty ? <String, dynamic>{} : answers.first);
        final enr = m['enrolment'] is Map ? Map<String, dynamic>.from(m['enrolment'] as Map) : <String, dynamic>{};
        final contact = m['contact'] is Map ? Map<String, dynamic>.from(m['contact'] as Map) : <String, dynamic>{};
        final visit = m['follow_up'] is Map ? Map<String, dynamic>.from(m['follow_up'] as Map) : <String, dynamic>{};
        return {
          'id': m.s('task_id'),
          'kind': m.s('kind'),
          'waiting': _waiting(m.i('waiting_min')),
          'name': '${p.s('name')}${p['age'] != null ? ', ${p['age']}' : ''}',
          'condition': 'Day ${(m['call'] as Map?)?['day'] ?? '-'} after ${enr.s('condition', m.s('condition')).toLowerCase()}',
          'question': {'en': a.s('text_en', m.s('title')), 'bn': a.s('text_bn', a.s('text_en'))},
          'position': a.i('position', 1),
          'total': answers.isEmpty ? 5 : answers.length,
          'heard': a.s('heard'),
          'heard_en': a.s('heard_en', m.s('detail')),
          'matched': a.s('matched_label', '-'),
          'duration': call.i('duration_s', 156),
          'at_s': a.i('at_s', 38),
          'facts': [
            {'icon': 'surgery', 'label': 'Condition', 'value': enr.s('condition', m.s('condition'))},
            {'icon': 'doctor', 'label': 'Consultant', 'value': m.s('consultant')},
            {'icon': 'visit', 'label': 'Follow-up visit', 'value': visit.s('due_on', 'Not booked')},
            {'icon': 'meds', 'label': 'Medicines at discharge', 'value': ((m['medicines'] as List?) ?? const []).join(', '), 'source': m.s('medicines_source')},
          ],
          'phone': m.s('phone', '[PHONE]'),
          'contact': contact.isEmpty ? null : {'name': contact.s('full_name'), 'relation': contact.s('relation'), 'phone': contact.s('phone')},
        };
      });

  static final Json demoTask = {
    'id': 'rahim',
    'kind': 'red_flag',
    'waiting': '25 min',
    'name': 'Rahim Sheikh, 64',
    'condition': 'Day 3 after heart bypass surgery, 10:12 am',
    'question': const L('Are you short of breath when resting or lying down?', 'বিশ্রামের সময় বা শুয়ে থাকলে কি আপনার শ্বাসকষ্ট হচ্ছে?'),
    'position': 2,
    'total': 5,
    'heard': 'হ্যাঁ, রাতে শুলে শ্বাস নিতে কষ্ট হচ্ছে।',
    'heard_en': 'Yes, at night when I lie down it is hard to breathe.',
    'matched': 'Yes',
    'duration': 156,
    'at_s': 38,
    'facts': [
      {'icon': 'surgery', 'label': 'Surgery', 'value': 'Heart bypass, 9 Dec'},
      {'icon': 'doctor', 'label': 'Consultant', 'value': 'Dr. Arindam Sen'},
      {'icon': 'visit', 'label': 'Follow-up visit', 'value': '24 Dec, 11:00 am'},
      {'icon': 'call', 'label': 'Day 1 call', 'value': 'All normal'},
      {'icon': 'meds', 'label': 'Medicines at discharge', 'value': '[MEDICINE], [MEDICINE], [MEDICINE]', 'source': 'Discharge summary, p. 2'},
    ],
    'phone': '[PHONE]',
    'contact': {'name': 'Salma', 'relation': 'daughter', 'phone': '[PHONE]'},
  };

  Future<bool> startCallBack(String id) => act('POST', '/aftercare/tasks/$id/call-back', {}, 'Start call back');

  Future<bool> outcome(String id, {required String spokeTo, String? advice, String note = ''}) =>
      act('POST', '/aftercare/tasks/$id/outcome', {'spoke_to': spokeTo, 'advice': ?advice, 'note': note}, 'Record call outcome');

  // ------------------------------------------------------------------ A04 check-in
  Future<Loaded<Json>> checkin(String lang) => fetch('/aftercare/me/checkin', demoCheckin, query: {'lang': lang}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        if (m['call_id'] == null) throw StateError('no check-in');
        return {
          'call_id': m.s('call_id'),
          'total': m.i('total'),
          'emergency': m.s('emergency_number', '[PHONE]'),
          'questions': [
            for (final q in m.l('questions'))
              {
                'id': q.s('id'),
                'text': {'en': q.s('text_en'), 'bn': q.s('text'), 'hi': q.s('text')},
                'answers': [
                  for (final a in q.l('answers')) {'id': a.s('id'), 'key': a.s('key'), 'label': {'en': a.s('label_en'), 'bn': a.s('label'), 'hi': a.s('label')}}
                ],
                'answered': q.s('answered_answer_id'),
              }
          ],
        };
      });

  static final Json demoCheckin = {
    'call_id': 'call-1',
    'total': 5,
    'emergency': '[PHONE]',
    'questions': [
      for (final q in [
        (const L('Did you take all your medicines yesterday?', 'কাল সব ওষুধ খেয়েছেন?', 'क्या आपने कल सारी दवाएँ लीं?'), ['yes', 'no', 'some']),
        (const L('Are you short of breath when resting or lying down?', 'বিশ্রামের সময় বা শুয়ে থাকলে কি আপনার শ্বাসকষ্ট হচ্ছে?', 'क्या आराम करते या लेटे समय साँस फूलती है?'), ['yes', 'no', 'walking']),
        (const L('Do you have a fever?', 'আপনার কি জ্বর আছে?', 'क्या आपको बुखार है?'), ['yes', 'no']),
        (const L('Is the wound swollen or leaking?', 'কাটা জায়গা কি ফুলেছে বা রস পড়ছে?', 'क्या घाव सूजा है या रिस रहा है?'), ['yes', 'no']),
        (const L('Can you come on your follow-up date?', 'পরের দিন ডাক্তার দেখাতে আসতে পারবেন?', 'क्या आप तय दिन आ पाएँगे?'), ['yes', 'no']),
      ])
        {
          'id': 'q-${q.$2.length}-${q.$1.en.length}',
          'text': q.$1,
          'answers': [for (final k in q.$2) {'id': k, 'key': k, 'label': _answerLabels[k]}],
        },
    ],
  };

  static const _answerLabels = {
    'yes': L('Yes', 'হ্যাঁ', 'हाँ'),
    'no': L('No', 'না', 'नहीं'),
    'some': L('Some of them', 'কয়েকটা', 'कुछ'),
    'walking': L('A little, only when walking', 'একটু, শুধু হাঁটলে', 'थोड़ा, चलने पर'),
  };

  Future<Json> answer(String callId, String questionId, String answerId) async {
    if (!online || callId.startsWith('call-')) {
      await outbox.queue('POST', '/aftercare/me/checkin/$callId/answer', {'question_id': questionId, 'answer_id': answerId}, 'Check-in answer');
      return {'ok': false};
    }
    try {
      return Map<String, dynamic>.from(await api.post('/aftercare/me/checkin/$callId/answer', {'question_id': questionId, 'answer_id': answerId}) as Map);
    } catch (_) {
      await outbox.queue('POST', '/aftercare/me/checkin/$callId/answer', {'question_id': questionId, 'answer_id': answerId}, 'Check-in answer');
      return {'ok': false};
    }
  }

  // ------------------------------------------------------------------ A07 done
  Future<Loaded<Json>> checkinDone(String callId) => fetch('/aftercare/me/checkin/$callId/done', demoDoneCheckin, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final next = m['next_call'] is Map ? Map<String, dynamic>.from(m['next_call'] as Map) : <String, dynamic>{};
        return {...demoDoneCheckin, 'nurse_will_call': m.b('nurse_will_call'), 'next_call': next.s('due_at', '2026-12-22'), 'emergency': m.s('emergency_number', '[PHONE]')};
      });

  static final Json demoDoneCheckin = {'nurse_will_call': false, 'next_call': '2026-12-22', 'visit': '2026-12-24', 'emergency': '[PHONE]'};

  // ------------------------------------------------------------------ A05 plan
  Future<Loaded<Json>> plan(String lang) => fetch('/aftercare/me/plan', demoPlan, query: {'lang': lang}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final visit = m['appointment'] is Map ? Map<String, dynamic>.from(m['appointment'] as Map) : null;
        return {
          ...demoPlan,
          'medicines': [
            for (final x in m.l('medicines'))
              {'key': x.s('key'), 'when': _when[x.s('key')] ?? x.s('when'), 'names': [x.s('name')], 'status': x.s('status')}
          ],
          'appointment': visit == null ? null : {...demoPlan['appointment'] as Json, 'date': visit.s('due_on'), 'status': visit.s('status')},
          'signs': [
            for (final s in m.l('warning_signs')) {'en': s.s('text_en'), 'bn': s.s('text'), 'hi': s.s('text')}
          ],
          'emergency': m.s('emergency_number', '[PHONE]'),
        };
      });

  static const _when = {'morning': L('Morning', 'সকাল', 'सुबह'), 'afternoon': L('Afternoon', 'দুপুর', 'दोपहर'), 'night': L('Night', 'রাত', 'रात')};

  static final Json demoPlan = {
    'day': const L('Day 3 after discharge', 'ছুটির পর তৃতীয় দিন', 'छुट्टी के बाद तीसरा दिन'),
    'medicines': [
      {'key': 'morning', 'when': _when['morning'], 'names': ['[MEDICINE]', '[MEDICINE]'], 'status': 'taken'},
      {'key': 'afternoon', 'when': _when['afternoon'], 'names': ['[MEDICINE]'], 'status': 'due_now'},
      {'key': 'night', 'when': _when['night'], 'names': ['[MEDICINE]', '[MEDICINE]'], 'status': 'to_come'},
    ],
    'appointment': {
      'date': '2026-12-24',
      'time': const L('Thursday, 11 am', 'বৃহস্পতিবার, সকাল ১১টা', 'गुरुवार, सुबह 11 बजे'),
      'place': const L('Cardiac OPD, Dr. Arindam Sen', 'কার্ডিয়াক ওপিডি, ডা. অরিন্দম সেন', 'कार्डियक ओपीडी, डॉ. अरिंदम सेन'),
      'status': 'confirmed',
    },
    'signs': [
      const L('Breathlessness', 'শ্বাসকষ্ট', 'साँस फूलना'),
      const L('Fever', 'জ্বর', 'बुखार'),
      const L('Chest pain', 'বুকে ব্যথা', 'सीने में दर्द'),
      const L('Wound swollen or leaking', 'কাটা জায়গা ফোলা বা রস পড়া', 'घाव में सूजन'),
    ],
    'emergency': '[PHONE]',
  };

  Future<bool> medicineTaken(String key) => act('POST', '/aftercare/me/plan/medicines/$key/taken', {}, 'Medicine taken');

  // ------------------------------------------------------------------ A06 missed call
  Future<Loaded<Json>> missedCall() => fetch('/aftercare/me/missed-call', demoMissed, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final c = m['call'] is Map ? Map<String, dynamic>.from(m['call'] as Map) : <String, dynamic>{};
        return {
          ...demoMissed,
          'call_id': c.s('id', 'call-1'),
          'slots': [for (final s in m.l('slots')) {'key': s.s('key'), 'label': {'en': s.s('label_en'), 'bn': s.s('label_bn')}}],
          'emergency': m.s('emergency_number', '[PHONE]'),
        };
      });

  static final Json demoMissed = {
    'call_id': 'call-1',
    'called_at': const L('10:12 this morning', 'সকাল ১০টা ১২ মিনিটে', 'सुबह 10:12 बजे'),
    'slots': [
      {'key': 'afternoon', 'label': const L('Today 1 pm', 'আজ দুপুর ১টা', 'आज दोपहर 1 बजे')},
      {'key': 'afternoon', 'label': const L('Today 4 pm', 'আজ বিকেল ৪টে', 'आज शाम 4 बजे')},
      {'key': 'evening', 'label': const L('Today 6 pm', 'আজ সন্ধ্যা ৬টা', 'आज शाम 6 बजे')},
      {'key': 'morning', 'label': const L('Tomorrow 10 am', 'কাল সকাল ১০টা', 'कल सुबह 10 बजे')},
    ],
    'emergency': '[PHONE]',
  };

  Future<bool> askForCall(String callId, String slot) => act('POST', '/aftercare/me/missed-call', {'call_id': callId, 'slot': slot}, 'Ask for a call');
}
