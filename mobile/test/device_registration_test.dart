import 'dart:async';
import 'dart:convert';

import 'package:euphoria_health/data/services/api_client.dart';
import 'package:euphoria_health/data/services/app_state.dart';
import 'package:euphoria_health/data/services/device_registration.dart';
import 'package:euphoria_health/data/services/memory_local_store.dart';
import 'package:euphoria_health/device/push.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _Push implements PushService {
  final _tokens = StreamController<String?>.broadcast();
  @override
  String? token = 'tok-1';
  @override
  Stream<String?> get tokens => _tokens.stream;
  @override
  Stream<String> get opened => const Stream.empty();
  @override
  Future<void> init() async {}
  void refresh(String t) => _tokens.add(token = t);
}

void main() {
  late List<String> requests;
  late bool offline;
  late AppState state;
  late _Push push;
  late DeviceRegistration reg;

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    requests = [];
    offline = false;
    final api = ApiClient(
      baseUrl: 'http://server/api',
      client: MockClient((r) async {
        final path = r.url.path.replaceFirst('/api', '');
        if (offline) throw http.ClientException('offline');
        if (path.startsWith('/platform/devices')) requests.add('${r.method} $path ${r.method == 'POST' ? r.body : ''}'.trim());
        return switch (path) {
          '/auth/verify' => http.Response('{"token":"t"}', 200),
          '/auth/me' => http.Response('{"id":"u1","full_name":"Rina","kind":"staff","roles":[]}', 200),
          // The server keeps one device per person, platform and token.
          '/platform/devices' => http.Response('{"id":"dev-${(jsonDecode(r.body) as Map)['push_token']}"}', 200),
          _ => http.Response('{"id":"x","removed":true}', 200),
        };
      }),
    );
    state = AppState(api, MemoryLocalStore());
    push = _Push();
    reg = DeviceRegistration(state, push, platform: 'android')..start();
  });

  tearDown(() => reg.stop());

  Map<String, dynamic> bodyOf(String request) => jsonDecode(request.substring(request.indexOf('{'))) as Map<String, dynamic>;

  test('registers on sign-in, again on app-lock change and token refresh, and removes the phone on sign-out', () async {
    expect(await state.verify('9000000008', '123456'), isNull);
    await reg.idle;
    expect(requests, hasLength(1));
    expect(bodyOf(requests.single), {'platform': 'android', 'push_token': 'tok-1', 'app_version': appVersion, 'app_lock_enabled': true});

    // Nothing changed: no second registration.
    reg.sync();
    await reg.idle;
    expect(requests, hasLength(1));

    await state.setAppLock(false);
    await reg.idle;
    expect(requests, hasLength(2));
    expect(bodyOf(requests.last)['app_lock_enabled'], isFalse);

    // A new token is a new device on the server: the old one is removed.
    push.refresh('tok-2');
    await Future<void>.delayed(Duration.zero);
    await reg.idle;
    expect(bodyOf(requests[2])['push_token'], 'tok-2');
    expect(requests[3], 'DELETE /platform/devices/dev-tok-1');

    await state.signOut();
    expect(requests.last, 'DELETE /platform/devices/dev-tok-2');
    expect(state.outbox.items, isEmpty);
  });

  test('offline: the registration waits in the outbox and is sent when the server is back', () async {
    expect(await state.verify('9000000008', '123456'), isNull);
    await reg.idle;
    requests.clear();
    offline = true;
    await state.setAppLock(false);
    await reg.idle;
    expect(state.outbox.items.map((i) => '${i.method} ${i.path}'), ['POST /platform/devices']);

    offline = false;
    expect(await state.outbox.flush(force: true), 1);
    expect(bodyOf(requests.single)['app_lock_enabled'], isFalse);

    // The id the server gave is used on sign-out.
    await state.signOut();
    expect(requests.last, 'DELETE /platform/devices/dev-tok-1');
  });
}
