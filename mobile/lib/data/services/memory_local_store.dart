import 'dart:convert';

import 'local_store.dart';

/// [LocalStore] kept in memory. Used by the web build and by widget tests.
class MemoryLocalStore implements LocalStore {
  final _outbox = <int, OutboxRecord>{};
  final _refs = <String, String>{};
  final _responses = <String, CachedResponse>{};
  var _nextId = 1;

  @override
  Future<int> addOutbox({
    required String module,
    required String method,
    required String path,
    required Map<String, dynamic> body,
    required String label,
    DateTime? createdAt,
    String? localRef,
    String? userId,
  }) async {
    final id = _nextId++;
    _outbox[id] = OutboxRecord(
      id: id,
      module: module,
      method: method,
      path: path,
      // Round-trip through JSON so stored bodies behave like the SQLite ones.
      body: OutboxRecord.decodeBody(jsonEncode(body)),
      label: label,
      createdAt: createdAt ?? DateTime.now(),
      localRef: localRef,
      userId: userId,
    );
    return id;
  }

  @override
  Future<List<OutboxRecord>> outbox() async => (_outbox.values.toList()..sort((a, b) => a.id.compareTo(b.id)));

  @override
  Future<void> updateOutbox(OutboxRecord r) async {
    if (_outbox.containsKey(r.id)) _outbox[r.id] = r;
  }

  @override
  Future<bool> claimOutbox(int id, DateTime leaseUntil, {required DateTime now, bool includeFailed = false}) async {
    final r = _outbox[id];
    if (r == null) return false;
    final free = r.status == OutboxStatus.pending ||
        (includeFailed && r.failed) ||
        (r.status == OutboxStatus.sending && (r.nextAttemptAt?.isBefore(now) ?? true));
    if (!free) return false;
    _outbox[id] = r.copyWith(status: OutboxStatus.sending, nextAttemptAt: leaseUntil);
    return true;
  }

  @override
  Future<void> deleteOutbox(int id) async => _outbox.remove(id);

  @override
  Future<void> clearOutbox() async => _outbox.clear();

  @override
  Future<void> putRef(String localRef, String serverId) async => _refs[localRef] = serverId;

  @override
  Future<String?> ref(String localRef) async => _refs[localRef];

  @override
  Future<void> putResponse(String key, dynamic json, {DateTime? at}) async =>
      _responses[key] = CachedResponse(key, jsonDecode(jsonEncode(json)), at ?? DateTime.now());

  @override
  Future<CachedResponse?> response(String key) async => _responses[key];

  @override
  Future<void> clearResponses() async => _responses.clear();

  @override
  Future<void> close() async {}
}
