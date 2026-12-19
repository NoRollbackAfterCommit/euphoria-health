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

/// One place that builds the services and repositories. Views receive
/// repositories through their constructors and default to these.
final api = ApiClient();
final appState = AppState(api);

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
