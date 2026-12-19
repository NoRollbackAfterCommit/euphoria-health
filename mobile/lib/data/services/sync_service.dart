import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter/widgets.dart';

import 'outbox.dart';

/// Sends the outbox when it is likely to work: when the network comes back,
/// when the app returns to the foreground, every minute while open (only items
/// whose back-off has passed), and on pull-to-refresh / "Send now".
class SyncService {
  SyncService(this.outbox, {Stream<bool>? online}) : _online = online;

  final Outbox outbox;
  final Stream<bool>? _online;
  StreamSubscription<bool>? _sub;
  AppLifecycleListener? _life;
  Timer? _timer;
  bool _wasOnline = true;

  void start({Duration every = const Duration(minutes: 1)}) {
    _sub ??= (_online ?? _connectivity()).listen((on) {
      if (on && !_wasOnline) sync();
      _wasOnline = on;
    }, onError: (_) {});
    _life ??= AppLifecycleListener(onResume: sync);
    _timer ??= Timer.periodic(every, (_) {
      if (outbox.waiting > 0) sync();
    });
    sync();
  }

  static Stream<bool> _connectivity() {
    try {
      return Connectivity().onConnectivityChanged.map((r) => r.any((c) => c != ConnectivityResult.none));
    } catch (_) {
      return const Stream.empty();
    }
  }

  /// Send what is due. [force] (a person asked) also skips back-off and retries failed items.
  Future<int> sync({bool force = false}) async {
    if (outbox.items.isEmpty) return 0;
    try {
      return await outbox.flush(force: force);
    } catch (_) {
      return 0;
    }
  }

  void stop() {
    _sub?.cancel();
    _sub = null;
    _life?.dispose();
    _life = null;
    _timer?.cancel();
    _timer = null;
  }
}
