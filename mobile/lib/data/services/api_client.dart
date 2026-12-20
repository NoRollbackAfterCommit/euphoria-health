import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/foundation.dart' show kReleaseMode;
import 'package:http/http.dart' as http;

/// Staging API (deploy/staging Caddyfile, API_ADDRESS) used by release builds unless overridden.
const stagingApiUrl = 'https://stageapi.health.demosites.co.in';

/// The API base the app talks to, ending in `/api`:
/// 1. `--dart-define=EH_API_URL=https://host` (the server address; `/api` is added if missing);
/// 2. `--dart-define=API_BASE=http://host:port/api` (older name, used as given);
/// 3. release builds: [stagingApiUrl]`/api`; debug and profile builds: `http://localhost:8000/api`.
String resolveApiBase({String apiUrl = const String.fromEnvironment('EH_API_URL'),
    String apiBase = const String.fromEnvironment('API_BASE'), bool release = kReleaseMode}) {
  if (apiUrl.trim().isNotEmpty) return withApiPath(apiUrl);
  if (apiBase.trim().isNotEmpty) return apiBase.trim().replaceFirst(RegExp(r'/+$'), '');
  return release ? withApiPath(stagingApiUrl) : 'http://localhost:8000/api';
}

/// `https://host` or `https://host/` → `https://host/api`; a URL already ending in `/api` is kept.
String withApiPath(String url) {
  final u = url.trim().replaceFirst(RegExp(r'/+$'), '');
  return u.endsWith('/api') ? u : '$u/api';
}

/// Thin JSON client for the Euphoria Health API. Base URL: see [resolveApiBase].
class ApiClient {
  ApiClient({String? baseUrl, http.Client? client})
      : baseUrl = baseUrl ?? resolveApiBase(),
        _http = client ?? http.Client();

  final String baseUrl;
  final http.Client _http;
  String? token;
  Duration timeout = const Duration(seconds: 5);

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        if (token != null) 'Authorization': 'Bearer $token',
      };

  Uri _uri(String path, [Map<String, String>? query]) {
    final p = path.startsWith('/') ? path : '/$path';
    return Uri.parse('$baseUrl$p').replace(queryParameters: query);
  }

  Future<dynamic> get(String path, {Map<String, String>? query}) => send('GET', path, null, query);

  Future<dynamic> post(String path, [Object? body]) => send('POST', path, body);

  /// Multipart upload (photos). Camera frames never leave the phone; only the final photo is sent.
  Future<dynamic> upload(String path, {required List<int> bytes, required String filename, Map<String, String> fields = const {}}) async {
    final req = http.MultipartRequest('POST', _uri(path))
      ..headers.addAll({if (token != null) 'Authorization': 'Bearer $token'})
      ..fields.addAll(fields)
      ..files.add(http.MultipartFile.fromBytes('file', bytes, filename: filename));
    final streamed = await _http.send(req).timeout(const Duration(seconds: 20));
    return _decode(await http.Response.fromStream(streamed));
  }

  /// Raw bytes of a file (for example an exercise GIF). [url] is a full link or
  /// an API path; the sign-in token is only sent to this API's own host.
  Future<Uint8List> download(String url, {Duration timeout = const Duration(seconds: 20)}) async {
    final uri = url.startsWith('http') ? Uri.parse(url) : _uri(url);
    final own = uri.host == Uri.parse(baseUrl).host;
    final r = await _http.get(uri, headers: {if (token != null && own) 'Authorization': 'Bearer $token'}).timeout(timeout);
    if (r.statusCode >= 400) throw ApiException(r.statusCode, 'Download failed');
    return r.bodyBytes;
  }

  /// Any JSON call (GET, POST, PUT, PATCH, DELETE); the outbox replays actions through this.
  Future<dynamic> send(String method, String path, [Object? body, Map<String, String>? query]) async {
    final m = method.toUpperCase();
    final req = http.Request(m, _uri(path, query))..headers.addAll(_headers);
    if (m != 'GET') req.body = jsonEncode(body ?? const <String, Object?>{});
    return _decode(await _http.send(req).then(http.Response.fromStream).timeout(timeout));
  }

  dynamic _decode(http.Response r) {
    final text = utf8.decode(r.bodyBytes);
    final data = text.isEmpty ? null : jsonDecode(text);
    if (r.statusCode >= 400) {
      final detail = data is Map ? (data['detail'] ?? data['message'] ?? text).toString() : text;
      throw ApiException(r.statusCode, detail);
    }
    return data;
  }
}

class ApiException implements Exception {
  ApiException(this.status, this.message);
  final int status;
  final String message;
  bool get isNetwork => status == 0;
  @override
  String toString() => 'ApiException($status): $message';
}
