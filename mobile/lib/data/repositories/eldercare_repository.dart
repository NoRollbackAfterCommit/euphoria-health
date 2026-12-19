import '../../ui/core/i18n.dart';
import 'repository.dart';

/// Elder Care for family members (A01–A09). The home box does the sensing;
/// the app only shows what it reports. API: docs/api/eldercare.md (/eldercare/family/...).
class EldercareRepository extends Repository {
  EldercareRepository(super.api, super.outbox);

  String? homeId;

  Map<String, String>? get _q => homeId == null ? null : {'home_id': homeId!};

  static String hm(dynamic iso) {
    final d = DateTime.tryParse('$iso')?.toLocal();
    if (d == null) return '$iso';
    return '${d.hour}:${d.minute.toString().padLeft(2, '0')}';
  }

  static int _minsAgo(dynamic iso) {
    final d = DateTime.tryParse('$iso');
    return d == null ? 0 : DateTime.now().difference(d).inMinutes.clamp(0, 99999);
  }

  static L roomName(String en) => switch (en.toLowerCase()) {
        'bedroom' => const L('Bedroom', 'শোবার ঘর', 'शयनकक्ष'),
        'bathroom' => const L('Bathroom', 'বাথরুম', 'बाथरूम'),
        'kitchen' => const L('Kitchen', 'রান্নাঘর', 'रसोई'),
        'living room' => const L('Living room', 'বসার ঘর', 'बैठक'),
        'front door' => const L('Front door', 'সদর দরজা', 'मुख्य दरवाज़ा'),
        'veranda door' => const L('Veranda door', 'বারান্দার দরজা', 'बरामदे का दरवाज़ा'),
        _ => L(en, en),
      };

  // ------------------------------------------------------------------ A01 / A07 / A09
  Future<Loaded<Json>> home(String? force) async {
    final r = await fetch<Json>('/eldercare/family/home', demoHome, query: _q, parse: (j) {
      final m = Map<String, dynamic>.from(j as Map);
      homeId = '${(m['home'] as Map?)?['id'] ?? homeId}';
      final la = m['last_activity'] is Map ? Map<String, dynamic>.from(m['last_activity'] as Map) : null;
      final rem = m.l('reminders_today');
      final p = m['pause'] is Map ? Map<String, dynamic>.from(m['pause'] as Map) : null;
      final off = m['offline'] is Map ? Map<String, dynamic>.from(m['offline'] as Map) : null;
      final sleep = m.d('sleep_hours', 6.67);
      return {
        ...demoHome,
        'state': m.s('state', 'all_well'),
        'resident': m.s('resident', 'Gopal Biswas'),
        'address': m['home'] is Map ? '${(m['home'] as Map)['address_line']}' : demoHome['address'],
        'phone': m.s('resident_phone', '[PHONE]'),
        if (la != null) 'last_room': roomName('${la['room']}'),
        if (la != null) 'last_mins': _minsAgo(la['at']),
        'sleep': '${sleep.floor()}h ${((sleep - sleep.floor()) * 60).round()}m',
        'meds_taken': rem.where((x) => x['status'] == 'taken').length,
        'meds_total': rem.isEmpty ? 3 : rem.length,
        'open_alert': m['open_alert'] is Map ? '${(m['open_alert'] as Map)['id']}' : null,
        'pause_until': p == null ? demoHome['pause_until'] : hm(p['until']),
        'offline_since': off == null ? demoHome['offline_since'] : hm(off['since']),
      };
    });
    if (force == null) return r;
    return Loaded({...r.data, 'state': force}, live: r.live, savedAt: r.savedAt);
  }

