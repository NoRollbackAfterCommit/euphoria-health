import 'local_store.dart';
import 'memory_local_store.dart';

/// Web build (demo and screenshots): keep everything in memory.
LocalStore openLocalStore() => MemoryLocalStore();
