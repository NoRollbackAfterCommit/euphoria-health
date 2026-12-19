import '../../ui/core/i18n.dart';
import 'repository.dart';

/// Lab Reports: patient/family screens A01–A06, A08 and the pathologist's A07.
/// API: docs/api/reports.md (/reports/app/..., /reports/holds/...).
class ReportsRepository extends Repository {
  ReportsRepository(super.api, super.outbox);

  static const hb = L('Haemoglobin', 'হিমোগ্লোবিন', 'हीमोग्लोबिन');
  static const sugar = L('Fasting blood sugar', 'খালি পেটে ব্লাড সুগার', 'खाली पेट शुगर');

  // ------------------------------------------------------------------ A05 profiles
  Future<Loaded<List<Json>>> profiles() => fetch('/reports/app/profiles', demoProfiles, parse: (j) {
        final list = asList(j);
        if (list.isEmpty) throw StateError('no profiles');
        return [
          for (final p in list)
            {
              'id': p.s('id'),
              'name': p.s('name'),
              'relation': p.s('relation'),
              'age': p.i('age'),
              'reports': p.i('reports'),
              'new_reports': p.i('new_reports'),
            }
        ];
      });

  static final demoProfiles = <Json>[
    {'id': 'p-mitali', 'name': 'Mitali Das', 'relation': 'self', 'age': 58, 'reports': 6, 'new_reports': 1},
    {'id': 'p-gopal', 'name': 'Gopal Biswas', 'relation': 'family', 'age': 80, 'reports': 3, 'new_reports': 0},
    {'id': 'p-shanti', 'name': 'Shanti Ghosh', 'relation': 'family', 'age': 71, 'reports': 1, 'new_reports': 1},
    {'id': 'p-riju', 'name': 'Riju Das', 'relation': 'family', 'age': 14, 'reports': 0, 'new_reports': 0},
  ];

