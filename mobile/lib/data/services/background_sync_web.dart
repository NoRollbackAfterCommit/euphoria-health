import 'background_sync.dart';

/// Web build: no background work.
BackgroundSync createBackgroundSync() => NoBackgroundSync();
