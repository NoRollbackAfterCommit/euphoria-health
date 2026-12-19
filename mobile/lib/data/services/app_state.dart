import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart' show Locale;
import 'package:shared_preferences/shared_preferences.dart';

import '../../domain/models/user.dart';
import 'api_client.dart';
import 'local_store.dart';
import 'outbox.dart';

/// App-wide state: language, text size, app lock, and the signed-in person.
class AppState extends ChangeNotifier {
  AppState(this.api, this.store) : outbox = Outbox(api, store);
  final ApiClient api;
  final LocalStore store;
  final Outbox outbox;

  Locale locale = const Locale('bn');
  bool languageChosen = false;
  double textScale = 1.0;
  bool appLock = true;
  bool iosPreview = false;
  AppUser? user;
  bool offlineSession = false;

  bool get signedIn => user != null;

  /// Where the sign-in token and person are kept (also read by the background sync).
  static const tokenKey = 'eh.token', userKey = 'eh.user';

  /// The stored token and the signed-in person's id (both null when signed out).
  static (String?, String?) storedSession(SharedPreferences p) {
    final u = p.getString(userKey);
    return (p.getString(tokenKey), u == null ? null : AppUser.fromJson(jsonDecode(u) as Map<String, dynamic>).id);
  }

  Future<void> load() async {
    final p = await SharedPreferences.getInstance();
    final lang = p.getString('eh.lang');
    if (lang != null) {
      locale = Locale(lang);
      languageChosen = true;
    }
    textScale = p.getDouble('eh.textScale') ?? 1.0;
    appLock = p.getBool('eh.appLock') ?? true;
    api.token = p.getString(tokenKey);
    final u = p.getString(userKey);
    if (u != null) user = AppUser.fromJson(jsonDecode(u) as Map<String, dynamic>);
    offlineSession = p.getBool('eh.offline') ?? false;
    outbox.userId = user?.id;
    await outbox.load();
    notifyListeners();
  }

  Future<void> setLocale(String code) async {
    locale = Locale(code);
    languageChosen = true;
    notifyListeners();
    await (await SharedPreferences.getInstance()).setString('eh.lang', code);
  }

  Future<void> setTextScale(double v) async {
    textScale = v;
    notifyListeners();
    await (await SharedPreferences.getInstance()).setDouble('eh.textScale', v);
  }

  Future<void> setAppLock(bool v) async {
    appLock = v;
    notifyListeners();
    await (await SharedPreferences.getInstance()).setBool('eh.appLock', v);
  }

  void setIosPreview(bool v) {
    iosPreview = v;
    notifyListeners();
  }

  /// Ask the server to send a code. Returns null when sent, else a message.
  /// When the server cannot be reached, demo phones still work offline.
  Future<String?> requestCode(String phone) async {
    try {
      await api.post('/auth/request-code', {'login': phone});
      return null;
    } on ApiException catch (e) {
      return e.message;
    } catch (_) {
      return _persona(phone) != null ? null : 'Cannot reach the hospital server.';
    }
  }

  /// Verify the code, fetch /auth/me, and remember the person.
  Future<String?> verify(String phone, String code) async {
    try {
      final r = await api.post('/auth/verify', {'login': phone, 'code': code}) as Map<String, dynamic>;
      api.token = r['token'] as String;
      final me = await api.get('/auth/me') as Map<String, dynamic>;
      await _setUser(AppUser.fromJson({...me, 'phone': phone}), offline: false);
      return null;
    } on ApiException catch (e) {
      return e.message;
    } catch (_) {
      // Server out of reach: demo personas sign in with the dev code.
      final persona = _persona(phone);
      if (persona != null && code == '123456') {
        api.token = null;
        await _setUser(persona.toUser(), offline: true);
        return null;
      }
      return 'Cannot reach the hospital server.';
    }
  }

  Future<String?> signInAs(Persona p) async {
    final err = await requestCode(p.phone);
    if (err != null) return err;
    return verify(p.phone, '123456');
  }

  Persona? _persona(String phone) {
    for (final p in personas) {
      if (p.phone == phone) return p;
    }
    return null;
  }

  Future<void> _setUser(AppUser u, {required bool offline}) async {
    user = u;
    offlineSession = offline;
    if (!languageChosen) locale = Locale(u.isStaff ? 'en' : 'bn');
    await outbox.setUser(u.id);
    notifyListeners();
    final p = await SharedPreferences.getInstance();
    await p.setString(userKey, jsonEncode(u.toJson()));
    await p.setBool('eh.offline', offline);
    if (api.token != null) {
      await p.setString(tokenKey, api.token!);
    } else {
      await p.remove(tokenKey);
    }
  }

  /// Run by [signOut] while the sign-in token still works (for example: forget this phone's registration).
  final List<Future<void> Function()> beforeSignOut = [];

  Future<void> signOut() async {
    for (final hook in List.of(beforeSignOut)) {
      try {
        await hook();
      } catch (_) {/* signing out never fails */}
    }
    user = null;
    api.token = null;
    // Their waiting items stay on the phone and go out when they sign in again.
    await outbox.setUser(null);
    notifyListeners();
    final p = await SharedPreferences.getInstance();
    await p.remove(userKey);
    await p.remove(tokenKey);
    // Saved server answers belong to this person; the next one must not see them.
    await store.clearResponses();
  }
}
