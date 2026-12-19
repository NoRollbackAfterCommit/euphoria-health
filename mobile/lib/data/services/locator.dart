import '../../device/app_lock.dart';
import '../../device/devices.dart';
import '../repositories/aftercare_repository.dart';
import '../repositories/claims_repository.dart';
import '../repositories/eldercare_repository.dart';
import '../repositories/infection_repository.dart';
import '../repositories/physio_repository.dart';
import '../repositories/platform_repository.dart';
import '../repositories/reports_repository.dart';
import '../repositories/scribe_repository.dart';
import 'api_client.dart';
import 'app_state.dart';
import 'background_sync.dart';
import 'device_registration.dart';
import 'local_store.dart';
import 'sync_service.dart';

/// One place that builds the services and repositories. Views receive
/// repositories through their constructors and default to these.
final api = ApiClient();
final LocalStore localStore = openLocalStore();
final appState = AppState(api, localStore);
final syncService = SyncService(appState.outbox);

/// Sends the outbox while the app is closed (workmanager on Android/iOS; nothing on web and in tests).
final BackgroundSync backgroundSync = createBackgroundSync();

/// Camera, pose, speech, push and app lock: real on Android/iOS, simulated on web and in tests.
final Devices devices = createDevices();
final appLock = AppLockController(devices.lock, enabled: () => appState.appLock && appState.signedIn);

/// Registers this phone (push token, app lock) on sign-in and removes it on sign-out.
final deviceRegistration = DeviceRegistration(appState, devices.push);

final repos = Repos._();

class Repos {
  Repos._();
  late final platform = PlatformRepository(api, appState.outbox);
  late final reports = ReportsRepository(api, appState.outbox);
  late final claims = ClaimsRepository(api, appState.outbox);
  late final aftercare = AftercareRepository(api, appState.outbox);
  late final scribe = ScribeRepository(api, appState.outbox);
  late final infection = InfectionRepository(api, appState.outbox);
  late final physio = PhysioRepository(api, appState.outbox);
  late final eldercare = EldercareRepository(api, appState.outbox);
}
