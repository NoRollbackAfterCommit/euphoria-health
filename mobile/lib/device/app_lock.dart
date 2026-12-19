import 'package:flutter/widgets.dart';

/// Device unlock (fingerprint, face, or the phone's PIN).
/// Android/iOS: local_auth. Web and tests: [NoAppLock] (never locks).
abstract class AppLock {
  Future<bool> available();
  Future<bool> authenticate(String reason);
}

class NoAppLock implements AppLock {
  @override
  Future<bool> available() async => false;
  @override
  Future<bool> authenticate(String reason) async => true;
}

/// Locks the app on start and when it comes back after [after] in the
/// background, while [enabled] says the setting is on and someone is signed in.
class AppLockController extends ChangeNotifier {
  AppLockController(this.lock, {required this.enabled, this.after = const Duration(minutes: 2), DateTime Function()? clock})
      : _now = clock ?? DateTime.now;

  final AppLock lock;
  final bool Function() enabled;
  final Duration after;
  final DateTime Function() _now;
  AppLifecycleListener? _life;
  DateTime? _hiddenAt;
  bool locked = false;
  bool _supported = false;

  Future<void> start() async {
    _supported = await lock.available();
    _life ??= AppLifecycleListener(onHide: () => _hiddenAt = _now(), onShow: _resumed);
    if (_supported && enabled()) _lock();
  }

  void _resumed() {
    final hidden = _hiddenAt;
    _hiddenAt = null;
    if (hidden != null && _now().difference(hidden) >= after) lockIfEnabled();
  }

  /// Locks now when the setting is on (also used by tests).
  void lockIfEnabled() {
    if (_supported && enabled()) _lock();
  }

  void _lock() {
    locked = true;
    notifyListeners();
    unlock();
  }

  bool _asking = false;

  Future<void> unlock() async {
    if (_asking || !locked) return;
    _asking = true;
    try {
      if (await lock.authenticate('Unlock Euphoria Health')) {
        locked = false;
        notifyListeners();
      }
    } catch (_) {/* stays locked; the lock screen offers another try */} finally {
      _asking = false;
    }
  }

  @override
  void dispose() {
    _life?.dispose();
    super.dispose();
  }
}
