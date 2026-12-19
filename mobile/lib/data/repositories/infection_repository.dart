import 'repository.dart';

/// Infection Watch nurse app (A01–A06). API: docs/api/infection.md.
class InfectionRepository extends Repository {
  InfectionRepository(super.api, super.outbox);

  static String _day(dynamic iso) {
    final d = DateTime.tryParse('$iso')?.toLocal();
    if (d == null) return '';
    const m = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    return '${d.day} ${m[d.month - 1]}';
  }

  static String _hm(dynamic iso) {
    final d = DateTime.tryParse('$iso')?.toLocal();
    if (d == null) return '';
    return '${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
  }

  static String waited(int? minutes) {
    if (minutes == null) return '';
    if (minutes < 60) return '$minutes min';
    if (minutes < 60 * 48) return '${minutes ~/ 60} h';
    return '${minutes ~/ 1440} d';
  }

  // ------------------------------------------------------------------ A01 / A06
  Future<Loaded<Json>> alerts(String tab) => fetch('/infection/alerts', tab == 'decided' ? demoDecided : demoAlerts, query: {'tab': tab}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final li = Map<String, dynamic>.from((m['last_import'] ?? {}) as Map);
        return {
          'last_import': {'status': li.s('status', 'complete'), 'time': _hm(li['finished_at'])},
          'items': [
            for (final i in m.l('items'))
              {
                'id': i.s('id'),
                'kind': i.s('kind'),
                'state': i.s('state'),
                'title': i.s('title'),
                'ward': i.s('ward'),
                'organism': i.s('organism'),
                'count': i['count'],
                'waiting': waited(i['waiting_minutes'] is num ? (i['waiting_minutes'] as num).toInt() : null),
                'by': i.s('decided_by'),
              }
          ],
        };
      });

  static final Json demoAlerts = {
    'last_import': {'status': 'failed', 'time': '02:10'},
    'items': [
      {'id': 'cl-4b', 'kind': 'cluster', 'state': 'review_required', 'title': 'Possible cluster in Ward 4B', 'ward': 'Ward 4B', 'organism': 'Klebsiella pneumoniae', 'count': 3, 'waiting': '2 h'},
      {'id': '', 'kind': 'device', 'state': 'review_required', 'title': '3 device-associated candidates', 'ward': 'Intensive care', 'organism': '', 'count': 3, 'waiting': '5 h'},
      {'id': '', 'kind': 'watch', 'state': 'watch', 'title': "Last night's pharmacy import failed", 'ward': 'Pharmacy data', 'organism': '', 'count': null, 'waiting': 'Since 02:10'},
    ],
  };

  static final Json demoDecided = {
    'last_import': {'status': 'complete', 'time': '02:10'},
    'items': [
      {'id': 'cl-icu', 'kind': 'cluster', 'state': 'dismissed', 'title': 'Cluster in Intensive care', 'ward': 'Intensive care', 'organism': 'Acinetobacter baumannii', 'count': 2, 'by': 'Sr. Rupa Saha'},
      {'id': 'cl-2a', 'kind': 'cluster', 'state': 'confirmed', 'title': 'Cluster in Ward 2A', 'ward': 'Ward 2A', 'organism': 'MRSA', 'count': 3, 'by': 'Sr. Rupa Saha'},
    ],
  };

  // ------------------------------------------------------------------ A02 cluster
  Future<Loaded<Json>> cluster(String id) => fetch('/infection/clusters/$id', demoCluster, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final resistant = [for (final p in m.l('pattern')) if (p.s('result') == 'R') p.s('antibiotic')];
        final susceptible = [for (final p in m.l('pattern')) if (p.s('result') == 'S') p.s('antibiotic')];
        return {
          'id': m.s('id'),
          'status': m.s('status'),
          'ward': m.s('ward'),
          'organism': m.s('organism'),
          'resistant': resistant.isEmpty ? m.s('resistance_pattern') : resistant.join(', '),
          'susceptible': susceptible.join(', '),
          'waiting': waited(m['waiting_minutes'] is num ? (m['waiting_minutes'] as num).toInt() : null),
          'window_days': m.i('window_days', 6),
          'patients': [
            for (final p in m.l('patients')) {'bed': p.s('bed', '?'), 'name': '${p.s('name')}${p['age'] != null ? ', ${p['age']}' : ''}', 'sample': '${p.s('sample')}, ${_day(p['collected_at'])}'}
          ],
          'checks': [for (final c in m.l('checks')) {'label': c.s('label'), 'detail': c.s('detail'), 'ok': c.b('ok'), 'source': c.s('source')}],
          'weekly': [for (final w in m.l('weekly')) w.i('count')],
          'decide_as': (m['decide_as'] as Map?)?['name'] ?? '',
          'reviewed_by': m.s('reviewed_by'),
        };
      });

  static final Json demoCluster = {
    'id': 'cl-4b',
    'status': 'possible',
    'ward': 'Ward 4B',
    'organism': 'Klebsiella pneumoniae',
    'resistant': 'meropenem, ceftriaxone, ciprofloxacin, gentamicin',
    'susceptible': 'amikacin',
    'waiting': '2 h',
    'window_days': 6,
    'patients': [
      {'bed': '9', 'name': 'Tapan Mahato, 71', 'sample': 'Sputum, 18 Dec'},
      {'bed': '12', 'name': 'Bimal Ghosh, 67', 'sample': 'Urine, 13 Dec'},
      {'bed': '14', 'name': 'Sk. Anwar Ali, 54', 'sample': 'Blood, 16 Dec'},
    ],
    'checks': [
      {'label': 'Same organism', 'detail': 'Klebsiella pneumoniae in all 3 cultures', 'ok': true, 'source': 'Lab reports'},
      {'label': 'Same resistance pattern', 'detail': '5 of 5 antibiotics match', 'ok': true, 'source': 'Susceptibility results'},
      {'label': 'Same ward, after admission', 'detail': 'Every sample on day 3 or later', 'ok': true, 'source': 'Bed history'},
      {'label': "Above the ward's baseline", 'detail': 'No earlier week had more than one', 'ok': true, 'source': 'Ward baseline, 12 weeks'},
    ],
    'weekly': [0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 3],
    'decide_as': '',
    'reviewed_by': '',
  };

  // ------------------------------------------------------------------ A03 checklist
  Future<Loaded<Json>> checklist(String id) async {
    final r = await fetch<Json>('/infection/clusters/$id/checklist', demoChecklist, parse: (j) {
      final m = Map<String, dynamic>.from(j as Map);
      final items = m.l('items');
      if (items.isEmpty) return demoChecklist;
      return {'items': [for (final i in items) {'key': i.s('key'), 'label': i.s('label'), 'done': i.b('done')}], 'note': m.s('note')};
    });
    return r;
  }

  static final Json demoChecklist = {
    'note': '',
    'items': [
      {'key': 'signs', 'label': 'Signs are up at beds 9, 12 and 14', 'done': true},
      {'key': 'hand_rub', 'label': 'Hand rub is at each of the three beds', 'done': true},
      {'key': 'ppe', 'label': 'Gloves and gowns are stocked at the bay', 'done': true},
      {'key': 'equipment', 'label': 'Shared equipment is listed and cleaned', 'done': false},
      {'key': 'staff', 'label': 'Staff who cared for all three are listed', 'done': false},
      {'key': 'in_charge', 'label': 'Ward in-charge has been told', 'done': false},
      {'key': 'cleaning', 'label': 'Cleaning rota for the bay is checked', 'done': false},
    ],
  };

  /// Saved offline first; the PUT is idempotent so a later sync is safe.
  Future<bool> saveChecklist(String id, List<Json> items, String note, {bool finished = false}) =>
      act('PUT', '/infection/clusters/$id/checklist', {'items': items, 'note': note.isEmpty ? null : note, 'finished': finished}, 'Ward round checklist');

  // ------------------------------------------------------------------ A04 decide
  Future<Loaded<Json>> reasons() => fetch('/infection/decision-reasons', demoReasons, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        return {
          'confirm': [for (final r in m.l('confirm')) {'key': r.s('key'), 'label': r.s('label')}],
          'dismiss': [for (final r in m.l('dismiss')) {'key': r.s('key'), 'label': r.s('label')}],
        };
      });

  static final Json demoReasons = {
    'confirm': [
      {'key': 'shared_bay', 'label': 'The three patients shared a bay'},
      {'key': 'shared_equipment', 'label': 'Shared equipment was used'},
      {'key': 'same_staff', 'label': 'The same staff cared for all three'},
      {'key': 'pattern_enough', 'label': 'No link found yet, the pattern is enough'},
    ],
    'dismiss': [
      {'key': 'different_bays', 'label': 'Patients were never in the same bay'},
      {'key': 'admitted_with_it', 'label': 'Infection was present on admission'},
      {'key': 'contaminant', 'label': 'Likely a sample contaminant'},
    ],
  };

  Future<bool> decide(String id, String decision, List<String> reasons, String note) =>
      act('POST', '/infection/clusters/$id/decision', {'decision': decision, 'reasons': reasons, 'note': note.isEmpty ? null : note}, 'Cluster ${decision}ed');

  // ------------------------------------------------------------------ A05 tell the team
  Future<Loaded<Json>> message(String id) => fetch('/infection/clusters/$id/message', demoMessage, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        return {
          'time': m.s('confirmed_time'),
          'body': m.s('body'),
          'recipients': [for (final r in m.l('recipients')) {'name': r.s('name'), 'role': r.s('role')}],
        };
      });

  static final Json demoMessage = {
    'time': '11:20',
    'body':
        'Confirmed cluster in Ward 4B. Klebsiella pneumoniae, resistant to meropenem and ceftriaxone, in three patients in beds 9, 12 and 14. Samples from 13 to 18 Dec. All three are in bay 2 and share one suction machine. Please review today.',
    'recipients': [
      {'name': 'Dr. Kaushik Pal', 'role': 'Microbiologist'},
      {'name': 'Sr. Mousumi Bera', 'role': 'Ward 4B in-charge'},
    ],
  };

  Future<bool> notify(String id, String body) => act('POST', '/infection/clusters/$id/notify', {'body': body}, 'Tell the team');
}
