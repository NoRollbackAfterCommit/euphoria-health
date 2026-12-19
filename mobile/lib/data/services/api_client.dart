import 'dart:convert';

import 'package:http/http.dart' as http;

/// Thin JSON client for the Euphoria Health API.
/// Base URL: `--dart-define=API_BASE=http://host:port/api` (default http://localhost:8000/api).
class ApiClient {
  ApiClient({String? baseUrl, http.Client? client})
      : baseUrl = baseUrl ?? const String.fromEnvironment('API_BASE', defaultValue: 'http://localhost:8000/api'),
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

  Future<dynamic> get(String path, {Map<String, String>? query}) async =>
      _decode(await _http.get(_uri(path, query), headers: _headers).timeout(timeout));

  Future<dynamic> post(String path, [Object? body]) async =>
      _decode(await _http.post(_uri(path), headers: _headers, body: jsonEncode(body ?? {})).timeout(timeout));

  Future<dynamic> put(String path, [Object? body]) async =>
      _decode(await _http.put(_uri(path), headers: _headers, body: jsonEncode(body ?? {})).timeout(timeout));

  Future<dynamic> patch(String path, [Object? body]) async =>
      _decode(await _http.patch(_uri(path), headers: _headers, body: jsonEncode(body ?? {})).timeout(timeout));

  /// Multipart upload (photos). Camera frames never leave the phone; only the final photo is sent.
  Future<dynamic> upload(String path, {required List<int> bytes, required String filename, Map<String, String> fields = const {}}) async {
    final req = http.MultipartRequest('POST', _uri(path))
      ..headers.addAll({if (token != null) 'Authorization': 'Bearer $token'})
      ..fields.addAll(fields)
      ..files.add(http.MultipartFile.fromBytes('file', bytes, filename: filename));
    final streamed = await _http.send(req).timeout(const Duration(seconds: 20));
    return _decode(await http.Response.fromStream(streamed));
  }

  Future<dynamic> send(String method, String path, [Object? body]) => switch (method.toUpperCase()) {
        'PUT' => put(path, body),
        'PATCH' => patch(path, body),
        'GET' => get(path),
        _ => post(path, body),
      };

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