  static final Json demoHome = {
    'state': 'all_well',
    'resident': 'Gopal Biswas',
    'address': '14 Rashbehari Avenue, Ballygunge',
    'phone': '[PHONE]',
    'woke': '6:10',
    'last_room': const L('Living room', 'বসার ঘর', 'बैठक'),
    'last_mins': 4,
    'sleep': '6h 40m',
    'meds_taken': 1,
    'meds_total': 3,
    'next_med': '1:30',
    'activity': [0, 0, 0, 0, 0, 1, 6, 14, 18, 10, 12, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    'open_alert': null,
    'pause_since': '11:30',
    'pause_until': '6:00',
    'pause_left': const L('3 h 20 min more', 'আরও ৩ ঘণ্টা ২০ মিনিট', '3 घंटे 20 मिनट और'),
    'offline_since': '9:12',
    'offline_last': '9:10',
  };

  // ------------------------------------------------------------------ A02 possible fall
  Future<Loaded<Json>> alert(String id) => fetch('/eldercare/family/alerts/$id', demoAlert, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final trig = m['trigger'] is Map ? Map<String, dynamic>.from(m['trigger'] as Map) : <String, dynamic>{};
        final nxt = m['next_contact'] is Map ? Map<String, dynamic>.from(m['next_contact'] as Map) : null;
        return {
          ...demoAlert,
          'id': m.s('id', id),
          'kind': m.s('kind', 'possible_fall'),
          'status': m.s('status'),
          'time': hm(m['raised_at']),
          'room': trig['room'] != null ? roomName('${trig['room']}') : demoAlert['room'],
          'resident': m.s('resident', 'Gopal Biswas'),
          'voice_check': m.s('voice_check', 'no_answer'),
          'next': nxt == null ? null : {'name': nxt.s('full_name'), 'relation': nxt.s('relation')},
        };
      });

  static final Json demoAlert = {
    'id': 'al-1',
    'kind': 'possible_fall',
    'status': 'open',
    'time': '10:42',
    'room': const L('Bathroom', 'বাথরুম', 'बाथरूम'),
    'resident': 'Gopal Biswas',
    'voice_check': 'no_answer',
    'next': {'name': 'Mitali Das', 'relation': 'Daughter'},
  };

  Future<bool> respond(String id, String response) => act('POST', '/eldercare/family/alerts/$id/respond', {'response': response}, 'Alert: $response');

