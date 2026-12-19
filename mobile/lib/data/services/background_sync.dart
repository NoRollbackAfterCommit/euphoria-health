import 'package:shared_preferences/shared_preferences.dart';

import 'api_client.dart';
import 'app_state.dart';
import 'local_store.dart';
import 'outbox.dart';

export 'background_sync_web.dart' if (dart.library.io) 'background_sync_native.dart' show createBackgroundSync;

/// Sends the outbox while the app is closed. Android/iOS: `workmanager`
/// ([createBackgroundSync] in background_sync_native.dart); web and tests: [NoBackgroundSync].
abstract class BackgroundSync {
  /// Schedules the periodic work (safe to call on every start).
  Future<void> start();
}

class NoBackgroundSync implements BackgroundSync {
  @override
  Future<void> start() async {}
}

/// The background task itself: with the stored sign-in, send what the signed-in
/// person has waiting through the normal [Outbox.flush] (back-off respected; other
/// people's and pre-update items are never sent). Returns how many the server took.
Future<int> backgroundFlush(LocalStore store, ApiClient api, SharedPreferences prefs) async {
  final (token, userId) = AppState.storedSession(prefs);
  if (token == null || userId == null) return 0;
  api.token = token;
  return (Outbox(api, store)..userId = userId).flush();
}
