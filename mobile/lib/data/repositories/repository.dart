import '../services/api_client.dart';
import '../services/outbox.dart';

typedef Json = Map<String, dynamic>;

/// Data plus where it came from: the hospital server (live) or bundled sample data.
class Loaded<T> {
  const Loaded(this.data, {this.live = false});
  final T data;
  final bool live;
}

/// Base for the module repositories. Every read falls back to bundled demo data
/// so each screen renders even when the API or an endpoint is missing.
abstract class Repository {
  Repository(this.api, this.outbox);
  final ApiClient api;
  final Outbox outbox;

  bool get online => api.token != null;

  Future<Loaded<T>> fetch<T>(String path, T demo, {T Function(dynamic json)? parse, Map<String, String>? query}) async {
    if (!online) return Loaded(demo);
    try {
      final j = await api.get(path, query: query);
      if (j == null) return Loaded(demo);
      final T data = parse == null ? j as T : parse(j);
      return Loaded(data, live: true);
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
}

/// Helpers for reading loosely shaped API JSON.
extension JsonX on Json {
  String s(String key, [String fallback = '']) => this[key] == null ? fallback : '${this[key]}';
  int i(String key, [int fallback = 0]) => this[key] is num ? (this[key] as num).toInt() : int.tryParse('${this[key]}') ?? fallback;
  double d(String key, [double fallback = 0]) => this[key] is num ? (this[key] as num).toDouble() : double.tryParse('${this[key]}') ?? fallback;
  List<Json> l(String key) => [for (final e in (this[key] as List? ?? const [])) if (e is Map) Map<String, dynamic>.from(e)];
  bool b(String key) => this[key] == true;
}

List<Json> asList(dynamic j, [String key = 'items']) {
  if (j is List) return [for (final e in j) if (e is Map) Map<String, dynamic>.from(e)];
  if (j is Map && j[key] is List) return asList(j[key]);
  return const [];
}
