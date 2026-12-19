import '../../ui/core/i18n.dart';
import 'repository.dart';

/// Platform shell: staff home queue, alerts, settings, family home.
/// API: /platform/staff-home, /platform/alerts, /platform/me/settings, /platform/family-home (docs/api/platform.md).
class PlatformRepository extends Repository {
  PlatformRepository(super.api, super.outbox);

  // ------------------------------------------------------------------ A01 staff home
  Future<Loaded<Json>> staffHome(String tab) => fetch('/platform/staff-home', demoStaffHome(tab), query: {'tab': tab}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        return {
          'counts': m['counts'] ?? {},
          'unread_alerts': m['unread_alerts'] ?? 0,
          'tasks': [
            for (final t in asList(m['tasks']))
              {
                'id': t.s('id'),
                'module': t.s('module', 'platform'),
                'title': t.s('title'),
                'detail': t.s('detail'),
                'priority': t.s('priority', 'normal'),
                'time': t.s('waiting_label'),
                'patient': t.s('patient'),
                'next_step': t.s('next_step', 'Open'),
                'kind': t.s('kind'),
                'subject_id': t.s('subject_id'),
              }
          ],
        };
      });

  static Json demoStaffHome(String tab) => {
        'unread_alerts': 1,
        'counts': {'all': 5, 'urgent': 1},
        'tasks': switch (tab) {
          'later' => [
              {'id': 'demo-scribe', 'module': 'scribe', 'title': 'Check two draft notes', 'detail': 'Priya Das and Subhash Ghosh.', 'priority': 'normal', 'time': '3 pm', 'next_step': 'Check and sign'},
              {'id': 'demo-hold', 'module': 'reports', 'title': 'Release a held potassium', 'detail': 'Anjali Mondal, 6.4 mmol/L.', 'priority': 'high', 'time': '12 min', 'next_step': 'Review result', 'subject_id': 'demo-hold-1'},
            ],
          'done' => [
              {'id': 'demo-done1', 'module': 'claims', 'title': 'Consent form photographed', 'detail': 'Sumit Haldar, bed 14.', 'priority': 'done', 'time': '1:10 pm', 'next_step': 'Done'},
              {'id': 'demo-done2', 'module': 'aftercare', 'title': 'Called back Bikash Das', 'detail': 'New follow-up date booked.', 'priority': 'done', 'time': '11:05', 'next_step': 'Done'},
            ],
          _ => [
              {'id': 'demo-ac', 'module': 'aftercare', 'title': 'Call back Rahim Sheikh', 'detail': 'Breathless on his day 3 call.', 'priority': 'urgent', 'time': '25 min', 'next_step': 'Listen and call', 'subject_id': 'rahim'},
              {'id': 'demo-cl', 'module': 'claims', 'title': 'Photograph two documents', 'detail': 'Operation note and implant sticker, bed 14.', 'priority': 'high', 'time': 'Before 2 pm', 'next_step': 'Open camera'},
              {'id': 'demo-in', 'module': 'infection', 'title': 'Possible cluster in Ward 4B', 'detail': 'Three matching results. Check and decide.', 'priority': 'normal', 'time': 'Today', 'next_step': 'See the facts', 'subject_id': 'c-4b'},
            ],
        },
      };

  // ------------------------------------------------------------------ A05 alerts
  Future<Loaded<Json>> alerts() => fetch('/platform/alerts', demoAlerts, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        Json shape(Json a) => {
              'id': a.s('id'),
              'title': a.s('title'),
              'body': a.s('body'),
              'module': a.s('module', 'platform'),
              'unread': a.b('unread'),
              'urgent': a.b('urgent'),
              'time': _time(a.s('created_at')),
            };
        return {'today': m.l('today').map(shape).toList(), 'earlier': m.l('earlier').map(shape).toList()};
      });

  static final Json demoAlerts = {
    'today': [
      {'id': 'a1', 'title': 'Call back Rahim Sheikh', 'body': 'Breathless on his day 3 call.', 'module': 'aftercare', 'unread': true, 'urgent': true, 'time': '25 min'},
      {'id': 'a2', 'title': 'Lab results are delayed', 'body': 'The lab link is down. IT has been told.', 'module': 'reports', 'unread': false, 'urgent': false, 'time': '11:12'},
      {'id': 'a3', 'title': 'Two documents received', 'body': 'Sumit Haldar, bed 14. Claims has them.', 'module': 'claims', 'unread': false, 'urgent': false, 'time': '10:31'},
    ],
    'earlier': [
      {'id': 'a4', 'title': 'Your script edit is in review', 'body': 'Day 3 call script, version 4.', 'module': 'aftercare', 'unread': false, 'urgent': false, 'time': 'Yesterday'},
      {'id': 'a5', 'title': 'New exercise plan for bed 9', 'body': 'Md. Imran Ali, from Debjani Mitra.', 'module': 'physio', 'unread': false, 'urgent': false, 'time': '16 Dec'},
      {'id': 'a6', 'title': 'Scanning now works offline', 'body': 'Runs on this phone, no network.', 'module': 'claims', 'unread': false, 'urgent': false, 'time': '15 Dec'},
    ],
  };

  Future<bool> readAll() => act('POST', '/platform/alerts/read-all', {}, 'Mark all alerts read');
  Future<bool> readAlert(String id) => act('POST', '/platform/alerts/$id/read', {}, 'Mark alert read');

  Future<bool> saveSettings({String? language, String? textSize, bool? appLock, String platform = 'android'}) => act(
      'PUT',
      '/platform/me/settings',
      {'language': ?language, 'text_size': ?textSize, 'app_lock': ?appLock, 'platform': platform},
      'Save settings');

  // ------------------------------------------------------------------ A04 family home
  Future<Loaded<Json>> familyHome() => fetch('/platform/family-home', demoFamilyHome, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final p = Map<String, dynamic>.from(m['person'] as Map);
        final ex = Map<String, dynamic>.from((m['exercises'] ?? {}) as Map);
        final alert = m['care_alert'] is Map ? Map<String, dynamic>.from(m['care_alert'] as Map) : null;
        final report = m['report'] is Map ? Map<String, dynamic>.from(m['report'] as Map) : null;
        final name = p.s('full_name');
        return {
          ...demoFamilyHome,
          'relation_label': switch (name) {
            'Mitali Das' => const L('your mother', 'আপনার মা', 'आपकी माँ'),
            'Gopal Biswas' => const L('your grandfather', 'আপনার দাদু', 'आपके दादू'),
            _ => const L('family', 'পরিবার', 'परिवार'),
          },
          'person': {'id': p.s('id'), 'name': p.s('full_name'), 'relation': p.s('relation'), 'age': p.i('age'), 'phone': p.s('phone')},
          'linked': [for (final l in m.l('linked')) {'id': l.s('id'), 'name': l.s('full_name'), 'relation': l.s('relation')}],
          'care_alert': alert == null
              ? null
              : {...demoFamilyHome['care_alert'] as Json, 'id': alert['id'], if (alert['title'] != null) 'title': alert['title'], if (alert['body'] != null) 'body': alert['body']},
          'report': report == null ? null : {...demoFamilyHome['report'] as Json, 'id': report['id']},
          'exercises': {'total': ex.i('total', 3), 'done': ex.i('done', 1)},
        };
      });

  static final Json demoFamilyHome = {
    'person': {'id': 'p-mitali', 'name': 'Mitali Das', 'relation': 'family', 'age': 58, 'phone': '9100000001'},
    'relation_label': const L('your mother', 'আপনার মা', 'आपकी माँ'),
    'linked': [
      {'id': 'p-mitali', 'name': 'Mitali Das', 'relation': 'family'},
      {'id': 'p-gopal', 'name': 'Gopal Biswas', 'relation': 'family'},
    ],
    'care_alert': {
      'id': null,
      'title': const L('Less movement since 9 am', 'সকাল ৯টার পর থেকে নড়াচড়া কম', 'सुबह 9 बजे से कम हलचल'),
      'body': const L('No movement in the living room for 2 hours.', 'বসার ঘরে দুই ঘণ্টা নড়াচড়া নেই।', 'बैठक में 2 घंटे से हलचल नहीं।'),
      'time': const L('11:10 am', 'সকাল ১১:১০', 'सुबह 11:10'),
    },
    'report': {
      'id': 'r-dec',
      'title': const L('Blood test, 18 Dec', 'রক্ত পরীক্ষা, ১৮ ডিসেম্বর', 'खून की जाँच, 18 दिसंबर'),
      'body': const L('Signed by the doctor', 'ডাক্তার দেখে সই করেছেন', 'डॉक्टर ने हस्ताक्षर किए'),
    },
    'exercises': {'total': 3, 'done': 1},
  };

  Future<bool> allFine(String patientId, String? alertId) =>
      act('POST', '/platform/family-home/all-fine', {'patient_id': patientId, 'alert_id': ?alertId}, 'All is fine');
}

String _time(String iso) {
  final d = DateTime.tryParse(iso)?.toLocal();
  if (d == null) return iso;
  final now = DateTime.now();
  if (d.year == now.year && d.month == now.month && d.day == now.day) {
    return '${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
  }
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return '${d.day} ${months[d.month - 1]}';
}

String shortTime(String iso) => _time(iso);
