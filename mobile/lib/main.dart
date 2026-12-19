import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'data/services/locator.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await appState.load();
  syncService.start(); // send the outbox on reconnect, on resume and every minute
  runApp(const EuphoriaApp());
}
