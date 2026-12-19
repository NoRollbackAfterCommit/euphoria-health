import 'package:drift/drift.dart';

part 'app_database.g.dart';

/// Actions waiting to be sent to the hospital server, oldest first.
@DataClassName('OutboxRow')
class OutboxEntries extends Table {
  IntColumn get id => integer().autoIncrement()();
  TextColumn get module => text()();
  TextColumn get method => text()();
  TextColumn get path => text()();
  TextColumn get body => text().withDefault(const Constant('{}'))(); // JSON
  TextColumn get label => text().withDefault(const Constant(''))();
  DateTimeColumn get createdAt => dateTime()();
  IntColumn get attempts => integer().withDefault(const Constant(0))();
  TextColumn get lastError => text().nullable()();
  TextColumn get status => text().withDefault(const Constant('pending'))(); // pending | failed
  DateTimeColumn get nextAttemptAt => dateTime().nullable()();

  /// Set when later items refer to the id the server gives this one
  /// (for example a physio session created offline, then its sets).
  TextColumn get localRef => text().nullable()();

  /// Who queued it. Only sent while that person is signed in (shared phones).
  TextColumn get userId => text().nullable()();
}

/// The latest server answer per endpoint, shown when the server is out of reach.
@DataClassName('CachedResponseRow')
class CachedResponses extends Table {
  TextColumn get key => text()();
  TextColumn get body => text()(); // JSON
  DateTimeColumn get fetchedAt => dateTime()();

  @override
  Set<Column> get primaryKey => {key};
}

/// Server ids for items created offline (local ref -> server id).
@DataClassName('LocalRefRow')
class LocalRefs extends Table {
  TextColumn get localRef => text()();
  TextColumn get serverId => text()();

  @override
  Set<Column> get primaryKey => {localRef};
}

@DriftDatabase(tables: [OutboxEntries, CachedResponses, LocalRefs])
class AppDatabase extends _$AppDatabase {
  AppDatabase(super.e);

  @override
  int get schemaVersion => 2;

  @override
  MigrationStrategy get migration => MigrationStrategy(onUpgrade: (m, from, to) async {
        if (from < 2) await m.addColumn(outboxEntries, outboxEntries.userId);
      });
}
