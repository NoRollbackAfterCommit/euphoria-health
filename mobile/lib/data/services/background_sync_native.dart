import 'dart:io';

import 'package:flutter/widgets.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:workmanager/workmanager.dart';

import 'api_client.dart';
import 'background_sync.dart';
import 'local_store.dart';

/// Must match `BGTaskSchedulerPermittedIdentifiers` in ios/Runner/Info.plist and AppDelegate.swift.
const outboxSyncTask = 'health.euphoria.euphoriaHealth.outboxSync';

/// Android/iOS: `workmanager`; widget tests (`flutter test`) and other platforms: none.
BackgroundSync createBackgroundSync() =>
    (Platform.isAndroid || Platform.isIOS) && !Platform.environment.containsKey('FLUTTER_TEST') ? WorkmanagerSync() : NoBackgroundSync();

/// Runs in a background isolate started by the OS: open the drift database, read
/// the stored sign-in and flush the outbox.
@pragma('vm:entry-point')
void outboxSyncDispatcher() {
  Workmanager().executeTask((task, _) async {
    WidgetsFlutterBinding.ensureInitialized();
    final store = openLocalStore();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.reload(); // the app may have signed in or out since this isolate last read
      await backgroundFlush(store, ApiClient(), prefs);
      return true;
    } catch (_) {
      return false; // the OS retries later
    } finally {
      await store.close();
    }
  });
}

/// Android: periodic WorkManager job every 15 min (the minimum) when online.
/// iOS: BGAppRefreshTask; iOS decides when it actually runs.
class WorkmanagerSync implements BackgroundSync {
  @override
  Future<void> start() async {
    try {
      await Workmanager().initialize(outboxSyncDispatcher);
      await Workmanager().registerPeriodicTask(outboxSyncTask, outboxSyncTask,
          frequency: const Duration(minutes: 15),
          constraints: Constraints(networkType: NetworkType.connected),
          existingWorkPolicy: ExistingPeriodicWorkPolicy.keep);
    } catch (_) {/* no background sync on this phone; foreground sync still runs */}
  }
}
