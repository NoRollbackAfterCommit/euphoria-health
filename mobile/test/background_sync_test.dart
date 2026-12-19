import 'dart:convert';

import 'package:euphoria_health/data/services/api_client.dart';
import 'package:euphoria_health/data/services/background_sync.dart';
import 'package:euphoria_health/data/services/memory_local_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  late MemoryLocalStore store;
  late List<String> sent;
  late ApiClient api;

  setUp(() {
    store = MemoryLocalStore();
    sent = [];
    api = ApiClient(
        baseUrl: 'http://server/api',
        client: MockClient((r) async {
          sent.add('${r.headers['authorization']} ${r.url.path.replaceFirst('/api', '')}');
          return http.Response('{}', 200);
        }));
  });

  Future<void> add(String path, String? userId) =>
      store.addOutbox(module: 'aftercare', method: 'POST', path: path, body: const {}, label: path, userId: userId);

  Future<SharedPreferences> prefs(Map<String, Object> values) async {
    SharedPreferences.setMockInitialValues(values);
    return SharedPreferences.getInstance();
  }

  test('sends only the signed-in person\'s items, with the stored token', () async {
    await add('/aftercare/mine', 'u1');
    await add('/aftercare/theirs', 'u2');
    await add('/aftercare/before-update', null);
    final p = await prefs({'eh.token': 'tok', 'eh.user': jsonEncode({'id': 'u1', 'name': 'Rina', 'roles': <String>[]})});

    expect(await backgroundFlush(store, api, p), 1);
    expect(sent, ['Bearer tok /aftercare/mine']);
    expect((await store.outbox()).map((i) => i.path), ['/aftercare/theirs', '/aftercare/before-update']);
  });

  test('signed out: sends nothing', () async {
    await add('/aftercare/mine', 'u1');
    expect(await backgroundFlush(store, api, await prefs({})), 0);
    expect(sent, isEmpty);
  });

  test('web and tests get the no-op', () {
    expect(createBackgroundSync(), isA<NoBackgroundSync>());
  });
}
