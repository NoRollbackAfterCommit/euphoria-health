import 'dart:convert';

import 'package:drift/drift.dart';

import '../local/app_database.dart';
import 'local_store.dart';

/// [LocalStore] on SQLite (drift). Used on Android and iOS.
class DriftLocalStore implements LocalStore {
  DriftLocalStore(this.db);
  final AppDatabase db;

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
  }) =>
      db.into(db.outboxEntries).insert(OutboxEntriesCompanion.insert(
            module: module,
            method: method,
            path: path,
            body: Value(jsonEncode(body)),
            label: Value(label),
            createdAt: createdAt ?? DateTime.now(),
            localRef: Value(localRef),
            userId: Value(userId),
          ));

  @override
  Future<List<OutboxRecord>> outbox() async {
    final rows = await (db.select(db.outboxEntries)..orderBy([(t) => OrderingTerm.asc(t.id)])).get();
    return [for (final r in rows) _record(r)];
  }

  OutboxRecord _record(OutboxRow r) => OutboxRecord(
        id: r.id,
        module: r.module,
        method: r.method,
        path: r.path,
        body: OutboxRecord.decodeBody(r.body),
        label: r.label,
        createdAt: r.createdAt,
        attempts: r.attempts,
        lastError: r.lastError,
        status: r.status,
        nextAttemptAt: r.nextAttemptAt,
        localRef: r.localRef,
        userId: r.userId,
      );

  @override
  Future<void> updateOutbox(OutboxRecord r) => (db.update(db.outboxEntries)..where((t) => t.id.equals(r.id))).write(OutboxEntriesCompanion(
        attempts: Value(r.attempts),
        lastError: Value(r.lastError),
        status: Value(r.status),
        nextAttemptAt: Value(r.nextAttemptAt),
        userId: Value(r.userId),
      ));

  @override
  Future<bool> claimOutbox(int id, DateTime leaseUntil, {required DateTime now, bool includeFailed = false}) async {
    // One UPDATE is atomic in SQLite, across isolates sharing the database file.
    final n = await (db.update(db.outboxEntries)
          ..where((t) =>
              t.id.equals(id) &
              (t.status.equals(OutboxStatus.pending) |
                  (includeFailed ? t.status.equals(OutboxStatus.failed) : const Constant(false)) |
                  (t.status.equals(OutboxStatus.sending) & t.nextAttemptAt.isSmallerThanValue(now)))))
        .write(OutboxEntriesCompanion(status: const Value(OutboxStatus.sending), nextAttemptAt: Value(leaseUntil)));
    return n == 1;
  }

  @override
  Future<void> deleteOutbox(int id) => (db.delete(db.outboxEntries)..where((t) => t.id.equals(id))).go();

  @override
  Future<void> clearOutbox() => db.delete(db.outboxEntries).go();

  @override
  Future<void> putRef(String localRef, String serverId) =>
      db.into(db.localRefs).insertOnConflictUpdate(LocalRefsCompanion.insert(localRef: localRef, serverId: serverId));

  @override
  Future<String?> ref(String localRef) async =>
      (await (db.select(db.localRefs)..where((t) => t.localRef.equals(localRef))).getSingleOrNull())?.serverId;

  @override
  Future<void> putResponse(String key, dynamic json, {DateTime? at}) => db.into(db.cachedResponses).insertOnConflictUpdate(
        CachedResponsesCompanion.insert(key: key, body: jsonEncode(json), fetchedAt: at ?? DateTime.now()),
      );

  @override
  Future<CachedResponse?> response(String key) async {
    final r = await (db.select(db.cachedResponses)..where((t) => t.key.equals(key))).getSingleOrNull();
    if (r == null) return null;
    try {
      return CachedResponse(r.key, jsonDecode(r.body), r.fetchedAt);
    } catch (_) {
      return null;
    }
  }

  @override
  Future<void> clearResponses() => db.delete(db.cachedResponses).go();

  @override
  Future<void> close() => db.close();
}