  // ------------------------------------------------------------------ A01 / A08 list
  Future<Loaded<Json>> reports({String? patientId, required String lang}) =>
      fetch('/reports/app/reports', demoReports, query: {'lang': lang, 'patient_id': ?patientId}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final p = m['patient'] is Map ? Map<String, dynamic>.from(m['patient'] as Map) : <String, dynamic>{};
        return {
          'patient': {'id': p.s('id'), 'name': p.s('name')},
          'reports': [
            for (final r in m.l('reports'))
              {
                'id': r.s('id'),
                'date': r.s('date'),
                'panel': r.s('panel'),
                'tests': r.i('tests'),
                'outside': r.i('outside'),
                'is_new': r.b('is_new'),
              }
          ],
        };
      });

  static final Json demoReports = {
    'patient': {'id': 'p-mitali', 'name': 'Mitali Das'},
    'reports': [
      {'id': 'r-dec', 'date': '2026-12-19', 'panel': const L('Health check-up', 'হেলথ চেকআপ', 'हेल्थ चेकअप'), 'tests': 18, 'outside': 2, 'is_new': true},
      {'id': 'r-sep', 'date': '2026-09-12', 'panel': const L('Blood count (CBC)', 'রক্তের পরীক্ষা (CBC)', 'ब्लड काउंट (CBC)'), 'tests': 12, 'outside': 1, 'is_new': false},
      {'id': 'r-jun', 'date': '2026-06-06', 'panel': const L('Blood and thyroid', 'রক্তের পরীক্ষা ও থাইরয়েড', 'खून और थायरॉइड'), 'tests': 15, 'outside': 1, 'is_new': false},
      {'id': 'r-mar', 'date': '2026-03-02', 'panel': const L('Sugar profile', 'সুগার প্রোফাইল', 'शुगर प्रोफ़ाइल'), 'tests': 4, 'outside': 0, 'is_new': false},
    ],
  };

  // ------------------------------------------------------------------ A02 report explained
  Future<Loaded<Json>> report(String id, String lang) => fetch('/reports/app/reports/$id', demoReport, query: {'lang': lang}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        Json res(Json x) => {
              'id': x.s('id'),
              'lab_test_id': x.s('lab_test_id'),
              'test': x.s('test'),
              'value': x.s('value'),
              'unit': x.s('unit'),
              'flag': x.s('flag'),
              'range_low': x['range_low'],
              'range_high': x['range_high'],
              'range_text': x.s('range_text'),
            };
        final voice = m['voice_note'] is Map ? Map<String, dynamic>.from(m['voice_note'] as Map) : <String, dynamic>{};
        return {
          'id': m.s('id'),
          'panel': m.s('panel'),
          'date': m.s('date'),
          'summary': m.s('summary'),
          'voice_seconds': voice.i('seconds', 84),
          'flagged': m.l('flagged').map(res).toList(),
          'in_range': m.l('in_range').map(res).toList(),
        };
      });

  static final Json demoReport = {
    'id': 'r-dec',
    'panel': const L('Health check-up', 'হেলথ চেকআপ', 'हेल्थ चेकअप'),
    'date': '2026-12-19',
    'summary': const L('16 of 18 tests are in range, 2 are outside.', '১৮টি পরীক্ষার মধ্যে ১৬টি স্বাভাবিক সীমার মধ্যে আছে, ২টি সীমার বাইরে।',
        '18 में से 16 जाँच सामान्य हैं, 2 सीमा से बाहर।'),
    'voice_seconds': 84,
    'flagged': [
      {'id': 'hb', 'lab_test_id': 'hb', 'test': hb, 'value': '10.2', 'unit': 'g/dL', 'flag': 'low', 'range_low': 12.0, 'range_high': 15.0, 'range_text': '12.0 – 15.0'},
      {'id': 'fbs', 'lab_test_id': 'fbs', 'test': sugar, 'value': '118', 'unit': 'mg/dL', 'flag': 'high', 'range_low': 70, 'range_high': 100, 'range_text': '70 – 100'},
    ],
    'in_range': [
      for (final t in [
        ('Platelets', 'প্লেটলেট', '2.4', 'lakh/µL'),
        ('White cells', 'শ্বেত রক্তকণিকা', '7,200', '/µL'),
        ('Creatinine', 'ক্রিয়েটিনিন', '0.9', 'mg/dL'),
        ('Urea', 'ইউরিয়া', '28', 'mg/dL'),
        ('TSH', 'টিএসএইচ', '2.1', 'mIU/L'),
        ('Cholesterol', 'কোলেস্টেরল', '182', 'mg/dL'),
        ('HDL', 'এইচডিএল', '52', 'mg/dL'),
        ('Triglycerides', 'ট্রাইগ্লিসারাইড', '140', 'mg/dL'),
      ])
        {'id': t.$1, 'test': L(t.$1, t.$2), 'value': t.$3, 'unit': t.$4, 'flag': 'normal'},
    ],
  };

  // ------------------------------------------------------------------ A03 one test
  Future<Loaded<Json>> test(String reportId, String testId, String lang) =>
      fetch('/reports/app/reports/$reportId/tests/$testId', demoTest(testId), query: {'lang': lang}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final r = Map<String, dynamic>.from((m['range'] ?? {}) as Map);
        return {
          'id': m.s('id'),
          'lab_test_id': m.s('lab_test_id'),
          'test': m.s('test'),
          'value': m.s('value'),
          'value_num': m.d('value_num'),
          'unit': m.s('unit'),
          'flag': m.s('flag'),
          'low': r['low'],
          'high': r['high'],
          'trend': [for (final p in m.l('trend')) {'label': _month(p.s('date')), 'value': p.d('value')}],
          'trend_word': m.s('trend_word'),
          'meaning': m['what_it_means'] ?? demoTest(testId)['meaning'],
          'questions': (m['questions'] as List?)?.map((e) => '$e').toList() ?? const <String>[],
        };
      });

  static Json demoTest(String id) => id == 'fbs'
      ? {
          'id': 'fbs',
          'lab_test_id': 'fbs',
          'test': sugar,
          'value': '118',
          'value_num': 118.0,
          'unit': 'mg/dL',
          'flag': 'high',
          'low': 70.0,
          'high': 100.0,
          'trend': [
            {'label': const L('Mar', 'মার্চ'), 'value': 98.0},
            {'label': const L('Jun', 'জুন'), 'value': 104.0},
            {'label': const L('Sep', 'সেপ্টে'), 'value': 109.0},
            {'label': const L('Dec', 'ডিসে'), 'value': 118.0},
          ],
          'trend_word': 'rising',
          'meaning': const L('Your value is above the range printed on the report.', 'আপনার মান রিপোর্টে লেখা স্বাভাবিক সীমার উপরে।', 'आपका मान सीमा से ऊपर है।'),
          'questions': [const L('Should I test again?', 'আবার পরীক্ষা করাতে হবে?')],
        }
      : {
          'id': 'hb',
          'lab_test_id': 'hb',
          'test': hb,
          'value': '10.2',
          'value_num': 10.2,
          'unit': 'g/dL',
          'flag': 'low',
          'low': 12.0,
          'high': 15.0,
          'trend': [
            {'label': const L('Mar', 'মার্চ'), 'value': 11.8},
            {'label': const L('Jun', 'জুন'), 'value': 11.1},
            {'label': const L('Sep', 'সেপ্টে'), 'value': 10.6},
            {'label': const L('Dec', 'ডিসে'), 'value': 10.2},
          ],
          'trend_word': 'falling',
          'meaning': const L('Your value is below the range on the report. Haemoglobin carries oxygen in the blood.',
              'আপনার মান রিপোর্টে লেখা স্বাভাবিক সীমার নিচে। হিমোগ্লোবিন রক্তে অক্সিজেন বহন করে।', 'आपका मान सीमा से नीचे है। हीमोग्लोबिन खून में ऑक्सीजन ले जाता है।'),
          'questions': [
            const L('Why is my haemoglobin low?', 'আমার হিমোগ্লোবিন কেন কম?', 'मेरा हीमोग्लोबिन कम क्यों है?'),
            const L('Do I need any other test?', 'আমার কি আর কোনো পরীক্ষা করানো দরকার?', 'क्या कोई और जाँच चाहिए?'),
          ],
        };

  // ------------------------------------------------------------------ A04 questions
  Future<Loaded<Json>> questions(String labTestId, String lang) => fetch('/reports/app/tests/$labTestId/questions', demoQuestions, query: {'lang': lang}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final items = m.l('items');
        if (items.isEmpty) throw StateError('no faq');
        return {
          'items': [for (final x in items) {'q': x.s('question'), 'a': x.s('answer')}],
          'lab_phone': m.s('lab_phone', '[PHONE]'),
          'approver': demoQuestions['approver'],
        };
      });

  static final Json demoQuestions = {
    'lab_phone': '[PHONE]',
    'approver': const L('Approved by Dr. Mousumi Chatterjee', 'ডা. মৌসুমী চ্যাটার্জি অনুমোদন করেছেন', 'डॉ. मौसुमी चटर्जी द्वारा स्वीकृत'),
    'items': [
      {
        'q': const L('What is haemoglobin?', 'হিমোগ্লোবিন কী?', 'हीमोग्लोबिन क्या है?'),
        'a': const L('A protein in red blood cells. It carries oxygen from the lungs to the whole body.',
            'হিমোগ্লোবিন লোহিত রক্তকণিকার একটি প্রোটিন। এটি ফুসফুস থেকে সারা শরীরে অক্সিজেন পৌঁছে দেয়।', 'लाल रक्त कोशिकाओं का प्रोटीन जो ऑक्सीजन पहुँचाता है।'),
      },
      {
        'q': const L('What does normal range mean?', 'স্বাভাবিক সীমা মানে কী?', 'सामान्य सीमा का मतलब?'),
        'a': const L('The range most healthy people fall in, printed by the lab.', 'বেশিরভাগ সুস্থ মানুষের মান এই সীমার মধ্যে থাকে। ল্যাব এটি রিপোর্টে লেখে।', 'ज़्यादातर स्वस्थ लोगों का मान इसी सीमा में होता है।'),
      },
      {
        'q': const L('What if my value is below range?', 'মান সীমার নিচে হলে কী করব?', 'मान कम हो तो क्या करें?'),
        'a': const L('Show the report to your doctor. Do not start medicine on your own.', 'রিপোর্টটি ডাক্তারকে দেখান। নিজে থেকে ওষুধ শুরু করবেন না।', 'रिपोर्ट डॉक्टर को दिखाएँ।'),
      },
      {
        'q': const L('Should this test be repeated?', 'এই পরীক্ষা কি আবার করাতে হবে?', 'क्या जाँच दोबारा करानी है?'),
        'a': const L('Your doctor will decide when to repeat it.', 'কবে আবার করাতে হবে, ডাক্তার ঠিক করবেন।', 'डॉक्टर तय करेंगे।'),
      },
    ],
  };

  // ------------------------------------------------------------------ A05 add family
  Future<bool> addFamily(String name, String phone) => act('POST', '/reports/app/family', {'full_name': name, 'phone': phone}, 'Add family member');
  Future<bool> confirmFamily(String phone, String code) => act('POST', '/reports/app/family/confirm', {'phone': phone, 'code': code}, 'Confirm family member');

  // ------------------------------------------------------------------ A06 share
  Future<Loaded<Json>> createShare(String reportId) async {
    final demo = {
      'id': 'link-1',
      'url': 'https://reports.meghna.example/s/demo-$reportId',
      'expires_at': DateTime.now().add(const Duration(hours: 24)).toIso8601String(),
      'opened': [
        {'name': 'Dr. Sourav Chatterjee', 'time': const L('Today 11:42 am', 'আজ সকাল ১১:৪২', 'आज 11:42')}
      ],
    };
    if (!online) return Loaded(demo);
    try {
      final j = Map<String, dynamic>.from(await api.post('/reports/app/reports/$reportId/share') as Map);
      return Loaded({'id': j.s('id'), 'url': j.s('url'), 'expires_at': j.s('expires_at'), 'opened': const <Json>[]}, live: true);
    } catch (_) {
      return Loaded(demo);
    }
  }

  Future<bool> closeShare(String linkId) => act('DELETE', '/reports/app/share/$linkId', {}, 'Close share link');

  // ------------------------------------------------------------------ A07 held results (pathologist)
  Future<Loaded<List<Json>>> holds() => fetch('/reports/holds/list', [demoHold], query: {'state': 'held'}, parse: (j) => [for (final h in asList(j)) _hold(h)]);

  Future<Loaded<Json>> hold(String id) => fetch('/reports/holds/$id', demoHold, parse: (j) {
        final h = Map<String, dynamic>.from(j as Map);
        return {
          ..._hold(h),
          'range_text': h.s('range_text'),
          'repeat': h.s('repeat_value'),
          'referring': h.s('referring_doctor'),
          'history': [
            for (final p in h.l('history').where((p) => p['current'] != true).toList().reversed)
              {'date': p.s('date').split('T').first, 'value': '${p['value']} ${h.s('unit')}', 'flag': 'normal'}
          ],
        };
      });

  Json _hold(Json h) {
    final p = h['patient'] is Map ? Map<String, dynamic>.from(h['patient'] as Map) : <String, dynamic>{};
    return {
      'id': h.s('id'),
      'test': h.s('test'),
      'value': h.s('value'),
      'unit': h.s('unit'),
      'flag': h.s('flag'),
      'held_minutes': h.i('held_minutes'),
      'patient': '${p.s('name')}, ${p.s('age')}, ${p.s('sex')}',
      'range_text': h.s('range_text', ''),
      'repeat': '',
      'referring': 'Referring doctor',
      'history': const <Json>[],
    };
  }

  static final Json demoHold = {
    'id': 'demo-hold-1',
    'test': 'Potassium',
    'value': '6.4',
    'unit': 'mmol/L',
    'flag': 'critical_high',
    'held_minutes': 12,
    'patient': 'Anjali Mondal, 58, female',
    'range_text': '3.5 to 5.1 mmol/L',
    'repeat': '6.3 mmol/L',
    'referring': 'Dr. Sourav Chatterjee',
    'history': [
      {'date': '12 Sep 2026', 'value': '4.6 mmol/L', 'flag': 'normal'},
      {'date': '6 Jun 2026', 'value': '4.4 mmol/L', 'flag': 'normal'},
      {'date': '20 Feb 2026', 'value': '4.8 mmol/L', 'flag': 'normal'},
    ],
  };

  Future<bool> release(String id) => act('POST', '/reports/holds/$id/release', {}, 'Release held result');
}

String _month(String iso) {
  final d = DateTime.tryParse(iso);
  if (d == null) return iso;
  const m = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return m[d.month - 1];
}
