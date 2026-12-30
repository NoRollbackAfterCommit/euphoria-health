import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api_client.dart';
import 'local_store.dart';

/// Actions taken while the hospital server cannot be reached wait here and are
/// sent later, oldest first. The server is the source of truth; local drafts
/// are never overwritten. Stored in SQLite through [LocalStore].
///
/// Items created offline can be referred to by later items: queue the first
/// with a `localRef`, and write `@ref:<localRef>` in a later path or body.
/// When the first is sent, the `id` the server answers replaces the token.
/// What happened to an action sent with [Outbox.deliver].
enum Delivery { sent, queued, refused }

class Outbox extends ChangeNotifier {
  Outbox(this.api, this.store, {DateTime Function()? clock}) : _now = clock ?? DateTime.now;

  final ApiClient api;
  final LocalStore store;
  final DateTime Function() _now;

  /// After this many tries an item is marked failed; "Send now" tries it again.
  static const maxAttempts = 8;
  static const baseBackoff = Duration(seconds: 10);
  static const maxBackoff = Duration(minutes: 15);

  /// The shared_preferences key the first version of the outbox used.
  static const legacyPrefsKey = 'eh.outbox';

  static final _refToken = RegExp(r'@ref:([A-Za-z0-9_.\-]+)');

  /// The signed-in person. Items are tagged with it when queued and only sent
  /// (and shown) while that person is signed in, so on a shared phone nothing
  /// goes out under someone else's name. Set by [AppState].
  String? userId;

  /// What the signed-in person has waiting, oldest first (kept in step with the store).
  List<OutboxRecord> items = const [];

  /// Items from before the update (no user id; schema v1 or shared_preferences). Never sent
  /// on their own: the signed-in person sends them as themselves ([adoptLegacy]) or discards them.
  List<OutboxRecord> legacy = const [];

  bool _mine(OutboxRecord r) => userId != null && r.userId == userId;

  int get waiting => items.where((i) => !i.failed).length;
  int get failedCount => items.where((i) => i.failed).length;

  Future<int>? _flushing;

  /// How long a claimed item stays locked if the sender dies mid-send.
  static const sendLease = Duration(minutes: 2);

  /// Wait after the n-th failed try: 10 s, 20 s, 40 s … up to 15 min.
  static Duration backoff(int attempts) {
    final ms = baseBackoff.inMilliseconds * math.pow(2, math.max(0, attempts - 1));
    return Duration(milliseconds: math.min(ms, maxBackoff.inMilliseconds).toInt());
  }

  Future<void> load() async {
    await _migrateFromPrefs();
    await _refresh();
  }

