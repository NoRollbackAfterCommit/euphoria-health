import 'dart:convert';

/// Status of an action waiting on the phone.
abstract final class OutboxStatus {
  /// Waiting to be sent (perhaps after a back-off).
  static const pending = 'pending';

  /// The server refused it, or it ran out of retries. "Send now" tries again.
  static const failed = 'failed';
  /// Claimed by one sync run (app or background); nextAttemptAt holds the lease expiry.
  static const sending = 'sending';
}

/// One action waiting in the outbox.
class OutboxRecord {
  const OutboxRecord({
    required this.id,
    required this.module,
    required this.method,
    required this.path,
    required this.body,
    required this.label,
    required this.createdAt,
    this.attempts = 0,
    this.lastError,
    this.status = OutboxStatus.pending,
    this.nextAttemptAt,
    this.localRef,
    this.userId,
  });

  final int id;
  final String module, method, path, label, status;
  final Map<String, dynamic> body;
  final DateTime createdAt;
  final int attempts;
  final String? lastError;
  final DateTime? nextAttemptAt;
  final String? localRef;

  /// Who queued it; null for items from before items were tagged.
  final String? userId;

  bool get failed => status == OutboxStatus.failed;

  OutboxRecord copyWith({int? attempts, String? lastError, String? status, DateTime? nextAttemptAt, bool clearNext = false, String? userId}) => OutboxRecord(
        id: id,
        module: module,
        method: method,
        path: path,
        body: body,
        label: label,
        createdAt: createdAt,
        attempts: attempts ?? this.attempts,
        lastError: lastError ?? this.lastError,
        status: status ?? this.status,
        nextAttemptAt: clearNext ? null : (nextAttemptAt ?? this.nextAttemptAt),
        localRef: localRef,
        userId: userId ?? this.userId,
      );

  static Map<String, dynamic> decodeBody(String s) {
    try {
      final j = jsonDecode(s);
      return j is Map ? Map<String, dynamic>.from(j) : <String, dynamic>{};
    } catch (_) {
      return <String, dynamic>{};
    }
  }

  /// "physio" for "/physio/me/sessions".
  static String moduleOf(String path) {
    final parts = path.split('/').where((p) => p.isNotEmpty);
    return parts.isEmpty ? 'platform' : parts.first;
  }
}

/// A server answer kept for offline use.
class CachedResponse {
  const CachedResponse(this.key, this.json, this.fetchedAt);
  final String key;
  final dynamic json;
  final DateTime fetchedAt;
}
