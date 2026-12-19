import 'dart:typed_data';

import 'repository.dart';

/// Claims for the ward nurse: photograph missing claim documents (A01–A07).
/// API: docs/api/claims.md (/claims/app/...).
class ClaimsRepository extends Repository {
  ClaimsRepository(super.api, super.outbox);

  // ------------------------------------------------------------------ A01 / A06
  Future<Loaded<Json>> documents(String tab) => fetch('/claims/app/documents', tab == 'sent' ? demoSent : demoTodo, query: {'tab': tab}, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final counts = Map<String, dynamic>.from((m['counts'] ?? {}) as Map);
        return {
          'counts': {'todo': counts.i('todo'), 'sent_today': counts.i('sent_today')},
          'groups': [
            for (final g in m.l('groups'))
              {
                'claim_id': g.s('claim_id'),
                'patient': (g['patient'] is Map ? g['patient']['name'] : g['patient']) ?? '',
                'bed': g.s('bed', '-'),
                'urgent': g.b('urgent'),
                'due': g.s('discharge_on').isEmpty ? 'Before discharge' : 'Leaves ${_day(g.s('discharge_on'))}',
                'items': [
                  for (final it in g.l('items'))
                    {
                      'request_id': it.s('request_id'),
                      'claim_document_id': it.s('claim_document_id'),
                      'task_id': it.s('task_id'),
                      'doc_type': it.s('doc_type'),
                      'label': it.s('label'),
                      'hint': it.s('where', it.s('when')),
                      'take_again': it.b('take_again'),
                      'from_query': it.b('from_query'),
                      'sent_at': it.s('sent_at'),
                    }
                ],
              }
          ],
        };
      });

  static final Json demoTodo = {
    'counts': {'todo': 4, 'sent_today': 6},
    'groups': [
      {
        'claim_id': 'claim-14',
        'patient': 'Sumit Haldar',
        'bed': '14',
        'urgent': true,
        'due': 'Needed by 2 pm today',
        'items': [
          {'request_id': 'req-1', 'doc_type': 'implant_invoice', 'label': 'Implant sticker', 'hint': 'Sticker sheet in the operation record', 'take_again': false},
          {'request_id': 'req-2', 'doc_type': 'consent', 'label': 'Consent form', 'hint': 'Signature page was blurred', 'take_again': true},
        ],
      },
      {
        'claim_id': 'claim-9',
        'patient': 'Nirmal Pramanik',
        'bed': '9',
        'urgent': false,
        'due': 'Needed by 5 pm today',
        'items': [
          {'request_id': 'req-3', 'doc_type': 'transfusion_note', 'label': 'Blood transfusion note', 'hint': 'In the case file, day 2', 'take_again': false},
        ],
      },
      {
        'claim_id': 'claim-21',
        'patient': 'Shanta Kundu',
        'bed': '21',
        'urgent': false,
        'due': 'Needed tomorrow morning',
        'items': [
          {'request_id': 'req-4', 'doc_type': 'referral', 'label': 'Referral letter', 'hint': 'With the family, ask at the bedside', 'take_again': false},
        ],
      },
    ],
  };

  static final Json demoSent = {
    'counts': {'todo': 0, 'sent_today': 10},
    'groups': [
      {
        'claim_id': 'claim-14',
        'patient': 'Sumit Haldar',
        'bed': '14',
        'urgent': false,
        'due': '',
        'items': [
          {'doc_type': 'consent', 'label': 'Consent form', 'hint': '', 'sent_at': '1:10 pm'},
          {'doc_type': 'implant_invoice', 'label': 'Implant sticker', 'hint': '', 'sent_at': '1:05 pm'},
        ],
      },
    ],
  };

  // ------------------------------------------------------------------ A02/A03/A07 capture
  /// Uploads the photo. The phone has already run its own edge, blur and light checks.
  /// [photo] is the camera JPEG (a blank placeholder in the web demo).
  /// `simulate` (blurred | corner_cut | dark) forces a failed server check for demos.
  Future<Json> capture({String? requestId, String? docType, Uint8List? photo, String? simulate}) async {
    final fallback = simulate == null ? demoPassed : demoFailed;
    if (!online) {
      if (simulate == null) {
        await outbox.queue('POST', '/claims/app/capture', {'request_id': ?requestId, 'doc_type': ?docType}, 'Photo: ${docType ?? 'document'}');
      }
      return {...fallback, 'sent': false};
    }
    try {
      final j = await api.upload('/claims/app/capture',
          bytes: photo ?? Uint8List(4096), filename: 'photo.jpg', fields: {'request_id': ?requestId, 'doc_type': ?docType, 'simulate': ?simulate});
      final m = Map<String, dynamic>.from(j as Map);
      return {
        'result': m.s('result'),
        'checks': [for (final c in m.l('checks')) {'label': c.s('label'), 'passed': c.b('passed')}],
        'label': m.s('label'),
        'tip': m.s('tip'),
        'sent': m.b('sent'),
        'live': true,
      };
    } catch (_) {
      return {...fallback, 'sent': false};
    }
  }

  static final Json demoPassed = {
    'result': 'passed',
    'checks': [
      {'label': 'It is sharp', 'passed': true},
      {'label': 'All four corners are in', 'passed': true},
      {'label': 'The print can be read', 'passed': true},
    ],
    'label': 'Implant sticker',
  };

  static final Json demoFailed = {
    'result': 'failed',
    'checks': [
      {'label': 'The print is blurred', 'passed': false},
      {'label': 'One corner is cut off', 'passed': false},
      {'label': 'The light is fine', 'passed': true},
    ],
    'label': 'Consent form',
    'tip': 'Hold still until the dot turns green.',
  };

  // ------------------------------------------------------------------ A04 claim progress
  Future<Loaded<Json>> progress(String claimId) => fetch('/claims/app/claims/$claimId/progress', demoProgress, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final p = Map<String, dynamic>.from((m['patient'] ?? {}) as Map);
        return {
          'patient': p.s('name'),
          'detail': 'Bed ${m.s('bed', '-')}, ${m.s('scheme')} claim',
          'total': m.i('total'),
          'present': m.i('present'),
          'readiness': m.s('readiness'),
          'readiness_word': m.s('readiness_word'),
          'owed': [
            for (final o in m.l('owed'))
              {'label': o.s('label'), 'state': o.s('state'), 'request_id': o.s('request_id'), 'doc_type': o.s('doc_type')}
          ],
          'documents': [for (final d in m.l('documents').where((d) => d['state'] == 'present')) d.s('label')],
          'timeline': [for (final t in m.l('timeline')) {'label': t.s('label'), 'by': t.s('by'), 'at': t.s('at')}],
        };
      });

  static final Json demoProgress = {
    'patient': 'Sumit Haldar',
    'detail': 'Bed 14, PM-JAY claim. Leaves today at 4 pm.',
    'total': 12,
    'present': 10,
    'readiness': 'not_ready',
    'readiness_word': 'Not ready',
    'owed': [
      {'label': 'Implant sticker', 'state': 'missing', 'request_id': 'req-1', 'doc_type': 'implant_invoice'},
      {'label': 'Consent form, signature page', 'state': 'unreadable', 'request_id': 'req-2', 'doc_type': 'consent'},
    ],
    'documents': ['Insurance card', 'Admission note', 'Operation note', 'Discharge summary', 'Final bill', 'Lab reports', 'X-ray', 'ID proof', 'Pre-auth letter', 'Nursing chart'],
    'timeline': [
      {'label': 'Soma Dutta at the desk asked for two photos', 'by': '', 'at': 'Today, 11:50 am'},
      {'label': 'The check ran and found six things to fix', 'by': '', 'at': 'Today, 11:42 am'},
      {'label': 'You sent the operation note', 'by': '', 'at': '16 Dec, 9:10 am'},
      {'label': 'Soma Dutta started the claim', 'by': '', 'at': '14 Dec, 9:40 pm'},
    ],
  };

  // ------------------------------------------------------------------ A05 query task
  Future<Loaded<Json>> queryTask(String id) => fetch('/claims/app/query-tasks/$id', demoQuery, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final pq = m['query'] is Map ? Map<String, dynamic>.from(m['query'] as Map) : <String, dynamic>{};
        return {
          'id': m.s('id'),
          'due': pq.s('due_on').isEmpty ? m.s('due_at') : pq.s('due_on'),
          'label': m.s('label'),
          'patient': '${m.s('patient')}, bed ${m.s('bed', '-')}',
          'why': pq.s('query_text', m.s('title')),
          'steps': [m.s('where'), 'Photograph the whole page. Take the back too if it has writing.'],
          'asked_by': m.s('requested_by', 'Insurance desk'),
          'request_id': m.s('request_id'),
          'doc_type': m.s('doc_type'),
          'done': m.b('done'),
        };
      });

  static final Json demoQuery = {
    'id': 'q-7',
    'due': '21 Dec',
    'label': 'Nursing chart, 10 Dec',
    'patient': 'Mitali Ghosh, was in bed 7',
    'why': 'The payer wants to see why she stayed one more day. The evening entry with her fever is the one that matters.',
    'steps': [
      'She left on 12 Dec. Her case file is on the records shelf at the nurses’ station.',
      'Open the nursing chart to 10 Dec.',
      'Photograph the whole page. Take the back too if it has writing.',
    ],
    'asked_by': 'Soma Dutta',
    'request_id': 'req-q7',
    'doc_type': 'nursing_chart',
    'done': false,
  };

  Future<bool> cannotFind(String taskId) => act('POST', '/claims/app/query-tasks/$taskId/cannot-find', {}, 'Page cannot be found');
}

String _day(String iso) {
  final d = DateTime.tryParse(iso);
  if (d == null) return iso;
  final now = DateTime.now();
  if (d.year == now.year && d.month == now.month && d.day == now.day) return 'today';
  const m = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return '${d.day} ${m[d.month - 1]}';
}