  // ------------------------------------------------------------------ A03 timeline
  Future<Loaded<Json>> timeline(String id) => fetch('/eldercare/family/alerts/$id/timeline', demoTimeline, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final a = Map<String, dynamic>.from((m['alert'] ?? {}) as Map);
        return {
          'status': a.s('status'),
          'outcome': a.s('outcome', 'real'),
          'note': a['outcome_note'] == null ? demoTimeline['note'] : L(a.s('outcome_note'), a.s('outcome_note')),
          'closed': hm(a['closed_at']),
          'time': hm(a['raised_at']),
          'events': [
            for (final e in m.l('events'))
              {
                'time': hm(e['at']),
                'kind': e.s('kind'),
                'title': switch (e.s('kind')) {
                  'raised' => const L('Sensor noticed a possible fall', 'সেন্সর পড়ে যাওয়া ধরল', 'सेंसर ने गिरना पकड़ा'),
                  'voice_check' => const L('Home box asked, no answer', 'বাক্সের প্রশ্নে উত্তর আসেনি', 'बॉक्स के सवाल का जवाब नहीं'),
                  'closed' => const L('Alert closed', 'সতর্কবার্তা বন্ধ হল', 'अलर्ट बंद'),
                  _ => L('${e.s('label')} was told', '${e.s('label')}কে জানানো হল', '${e.s('label')} को बताया'),
                },
                'sub': e['response'] == null ? (e.s('kind') == 'told' ? const L('No answer', 'ফোন ধরা হয়নি', 'जवाब नहीं') : null) : L(e.s('response'), e.s('response')),
              }
          ],
        };
      });

  static final Json demoTimeline = {
    'status': 'closed',
    'outcome': 'real',
    'time': '10:42',
    'closed': '11:10',
    'note': const L(
      'Dadu slipped on the wet floor and sat down. No injury. Rina Sarkar is with him now. Written by Sharmila Guha, care desk.',
      'দাদু ভেজা মেঝেতে পা পিছলে বসে পড়েছিলেন। চোট লাগেনি। রিনা সরকার এখন পাশে আছেন। লিখেছেন শর্মিলা গুহ, কেয়ার ডেস্ক।',
      'दादू गीले फ़र्श पर फिसलकर बैठ गए थे। चोट नहीं लगी। रीना सरकार अभी साथ हैं। — शर्मिला गुहा, केयर डेस्क',
    ),
    'events': [
      {'time': '10:42', 'kind': 'raised', 'title': const L('Sensor noticed a possible fall', 'সেন্সর পড়ে যাওয়া ধরল', 'सेंसर ने गिरना पकड़ा'), 'sub': const L('No answer to the home box', 'বাক্সের প্রশ্নে উত্তর আসেনি', 'बॉक्स के सवाल का जवाब नहीं')},
      {'time': '10:43', 'kind': 'told', 'title': const L('You were told in the app', 'আপনাকে অ্যাপে জানানো হল', 'आपको ऐप में बताया'), 'sub': const L('Call at 10:45, not answered', '১০:৪৫-এ ফোন, ধরা হয়নি', '10:45 पर फ़ोन, नहीं उठा')},
      {'time': '10:47', 'kind': 'told', 'title': const L('Mitali Das was told and called', 'মিতালী দাসকে জানানো ও ফোন করা হল', 'मिताली दास को बताया और फ़ोन किया'), 'sub': const L('Not answered', 'ফোন ধরা হয়নি', 'नहीं उठा')},
      {'time': '10:51', 'kind': 'desk', 'title': const L('Care desk called Dadu', 'কেয়ার ডেস্ক দাদুকে ফোন করল', 'केयर डेस्क ने दादू को फ़ोन किया'), 'sub': const L('He spoke but could not get up', 'দাদু কথা বলেছেন, উঠতে পারছিলেন না', 'बात की, उठ नहीं पा रहे थे')},
      {'time': '10:53', 'kind': 'told', 'title': const L('Rina Sarkar was called', 'রিনা সরকারকে ফোন করা হল', 'रीना सरकार को फ़ोन किया'), 'sub': const L('Neighbour, has the key', 'প্রতিবেশী, তাঁর কাছে চাবি আছে', 'पड़ोसी, चाबी है')},
      {'time': '10:58', 'kind': 'arrived', 'title': const L('Rina Sarkar reached Dadu', 'রিনা সরকার দাদুর কাছে পৌঁছলেন', 'रीना सरकार दादू के पास पहुँचीं'), 'sub': null},
      {'time': '11:10', 'kind': 'closed', 'title': const L('Alert closed by the care desk', 'কেয়ার ডেস্ক সতর্কবার্তা বন্ধ করল', 'केयर डेस्क ने अलर्ट बंद किया'), 'sub': null},
    ],
  };

  // ------------------------------------------------------------------ A04 yesterday
  Future<Loaded<Json>> yesterday() => fetch('/eldercare/family/summary/yesterday', demoYesterday, query: _q, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final s = m['summary'] is Map ? Map<String, dynamic>.from(m['summary'] as Map) : <String, dynamic>{};
        final hourly = [for (final h in (m['hourly_activity'] as List? ?? const [])) (h as num).toInt()];
        final sleep = s.d('sleep_hours', 7.17);
        final active = s.d('active_hours', 9.33);
        String hmText(double h) => '${h.floor()}h ${((h - h.floor()) * 60).round()}m';
        return {
          ...demoYesterday,
          'day': m.s('day', demoYesterday['day'] as String),
          'normal': m.s('state') == 'normal',
          'active': hmText(active),
          'sleep': hmText(sleep),
          'meds': '${s.i('medicines_taken', 3)}/${s.i('medicines_due', 3)}',
          'alerts': s.i('alerts_count'),
          if (hourly.length == 24) 'hourly': hourly,
        };
      });

  static final Json demoYesterday = {
    'day': '2026-12-18',
    'normal': true,
    'active': '9h 20m',
    'sleep': '7h 10m',
    'meds': '3/3',
    'alerts': 0,
    'hourly': [0, 0, 2, 0, 0, 4, 22, 38, 41, 30, 26, 35, 28, 12, 6, 10, 24, 33, 30, 28, 20, 14, 4, 0],
  };

  // ------------------------------------------------------------------ A05 medicines
  Future<Loaded<Json>> medicines() => fetch('/eldercare/family/medicines', demoMedicines, query: _q, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final today = m.l('today');
        if (today.isEmpty) return demoMedicines;
        final hist = m.l('history');
        return {
          'today': [
            for (final r in today)
              {
                'time': r.s('time_of_day').length >= 5 ? r.s('time_of_day').substring(0, 5) : r.s('time_of_day'),
                'label': L(r.s('label'), r.s('label')),
                'status': r.s('status', 'due'),
                'note': r['confirmed_at'] != null ? L('Confirmed at ${hm(r['confirmed_at'])}', '${hm(r['confirmed_at'])}-এ নেওয়া হয়েছে', '${hm(r['confirmed_at'])} पर लिया') : null,
              }
          ],
          'week': [for (final h in hist) {'day': h.s('day'), 'taken': h.i('taken'), 'total': h.i('taken') + h.i('missed')}],
        };
      });

  static final Json demoMedicines = {
    'today': [
      {'time': '8:00', 'label': const L('Blood pressure tablet', 'প্রেশারের ওষুধ', 'बीपी की गोली'), 'status': 'taken', 'note': const L('Said “yes” at 8:05', '৮:০৫-এ দাদু বলেছেন “হ্যাঁ”', '8:05 पर “हाँ” कहा')},
      {'time': '1:30', 'label': const L('Sugar tablet', 'সুগারের ওষুধ', 'शुगर की गोली'), 'status': 'missed', 'note': const L('Reminded twice', 'দু’বার মনে করানো হয়েছে', 'दो बार याद दिलाया')},
      {'time': '9:00', 'label': const L('Calcium and vitamin D', 'ক্যালসিয়াম ও ভিটামিন ডি', 'कैल्शियम और विटामिन डी'), 'status': 'due', 'note': const L('The box will remind on time', 'বাক্স সময়মতো মনে করাবে', 'बॉक्स समय पर याद दिलाएगा')},
    ],
    'week': [
      {'day': '2026-12-12', 'taken': 3, 'total': 3},
      {'day': '2026-12-13', 'taken': 3, 'total': 3},
      {'day': '2026-12-14', 'taken': 2, 'total': 3},
      {'day': '2026-12-15', 'taken': 3, 'total': 3},
      {'day': '2026-12-16', 'taken': 3, 'total': 3},
      {'day': '2026-12-17', 'taken': 2, 'total': 3},
      {'day': '2026-12-18', 'taken': 3, 'total': 3},
    ],
  };

  // ------------------------------------------------------------------ A06 contacts
  Future<Loaded<Json>> contacts() => fetch('/eldercare/family/contacts', demoContacts, query: _q, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        if (m['home_id'] != null) homeId = '${m['home_id']}';
        return {
          'items': [
            for (final c in m.l('items'))
              {
                'id': c.s('id'),
                'name': c.s('full_name'),
                'relation': L(c.s('relation'), c.s('relation')),
                'reach': (c['reach_by'] as List? ?? const []).join(', '),
                'hours': () {
                  final h = Map<String, dynamic>.from((c['available_hours'] ?? {}) as Map);
                  final f = h.s('from', '00:00'), t = h.s('to', '23:59');
                  return f == '00:00' && t.startsWith('23:59') ? const L('Day and night', 'সারা দিন-রাত', 'दिन-रात') : L('$f – $t', '$f – $t');
                }(),
                'desk': c.b('is_care_desk'),
              }
          ],
          'night_gap': m.b('night_gap'),
          'gap_hours': m.s('night_gap_hours', '23:00–07:00'),
        };
      });

  static final Json demoContacts = {
    'items': [
      {'id': 'c1', 'name': 'Ritwik Das', 'relation': const L('You, grandson', 'আপনি, নাতি', 'आप, पोता'), 'reach': 'app, call', 'hours': const L('Day and night', 'সারা দিন-রাত', 'दिन-रात'), 'desk': false},
      {'id': 'c2', 'name': 'Mitali Das', 'relation': const L('Daughter', 'মেয়ে', 'बेटी'), 'reach': 'app, call', 'hours': const L('7 am – 11 pm', 'সকাল ৭টা – রাত ১১টা', 'सुबह 7 – रात 11'), 'desk': false},
      {'id': 'c3', 'name': 'Rina Sarkar', 'relation': const L('Neighbour, has the key', 'প্রতিবেশী, চাবি আছে', 'पड़ोसी, चाबी है'), 'reach': 'call, sms', 'hours': const L('6 am – 10 pm', 'সকাল ৬টা – রাত ১০টা', 'सुबह 6 – रात 10'), 'desk': false},
      {'id': 'c4', 'name': 'Meghna care desk', 'relation': const L('Sees every alert. Always last.', 'সব সতর্কবার্তা দেখে। সবসময় শেষে।', 'हर अलर्ट देखता है। हमेशा आख़िर में।'), 'reach': 'call', 'hours': const L('Day and night', 'সারা দিন-রাত', 'दिन-रात'), 'desk': true},
    ],
    'night_gap': true,
    'gap_hours': '23:00–06:00',
  };

  Future<bool> reorder(List<String> ids) => act('PUT', '/eldercare/family/contacts/order', {'home_id': ?homeId, 'contact_ids': ids}, 'People to alert order');

  // ------------------------------------------------------------------ A08 sensors
  Future<Loaded<Json>> sensors() => fetch('/eldercare/family/sensors', demoSensors, query: _q, parse: (j) {
        final m = Map<String, dynamic>.from(j as Map);
        final rows = m.l('sensors');
        if (rows.isEmpty) return demoSensors;
        final box = m['box'] is Map ? Map<String, dynamic>.from(m['box'] as Map) : <String, dynamic>{};
        return {
          'box_online': box.s('status', 'online') == 'online',
          'items': [
            for (final s in rows)
              {'room': roomName(s.s('room')), 'kind': s.s('kind'), 'battery': s['battery_pct'] is num ? (s['battery_pct'] as num).toInt() : null, 'status': s.s('status', 'ok')}
          ],
        };
      });

  static final Json demoSensors = {
    'box_online': true,
    'items': [
      {'room': const L('Bedroom', 'শোবার ঘর', 'शयनकक्ष'), 'kind': 'radar_fall', 'battery': null, 'status': 'ok'},
      {'room': const L('Bathroom', 'বাথরুম', 'बाथरूम'), 'kind': 'radar_fall', 'battery': null, 'status': 'ok'},
      {'room': const L('Kitchen', 'রান্নাঘর', 'रसोई'), 'kind': 'motion', 'battery': 82, 'status': 'ok'},
      {'room': const L('Living room', 'বসার ঘর', 'बैठक'), 'kind': 'motion', 'battery': 76, 'status': 'ok'},
      {'room': const L('Front door', 'সদর দরজা', 'मुख्य दरवाज़ा'), 'kind': 'door', 'battery': 64, 'status': 'ok'},
      {'room': const L('Veranda door', 'বারান্দার দরজা', 'बरामदे का दरवाज़ा'), 'kind': 'door', 'battery': 8, 'status': 'low_battery'},
      {'room': const L('With Dadu', 'দাদুর কাছে', 'दादू के पास'), 'kind': 'help_button', 'battery': 58, 'status': 'ok'},
    ],
  };
}
