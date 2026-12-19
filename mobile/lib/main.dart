import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'data/services/locator.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await appState.load();
  syncService.start(); // send the outbox on reconnect, on resume and every minute
  unawaited(backgroundSync.start()); // and every 15 min or so while the app is closed
  devices.push.opened.listen(router.go); // a tapped notification opens its screen
  unawaited(devices.push.init());
  deviceRegistration.start(); // POST /platform/devices on sign-in, token refresh and app-lock change
  unawaited(appLock.start()); // biometric lock on start and after time away
  runApp(const EuphoriaApp());
}