  /// The first app version kept the outbox in shared_preferences. Move any
  /// entries into SQLite once, then forget the old key.
  Future<void> _migrateFromPrefs() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final raw = prefs.getStringList(legacyPrefsKey);
      if (raw == null) return;
      for (final s in raw) {
        try {
          final j = Map<String, dynamic>.from(jsonDecode(s) as Map);
          final path = j['path'] as String;
          await store.addOutbox(
            module: OutboxRecord.moduleOf(path),
            method: j['method'] as String,
            path: path,
            body: Map<String, dynamic>.from(j['body'] as Map? ?? const {}),
            label: j['label'] as String? ?? '',
            createdAt: DateTime.tryParse(j['at'] as String? ?? ''),
          );
        } catch (_) {/* skip a damaged entry */}
      }
      await prefs.remove(legacyPrefsKey);
    } catch (_) {/* no prefs on this platform */}
  }

  Future<void> _refresh() async {
    final all = await store.outbox();
    items = all.where(_mine).toList();
    legacy = userId == null ? const [] : all.where((r) => r.userId == null).toList();
    notifyListeners();
  }

  /// "Send as me": tag one old item ([id]) or all of them with the signed-in person;
  /// from then on they are sent like any other item.
  Future<void> adoptLegacy([int? id]) async {
    final me = userId;
    if (me == null) return;
    for (final r in legacy.where((r) => id == null || r.id == id)) {
      await store.updateOutbox(r.copyWith(userId: me));
    }
    await _refresh();
  }

  /// "Discard": remove one old item ([id]) or all of them.
  Future<void> discardLegacy([int? id]) async {
    for (final r in legacy.where((r) => id == null || r.id == id)) {
      await store.deleteOutbox(r.id);
    }
    await _refresh();
  }

  /// Show the new person's items (call after sign-in / sign-out).
  Future<void> setUser(String? id) async {
    userId = id;
    await _refresh();
  }

  /// Try to send now; when the server is out of reach keep it for later.
  /// Returns true when the server accepted the action.
  Future<bool> send(String method, String path, Map<String, dynamic> body, {required String label}) async =>
      await deliver(method, path, body, label: label) == Delivery.sent;

  /// Like [send], but says what happened: sent now, waiting in the outbox, or
  /// refused by the server (for example 403: this account may not do it).
  Future<Delivery> deliver(String method, String path, Map<String, dynamic> body, {required String label}) async {
    // Keep each module's actions in order: if older ones wait, wait behind them.
    final module = OutboxRecord.moduleOf(path);
    if (items.any((i) => i.module == module && !i.failed)) {
      await queue(method, path, body, label);
      return Delivery.queued;
    }
    try {
      await api.send(method, path, body);
      return Delivery.sent;
    } on ApiException catch (e) {
      if (!_isTransient(e)) return Delivery.refused;
      await queue(method, path, body, label);
      return Delivery.queued;
    } catch (_) {
      await queue(method, path, body, label);
      return Delivery.queued;
    }
  }

  Future<void> queue(String method, String path, Map<String, dynamic> body, String label, {String? localRef}) async {
    await store.addOutbox(
      module: OutboxRecord.moduleOf(path),
      method: method,
      path: path,
      body: body,
      label: label,
      createdAt: _now(),
      localRef: localRef,
      userId: userId,
    );
    await _refresh();
  }

  /// Send what is waiting, oldest first. Returns how many the server took.
  ///
  /// - No network: stop, try again later.
  /// - Server error (5xx, 404/405 not built yet, 429…): back off for that item
  ///   and hold the rest of its module so order is kept; other modules go on.
  /// - Refused (other 4xx) or out of tries: marked failed, shown in the list.
  /// [force] (manual "Send now" / pull-to-refresh) ignores back-off and retries failed items.
  Future<int> flush({bool force = false}) {
    final running = _flushing;
    if (running != null) return running;
    final f = _flush(force).whenComplete(() => _flushing = null);
    _flushing = f;
    return f;
  }

  Future<int> _flush(bool force) async {
    // Offline demo session or signed out: nothing can be sent.
    if (api.token == null || userId == null) return 0;
    var sent = 0;
    final held = <String>{};
    final all = (await store.outbox()).where(_mine).toList();
    final waitingRefs = {for (final i in all) if (i.localRef != null) i.localRef!};
    for (final item in all) {
      if (held.contains(item.module)) continue;
      if (item.failed && !force) continue;
      final due = item.nextAttemptAt;
      if (!force && due != null && due.isAfter(_now())) {
        held.add(item.module);
        continue;
      }

      final resolved = await _resolve(item);
      if (resolved == null) {
        // Refers to something not sent yet. Wait if it is still in the outbox.
        if (_refs(item).any(waitingRefs.contains)) {
          held.add(item.module);
        } else {
          await _fail(item, 'An earlier step was not sent');
        }
        continue;
      }

      // Lock the item first: the app and the background task may flush at the same time.
      if (!await store.claimOutbox(item.id, _now().add(sendLease), now: _now(), includeFailed: force)) {
        held.add(item.module);
        continue;
      }
      try {
        final r = await api.send(item.method, resolved.$1, resolved.$2);
        if (item.localRef != null && r is Map && r['id'] != null) {
          await store.putRef(item.localRef!, '${r['id']}');
        }
        await store.deleteOutbox(item.id);
        sent++;
      } on ApiException catch (e) {
        if (e.isNetwork) {
          await _retryLater(item, e.message);
          break;
        }
        if (_isTransient(e)) {
          await _retryLater(item, 'Server ${e.status}');
          held.add(item.module);
        } else {
          await _fail(item, 'Refused (${e.status}): ${e.message}');
        }
      } catch (e) {
        // Timeout, no route, DNS: the server is out of reach.
        await _retryLater(item, e.toString());
        break;
      }
    }
    await _refresh();
    return sent;
  }

  Iterable<String> _refs(OutboxRecord i) =>
      _refToken.allMatches('${i.path} ${jsonEncode(i.body)}').map((m) => m.group(1)!);

  /// Path and body with `@ref:` tokens replaced, or null when one is unknown.
  Future<(String, Map<String, dynamic>)?> _resolve(OutboxRecord item) async {
    final refs = _refs(item).toSet();
    if (refs.isEmpty) return (item.path, item.body);
    final ids = <String, String>{};
    for (final r in refs) {
      final id = await store.ref(r);
      if (id == null) return null;
      ids[r] = id;
    }
    String sub(String s) => s.replaceAllMapped(_refToken, (m) => ids[m.group(1)!]!);
    final body = OutboxRecord.decodeBody(sub(jsonEncode(item.body)));
    return (sub(item.path), body);
  }

  Future<void> _retryLater(OutboxRecord item, String error) async {
    final attempts = item.attempts + 1;
    await store.updateOutbox(item.copyWith(
      attempts: attempts,
      lastError: error,
      status: attempts >= maxAttempts ? OutboxStatus.failed : OutboxStatus.pending,
      nextAttemptAt: _now().add(backoff(attempts)),
    ));
  }

  Future<void> _fail(OutboxRecord item, String error) =>
      store.updateOutbox(item.copyWith(attempts: item.attempts + 1, lastError: error, status: OutboxStatus.failed, clearNext: true));

  static bool _isTransient(ApiException e) =>
      e.status == 0 || e.status >= 500 || const {401, 404, 405, 408, 425, 429}.contains(e.status);

  Future<void> remove(int id) async {
    await store.deleteOutbox(id);
    await _refresh();
  }

  Future<void> clear() async {
    await store.clearOutbox();
    await _refresh();
  }
}
