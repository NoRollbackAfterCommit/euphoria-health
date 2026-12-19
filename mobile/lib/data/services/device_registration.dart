import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../device/push.dart';
import 'app_state.dart';

/// Version sent with the device registration (`--dart-define=APP_VERSION=...`; keep in step with pubspec.yaml).
const appVersion = String.fromEnvironment('APP_VERSION', defaultValue: '1.0.0+1');

/// Tells the hospital server about this phone (docs/api/platform.md):
/// `POST /platform/devices {platform, push_token, app_version, app_lock_enabled} → {id}`
/// after sign-in, when the push token is refreshed and when app lock is switched,
/// and `DELETE /platform/devices/{id}` on sign-out. Both go through the outbox,
/// so a phone that is offline registers when it is back.
class DeviceRegistration {
  DeviceRegistration(this.state, this.push, {String? platform}) : platform = platform ?? _platform();

  final AppState state;
  final PushService push;
  final String platform;

  static const path = '/platform/devices';
  static const _prefsKey = 'eh.device';

  StreamSubscription<String?>? _tokens;
  Future<void> _chain = Future.value();
  _Saved? _saved;

  static String _platform() => kIsWeb ? 'web' : (defaultTargetPlatform == TargetPlatform.iOS ? 'ios' : 'android');

  void start() {
    state.addListener(sync);
    state.beforeSignOut.add(unregister);
    _tokens ??= push.tokens.listen((_) => sync());
    sync();
  }

  void stop() {
    state.removeListener(sync);
    state.beforeSignOut.remove(unregister);
    unawaited(_tokens?.cancel());
    _tokens = null;
  }

  /// Registers (again) when the signed-in person, push token or app lock changed. Runs one at a time.
  void sync() => _serial(_sync);

  /// Waits for a [sync] or [unregister] in progress (tests).
  Future<void> get idle => _chain;

  Future<void> _serial(Future<void> Function() step) => _chain = _chain.then((_) => step()).catchError((Object _) {});

  /// The registration body, or null when nobody with a server account is signed in.
  Map<String, dynamic>? get body {
    if (!state.signedIn || state.offlineSession || state.api.token == null) return null;
    return {'platform': platform, 'push_token': push.token, 'app_version': appVersion, 'app_lock_enabled': state.appLock};
  }

  String get _ref => 'device-${state.user!.id}';

  Future<void> _sync() async {
    final b = body;
    if (b == null) return;
    final saved = await _load();
    await _reconcile(saved);
    final sig = jsonEncode(b);
    if (saved.user == state.user!.id && saved.sig == sig) return;
    await _dropPending('POST');
    await state.outbox.queue('POST', path, b, 'Register this phone for alerts', localRef: _ref);
    await _store(_Saved(state.user!.id, saved.user == state.user!.id ? saved.id : null, sig));
    await state.outbox.flush();
    if (await _reconcile(_saved!)) await state.outbox.flush();
  }

  /// Once the server has answered a registration, remember its id; a new id
  /// (a new push token) replaces the old device, which is removed.
  /// Returns true when a removal was queued.
  Future<bool> _reconcile(_Saved saved) async {
    if (saved.user != state.user?.id) return false;
    final id = await state.outbox.store.ref(_ref);
    if (id == null || id == saved.id) return false;
    await _store(_Saved(saved.user, id, saved.sig));
    if (saved.id == null) return false;
    await state.outbox.queue('DELETE', '$path/${saved.id}', const {}, 'Forget the old phone registration');
    return true;
  }

  /// Sign-out: forget this phone on the server (called by [AppState.signOut] while the token is still valid).
  Future<void> unregister() => _serial(() async {
        if (!state.signedIn) return;
        await _dropPending('POST');
        final saved = await _load();
        final id = saved.user == state.user!.id ? (await state.outbox.store.ref(_ref) ?? saved.id) : null;
        await _store(const _Saved(null, null, null));
        if (id == null || state.offlineSession) return;
        await state.outbox.queue('DELETE', '$path/$id', const {}, 'Stop alerts on this phone');
        await state.outbox.flush();
      });

  Future<void> _dropPending(String method) async {
    for (final i in state.outbox.items.where((i) => i.method == method && i.path == path).toList()) {
      await state.outbox.remove(i.id);
    }
  }

  Future<_Saved> _load() async {
    if (_saved case final s?) return s;
    try {
      final raw = (await SharedPreferences.getInstance()).getString(_prefsKey);
      if (raw != null) {
        final j = jsonDecode(raw) as Map<String, dynamic>;
        return _saved = _Saved(j['user'] as String?, j['id'] as String?, j['sig'] as String?);
      }
    } catch (_) {/* no saved registration */}
    return _saved = const _Saved(null, null, null);
  }

  Future<void> _store(_Saved s) async {
    _saved = s;
    try {
      await (await SharedPreferences.getInstance()).setString(_prefsKey, jsonEncode({'user': s.user, 'id': s.id, 'sig': s.sig}));
    } catch (_) {/* best effort */}
  }
}

/// The last registration sent: for whom, the server's device id, and what was sent.
class _Saved {
  const _Saved(this.user, this.id, this.sig);
  final String? user, id, sig;
}
