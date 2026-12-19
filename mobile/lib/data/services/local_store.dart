import '../models/outbox_record.dart';

export '../models/outbox_record.dart';
export 'local_store_open_web.dart' if (dart.library.ffi) 'local_store_open_native.dart' show openLocalStore;

/// The phone's own storage: the outbox of waiting actions, the last server
/// answer per endpoint, and server ids for things created offline.
///
/// Android/iOS: SQLite through drift ([DriftLocalStore]).
/// Web (demo/screenshot build) and widget tests: in memory ([MemoryLocalStore]).
abstract class LocalStore {
  // ---------------------------------------------------------------- outbox
  Future<int> addOutbox({
    required String module,
    required String method,
    required String path,
    required Map<String, dynamic> body,
    required String label,
    DateTime? createdAt,
    String? localRef,
    String? userId,
  });

  /// Everything waiting, oldest first.
  Future<List<OutboxRecord>> outbox();
  Future<void> updateOutbox(OutboxRecord r);

  /// Atomically claim an item for sending until [leaseUntil]. Returns false if
  /// another sync run (the app or the background task) already holds it, so an
  /// item is never sent twice. A failed item is claimable only when [includeFailed].
  Future<bool> claimOutbox(int id, DateTime leaseUntil, {required DateTime now, bool includeFailed = false});
  Future<void> deleteOutbox(int id);
  Future<void> clearOutbox();

  // ---------------------------------------------------------------- local refs
  Future<void> putRef(String localRef, String serverId);
  Future<String?> ref(String localRef);

  // ---------------------------------------------------------------- response cache
  Future<void> putResponse(String key, dynamic json, {DateTime? at});
  Future<CachedResponse?> response(String key);

  /// Forget every saved answer (on sign-out, so the next person never sees them).
  Future<void> clearResponses();

  Future<void> close();
}

/// Cache key for a GET: the path plus its query, sorted.
String responseKey(String path, [Map<String, String>? query]) {
  if (query == null || query.isEmpty) return path;
  final keys = query.keys.toList()..sort();
  return '$path?${keys.map((k) => '$k=${query[k]}').join('&')}';
}
