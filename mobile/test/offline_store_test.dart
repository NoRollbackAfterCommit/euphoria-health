import 'dart:convert';

import 'package:drift/native.dart';
import 'package:euphoria_health/data/local/app_database.dart';
import 'package:euphoria_health/data/repositories/physio_repository.dart';
import 'package:euphoria_health/data/repositories/repository.dart';
import 'package:euphoria_health/data/services/api_client.dart';
import 'package:euphoria_health/data/services/drift_local_store.dart';
import 'package:euphoria_health/data/services/local_store.dart';
import 'package:euphoria_health/data/services/outbox.dart';
import 'package:euphoria_health/device/pose.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// A fake hospital server: records each request and answers with [reply].
class FakeServer {
  final requests = <String>[];
  http.Response Function(http.Request r) reply = (_) => http.Response('{}', 200);

  ApiClient client({String? token = 't'}) => ApiClient(
        baseUrl: 'http://server/api',
        client: MockClient((r) async {
          requests.add('${r.method} ${r.url.path.replaceFirst('/api', '')}');
          return reply(r);
        }),
      )..token = token;
}

class _Repo extends Repository {
  _Repo(super.api, super.outbox);
}

void main() {
  late DriftLocalStore store;
  late FakeServer server;
  late DateTime now;

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    store = DriftLocalStore(AppDatabase(NativeDatabase.memory()));
    server = FakeServer();
    now = DateTime(2026, 12, 19, 10);
  });
  tearDown(() => store.close());

  Outbox outboxFor(ApiClient api) => Outbox(api, store, clock: () => now)..userId = 'u1';

  group('outbox flush', () {
    test('app and background flushing at once send each item exactly once', () async {
      final slow = FakeServer();
      final api = ApiClient(
        baseUrl: 'http://server/api',
        client: MockClient((r) async {
          slow.requests.add('${r.method} ${r.url.path.replaceFirst('/api', '')}');
          await Future<void>.delayed(const Duration(milliseconds: 20));
          return http.Response('{}', 200);
        }),
      )..token = 't';
      final app = outboxFor(api);
      final background = outboxFor(api); // a second runner on the same database
      await app.queue('POST', '/claims/a', {}, 'a');
      await app.queue('POST', '/claims/b', {}, 'b');

      final sent = await Future.wait([app.flush(), background.flush()]);
      expect(sent.reduce((x, y) => x + y), 2);
      expect(slow.requests, ['POST /claims/a', 'POST /claims/b']);
      expect(await store.outbox(), isEmpty);
    });

    test('a claim left by a crashed sender is picked up after the lease ends', () async {
      final outbox = outboxFor(server.client());
      await outbox.queue('POST', '/claims/a', {}, 'a');
      final id = (await store.outbox()).single.id;
      expect(await store.claimOutbox(id, now.add(Outbox.sendLease), now: now), isTrue);
      expect(await outbox.flush(force: true), 0, reason: 'still locked by the other runner');
      now = now.add(Outbox.sendLease + const Duration(seconds: 1));
      expect(await outbox.flush(), 1);
      expect(server.requests, ['POST /claims/a']);
    });

    test('sends everything oldest first and empties the outbox', () async {
      final outbox = outboxFor(server.client());
      await outbox.queue('POST', '/infection/clusters/a/decision', {'d': 1}, 'one');
      await outbox.queue('PUT', '/platform/me/settings', {'d': 2}, 'two');
      await outbox.queue('POST', '/infection/clusters/b/decision', {'d': 3}, 'three');
      expect(outbox.waiting, 3);

      expect(await outbox.flush(), 3);
      expect(server.requests, ['POST /infection/clusters/a/decision', 'PUT /platform/me/settings', 'POST /infection/clusters/b/decision']);
      expect(outbox.items, isEmpty);
      expect(await store.outbox(), isEmpty);
    });

    test('no network: backs off, keeps order, then sends when due', () async {
      final outbox = outboxFor(server.client());
      await outbox.queue('POST', '/aftercare/a', {}, 'first');
      await outbox.queue('POST', '/claims/b', {}, 'second');

      server.reply = (_) => throw http.ClientException('no route to host');
      expect(await outbox.flush(), 0);
      expect(server.requests, hasLength(1), reason: 'stops at the first network failure');
      final first = outbox.items.first;
      expect(first.attempts, 1);
      expect(first.status, OutboxStatus.pending);
      expect(first.lastError, contains('no route'));
      expect(first.nextAttemptAt, now.add(const Duration(seconds: 10)));

      // The aftercare item is still backing off; the claims item (another module) may go.
      server.reply = (_) => http.Response('{}', 200);
      now = now.add(const Duration(seconds: 5));
      expect(await outbox.flush(), 1);
      expect(server.requests.skip(1), ['POST /claims/b']);
      expect(outbox.items.single.label, 'first');

      now = now.add(const Duration(seconds: 6));
      expect(await outbox.flush(), 1);
      expect(server.requests.last, 'POST /aftercare/a');
      expect(outbox.items, isEmpty);
    });

    test('a server error holds that module in order; other modules still go', () async {
      final outbox = outboxFor(server.client());
      await outbox.queue('POST', '/physio/me/sessions/1/sets', {'set_no': 1}, 'set 1');
      await outbox.queue('POST', '/physio/me/sessions/1/sets', {'set_no': 2}, 'set 2');
      await outbox.queue('POST', '/eldercare/alerts/9/respond', {}, 'respond');

      server.reply = (r) => r.url.path.contains('physio') ? http.Response('{"detail":"down"}', 503) : http.Response('{}', 200);
      expect(await outbox.flush(), 1);
      expect(server.requests, ['POST /physio/me/sessions/1/sets', 'POST /eldercare/alerts/9/respond']);
      expect(outbox.items.map((i) => i.label), ['set 1', 'set 2']);
      expect(outbox.items.first.attempts, 1);
      expect(outbox.items.last.attempts, 0, reason: 'set 2 waits behind set 1');

      server.reply = (r) => http.Response('{}', 200);
      expect(await outbox.flush(force: true), 2);
      final bodies = server.requests.skip(2).toList();
      expect(bodies, ['POST /physio/me/sessions/1/sets', 'POST /physio/me/sessions/1/sets']);
    });

    test('a refusal is marked failed, the rest go on, and "Send now" retries it', () async {
      final outbox = outboxFor(server.client());
      await outbox.queue('POST', '/reports/share', {}, 'bad');
      await outbox.queue('POST', '/reports/questions', {}, 'good');

      server.reply = (r) => r.url.path.endsWith('share') ? http.Response('{"detail":"Invalid"}', 422) : http.Response('{}', 200);
      expect(await outbox.flush(), 1);
      expect(outbox.items.single.failed, isTrue);
      expect(outbox.items.single.lastError, contains('422'));
      expect(outbox.failedCount, 1);
      expect(outbox.waiting, 0);

      // A normal flush leaves failed items alone; a forced one tries again.
      expect(await outbox.flush(), 0);
      server.reply = (_) => http.Response('{}', 200);
      expect(await outbox.flush(force: true), 1);
      expect(outbox.items, isEmpty);
    });

    test('after too many tries an item is marked failed', () async {
      final outbox = outboxFor(server.client());
      await outbox.queue('POST', '/scribe/x', {}, 'x');
      server.reply = (_) => http.Response('', 500);
      for (var i = 0; i < Outbox.maxAttempts; i++) {
        await outbox.flush(force: true);
      }
      expect(outbox.items.single.attempts, Outbox.maxAttempts);
      expect(outbox.items.single.failed, isTrue);
      expect(Outbox.backoff(1), const Duration(seconds: 10));
      expect(Outbox.backoff(3), const Duration(seconds: 40));
      expect(Outbox.backoff(30), Outbox.maxBackoff);
    });

    test('without a sign-in token nothing is sent', () async {
      final outbox = outboxFor(server.client(token: null));
      await outbox.queue('POST', '/claims/a', {}, 'a');
      expect(await outbox.flush(force: true), 0);
      expect(server.requests, isEmpty);
    });

    test('send() waits behind older items of the same module', () async {
      final outbox = outboxFor(server.client());
      await outbox.queue('POST', '/aftercare/one', {}, 'one');
      expect(await outbox.send('POST', '/aftercare/two', {}, label: 'two'), isFalse);
      expect(server.requests, isEmpty);
      expect(outbox.items.map((i) => i.label), ['one', 'two']);
      // A different module goes straight through.
      expect(await outbox.send('POST', '/claims/three', {}, label: 'three'), isTrue);
    });

    test('old shared_preferences entries move into SQLite once', () async {
      SharedPreferences.setMockInitialValues({
        Outbox.legacyPrefsKey: [
          jsonEncode({'method': 'POST', 'path': '/infection/clusters/cl-4b/decision', 'body': {'decision': 'confirm'}, 'label': 'Cluster confirmed', 'at': '2026-12-18T09:30:00.000'}),
        ],
      });
      final outbox = outboxFor(server.client());
      await outbox.load();
      expect(outbox.items, isEmpty, reason: 'untagged: never sent on its own');
      final item = outbox.legacy.single;
      expect(item.label, 'Cluster confirmed');
      expect(item.module, 'infection');
      expect(item.body['decision'], 'confirm');
      expect(item.createdAt, DateTime(2026, 12, 18, 9, 30));
      expect((await SharedPreferences.getInstance()).getStringList(Outbox.legacyPrefsKey), isNull);

      await outboxFor(server.client()).load(); // second start: no duplicates
      expect(await store.outbox(), hasLength(1));
    });
  });

  test('a practice session (sample exercises, no plan from the server) sends and queues nothing', () async {
    final api = server.client(token: 't');
    final outbox = outboxFor(api);
    final repo = PhysioRepository(api, outbox);
    final ex = (PhysioRepository.demoToday()['exercises'] as List).cast<PhysioExercise>();
    final s = await repo.startSession(ex, live: false);
    expect(s.practice, isTrue);
    expect(await repo.uploadSet(const [Rep(88, 0)]), isFalse);
    expect(await repo.finish(2, 'ok'), isNull);
    expect(server.requests, isEmpty);
    expect(outbox.items, isEmpty);
  });

  test('physio sets recorded offline are queued and uploaded with the new session id', () async {
    final api = server.client(token: null); // offline
    final outbox = outboxFor(api);
    final repo = PhysioRepository(api, outbox);
    final ex = (PhysioRepository.demoToday()['exercises'] as List).cast<PhysioExercise>();
    await repo.startSession(ex);
    expect(await repo.uploadSet(const [Rep(88, 0), Rep(91, 0)]), isFalse);
    repo.advance();
    expect(await repo.uploadSet(const [Rep(93, 0)]), isFalse);
    expect(await repo.finish(3, 'ok'), Delivery.queued);
    expect(outbox.items.map((i) => i.label), ['Exercise session', 'Exercise set', 'Exercise set', 'Session done']);
    expect(server.requests, isEmpty);

    // Back online.
    api.token = 't';
    server.reply = (r) => r.url.path.endsWith('/sessions') ? http.Response('{"id":"s-42"}', 201) : http.Response('{}', 200);
    expect(await outbox.flush(), 4);
    expect(server.requests, [
      'POST /physio/me/sessions',
      'POST /physio/me/sessions/s-42/sets',
      'POST /physio/me/sessions/s-42/sets',
      'POST /physio/me/sessions/s-42/done',
    ]);
    expect(outbox.items, isEmpty);
  });

  test('on a shared phone, items are only sent while the person who queued them is signed in', () async {
    final api = server.client();
    final outbox = outboxFor(api);
    server.reply = (_) => http.Response('', 503);
    await outbox.send('POST', '/aftercare/a', {}, label: 'by u1');
    expect(outbox.items.single.userId, 'u1');

    // u1 signs out, u2 signs in on the same phone.
    await outbox.setUser(null);
    expect(await outbox.flush(force: true), 0);
    await outbox.setUser('u2');
    expect(outbox.items, isEmpty, reason: "u2 does not see u1's items");
    server.reply = (_) => http.Response('{}', 200);
    server.requests.clear();
    expect(await outbox.flush(force: true), 0);
    expect(server.requests, isEmpty);
    expect(await store.outbox(), hasLength(1), reason: 'kept for u1');

    await outbox.setUser('u1');
    expect(await outbox.flush(force: true), 1);
    expect(await store.outbox(), isEmpty);
  });

  test('items from before the update are never sent on their own: send as me, or discard', () async {
    // Queued before schema v2: no user id.
    for (final l in ['old-one', 'old-two', 'old-three']) {
      await store.addOutbox(module: 'infection', method: 'POST', path: '/infection/$l', body: const {}, label: l);
    }
    final outbox = outboxFor(server.client());
    await outbox.load();
    expect(outbox.items, isEmpty);
    expect(outbox.legacy.map((i) => i.label), ['old-one', 'old-two', 'old-three']);
    expect(await outbox.flush(force: true), 0);
    expect(server.requests, isEmpty);

    await outbox.setUser(null);
    expect(outbox.legacy, isEmpty, reason: 'nobody signed in: nothing to decide');
    await outbox.setUser('u1');

    await outbox.adoptLegacy(outbox.legacy.first.id); // one, as u1
    expect(outbox.items.single.userId, 'u1');
    expect(await outbox.flush(), 1);
    expect(server.requests, ['POST /infection/old-one']);

    await outbox.discardLegacy(outbox.legacy.first.id);
    expect(outbox.legacy.map((i) => i.label), ['old-three']);
    await outbox.adoptLegacy(); // all the rest
    expect(outbox.legacy, isEmpty);
    expect(await outbox.flush(), 1);
    expect(await store.outbox(), isEmpty);
  });

  group('response cache', () {
    test('stores the latest answer per endpoint key', () async {
      expect(await store.response('/a'), isNull);
      await store.putResponse('/a', {'n': 1}, at: DateTime(2026, 12, 19, 8));
      await store.putResponse('/a', {'n': 2}, at: DateTime(2026, 12, 19, 9));
      await store.putResponse(responseKey('/b', {'z': '1', 'a': '2'}), [1, 2]);
      final a = await store.response('/a');
      expect(a!.json, {'n': 2});
      expect(a.fetchedAt, DateTime(2026, 12, 19, 9));
      expect(responseKey('/b', {'z': '1', 'a': '2'}), '/b?a=2&z=1');
      expect((await store.response('/b?a=2&z=1'))!.json, [1, 2]);
      await store.clearResponses();
      expect(await store.response('/a'), isNull);
    });

    test('reads show the last saved server answer offline, before demo data', () async {
      final api = server.client();
      final repo = _Repo(api, outboxFor(api));
      const demo = {'source': 'demo'};

      // No saved copy yet and the server is down: demo data.
      server.reply = (_) => throw http.ClientException('offline');
      expect((await repo.fetch<Map<String, dynamic>>('/platform/staff-home', demo)).data, demo);

      server.reply = (_) => http.Response('{"source":"server","n":7}', 200);
      final live = await repo.fetch<Map<String, dynamic>>('/platform/staff-home', demo, parse: (j) => Map<String, dynamic>.from(j as Map));
      expect(live.live, isTrue);
      expect(live.savedAt, isNull);

      server.reply = (_) => throw http.ClientException('offline');
      final saved = await repo.fetch<Map<String, dynamic>>('/platform/staff-home', demo, parse: (j) => Map<String, dynamic>.from(j as Map));
      expect(saved.data['n'], 7);
      expect(saved.savedAt, isNotNull);

      // 5xx also uses the saved copy; a 403 means the server said no: demo.
      server.reply = (_) => http.Response('', 502);
      expect((await repo.fetch<Map<String, dynamic>>('/platform/staff-home', demo, parse: (j) => Map<String, dynamic>.from(j as Map))).data['n'], 7);
      server.reply = (_) => http.Response('{"detail":"no"}', 403);
      expect((await repo.fetch<Map<String, dynamic>>('/platform/staff-home', demo)).data, demo);
    });
  });
}
