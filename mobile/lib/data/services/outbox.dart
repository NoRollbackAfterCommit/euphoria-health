import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api_client.dart';

/// Actions taken while the hospital server cannot be reached wait here and are
/// sent later. The server is the source of truth; local drafts are never overwritten.
/// Stored in shared_preferences for now (next step: drift/SQLite, see README).
class Outbox extends ChangeNotifier {
  Outbox(this.api);
  final ApiClient api;
  static const _key = 'eh.outbox';
  final List<OutboxItem> items = [];

  Future<void> load() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getStringList(_key) ?? [];
    items
      ..clear()
      ..addAll(raw.map((s) => OutboxItem.fromJson(jsonDecode(s) as Map<String, dynamic>)));
    notifyListeners();
  }

  Future<void> _save() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setStringList(_key, items.map((i) => jsonEncode(i.toJson())).toList());
  }

  /// Try to send now; when the server is out of reach keep it for later.
  /// Returns true when the server accepted the action.
  Future<bool> send(String method, String path, Map<String, dynamic> body, {required String label}) async {
    try {
      await api.send(method, path, body);
      return true;
    } on ApiException catch (e) {
      // 404/405: endpoint not built yet. Keep it so nothing is lost.
      if (e.status >= 500 || e.status == 404 || e.status == 405 || e.status == 0) {
        await queue(method, path, body, label);
      }
      return false;
    } catch (_) {
      await queue(method, path, body, label);
      return false;
    }
  }

  Future<void> queue(String method, String path, Map<String, dynamic> body, String label) async {
    items.add(OutboxItem(method, path, body, label, DateTime.now()));
    await _save();
    notifyListeners();
  }

  /// Send everything that is waiting. Items the server still refuses stay.
  Future<int> flush() async {
    var sent = 0;
    for (final item in List.of(items)) {
      try {
        await api.send(item.method, item.path, item.body);
        items.remove(item);
        sent++;
      } catch (_) {/* keep waiting */}
    }
    await _save();
    notifyListeners();
    return sent;
  }

  Future<void> clear() async {
    items.clear();
    await _save();
    notifyListeners();
  }
}

class OutboxItem {
  OutboxItem(this.method, this.path, this.body, this.label, this.createdAt);
  final String method, path, label;
  final Map<String, dynamic> body;
  final DateTime createdAt;

  Map<String, dynamic> toJson() =>
      {'method': method, 'path': path, 'body': body, 'label': label, 'at': createdAt.toIso8601String()};
  factory OutboxItem.fromJson(Map<String, dynamic> j) => OutboxItem(j['method'] as String, j['path'] as String,
      Map<String, dynamic>.from(j['body'] as Map), j['label'] as String, DateTime.parse(j['at'] as String));
}
