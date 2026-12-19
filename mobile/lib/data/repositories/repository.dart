import '../services/api_client.dart';
import '../services/local_store.dart';
import '../services/outbox.dart';

export '../../domain/format.dart';

typedef Json = Map<String, dynamic>;

/// A JSON object; throws when [j] is not one (a parse failure falls back to saved or demo data).
Json asJson(Object? j) => j is Json ? j : Map<String, dynamic>.from(j as Map);

/// Data plus where it came from: the hospital server (live) or bundled sample data.
/// [savedAt] is set when the data is the phone's saved copy of an earlier
/// server answer (the server could not be reached just now).
class Loaded<T> {
  const Loaded(this.data, {this.live = false, this.savedAt});
  final T data;
  final bool live;
  final DateTime? savedAt;
}

/// Base for the module repositories. Every read falls back to bundled demo data
/// so each screen renders even when the API or an endpoint is missing.
abstract class Repository {
  Repository(this.api, this.outbox);
  final ApiClient api;
  final Outbox outbox;

  bool get online => api.token != null;

  /// GET [path]. The answer is saved on the phone; when the server cannot be
  /// reached the last saved answer is shown, and only then the bundled demo data.
  Future<Loaded<T>> fetch<T>(String path, T demo, {T Function(dynamic json)? parse, Map<String, String>? query}) async {
    if (!online) return Loaded(demo);
    final key = responseKey(path, query);
    try {
      final j = await api.get(path, query: query);
      if (j == null) return Loaded(demo);
      final T data = parse == null ? j as T : parse(j);
      await _save(key, j);
      return Loaded(data, live: true);
    } on ApiException catch (e) {
      // The server answered (for example 403 or 422): its answer wins over a saved copy.
      if (!e.isNetwork && e.status < 500) return Loaded(demo);
      return _saved(key, demo, parse);
    } catch (_) {
      return _saved(key, demo, parse);
    }
  }

  Future<void> _save(String key, dynamic json) async {
    try {
      await outbox.store.putResponse(key, json);
    } catch (_) {/* saving is best effort */}
  }

  Future<Loaded<T>> _saved<T>(String key, T demo, T Function(dynamic json)? parse) async {
    try {
      final c = await outbox.store.response(key);
      if (c == null) return Loaded(demo);
      final T data = parse == null ? c.json as T : parse(c.json);
      return Loaded(data, live: true, savedAt: c.fetchedAt);
    } catch (_) {
      return Loaded(demo);
    }
  }

  /// Send an action; when the server cannot take it now it waits in the outbox.
  Future<bool> act(String method, String path, Json body, String label) async {
    if (!online) {
      await outbox.queue(method, path, body, label);
      return false;
    }
    return outbox.send(method, path, body, label: label);
  }

  /// POST and return the server's answer; when that fails (or [local] / offline)
  /// the action waits in the outbox and null is returned.
  Future<Json?> postOrQueue(String path, Json body, String label, {bool local = false}) async {
    if (online && !local) {
      try {
        return asJson(await api.post(path, body));
      } catch (_) {/* queued below */}
    }
    await outbox.queue('POST', path, body, label);
    return null;
  }

  /// [call] when online; [fallback] when offline or when it fails.
  Future<T> attempt<T>(Future<T> Function() call, T fallback) async {
    if (!online) return fallback;
    try {
      return await call();
    } catch (_) {
      return fallback;
    }
  }
}

/// Helpers for reading loosely shaped API JSON.
extension JsonX on Json {
  String s(String key, [String fallback = '']) => this[key] == null ? fallback : '${this[key]}';
  int i(String key, [int fallback = 0]) => this[key] is num ? (this[key] as num).toInt() : int.tryParse('${this[key]}') ?? fallback;
  double d(String key, [double fallback = 0]) => this[key] is num ? (this[key] as num).toDouble() : double.tryParse('${this[key]}') ?? fallback;
  List<Json> l(String key) => [for (final e in (this[key] as List? ?? const [])) if (e is Map) Map<String, dynamic>.from(e)];
  bool b(String key) => this[key] == true;

  /// A nested object; empty when missing.
  Json m(String key) => mOrNull(key) ?? <String, dynamic>{};
  Json? mOrNull(String key) => switch (this[key]) { final Json j => j, final Map<Object?, Object?> j => Map<String, dynamic>.from(j), _ => null };
}

List<Json> asList(Object? j, [String key = 'items']) {
  if (j is List) return [for (final e in j) if (e is Map) Map<String, dynamic>.from(e)];
  if (j is Map && j[key] is List) return asList(j[key]);
  return const [];
}
