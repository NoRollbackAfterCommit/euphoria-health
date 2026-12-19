import 'dart:io';

import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../local/app_database.dart';
import 'drift_local_store.dart';
import 'local_store.dart';
import 'memory_local_store.dart';

/// Android/iOS: a SQLite file in the app's support folder, opened in a
/// background isolate. Widget tests (`flutter test`) use memory instead.
LocalStore openLocalStore() {
  if (Platform.environment.containsKey('FLUTTER_TEST')) return MemoryLocalStore();
  return DriftLocalStore(AppDatabase(LazyDatabase(() async {
    final dir = await getApplicationSupportDirectory();
    return NativeDatabase.createInBackground(File(p.join(dir.path, 'euphoria_health.sqlite')));
  })));
}
