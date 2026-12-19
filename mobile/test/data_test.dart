import 'package:euphoria_health/data/repositories/eldercare_repository.dart';
import 'package:euphoria_health/data/repositories/infection_repository.dart';
import 'package:euphoria_health/data/repositories/physio_repository.dart';
import 'package:euphoria_health/data/repositories/scribe_repository.dart';
import 'package:euphoria_health/data/services/api_client.dart';
import 'package:euphoria_health/data/services/memory_local_store.dart';
import 'package:euphoria_health/data/services/outbox.dart';
import 'package:euphoria_health/device/pose.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  test('without a session, repositories return bundled demo data', () async {
    final api = ApiClient();
    final outbox = Outbox(api, MemoryLocalStore());
    final scribe = await ScribeRepository(api, outbox).today();
    expect(scribe.live, isFalse);
    expect(scribe.data['items'] as List, isNotEmpty);
    final cluster = await InfectionRepository(api, outbox).cluster('cl-4b');
    expect(cluster.data['organism'], 'Klebsiella pneumoniae');
    final home = await EldercareRepository(api, outbox).home('paused');
    expect(home.data['state'], 'paused');
  });

  test('offline actions wait in the outbox and survive a restart', () async {
    final api = ApiClient();
    final store = MemoryLocalStore();
    final outbox = Outbox(api, store)..userId = 'u1';
    final ok = await InfectionRepository(api, outbox).decide('cl-4b', 'confirm', ['shared_bay'], '');
    expect(ok, isFalse);
    expect(outbox.items.single.path, '/infection/clusters/cl-4b/decision');

    final again = Outbox(api, store)..userId = 'u1';
    await again.load();
    expect(again.items.single.label, 'Cluster confirmed');
    await again.clear();
    expect(again.items, isEmpty);
  });

  test('a physio session walks sets, then exercises, then ends', () async {
    final api = ApiClient();
    final repo = PhysioRepository(api, Outbox(api, MemoryLocalStore()));
    final ex = (PhysioRepository.demoToday()['exercises'] as List).cast<PhysioExercise>();
    final s = await repo.startSession(ex);
    expect(s.current.changed, isTrue); // demo starts on the changed exercise
    await repo.uploadSet(const [Rep(90, 0), Rep(92, 0), Rep(95, 0)]);
    expect(s.bestAngle, 95);
    expect(repo.advance(), isTrue);
    expect(s.setNo, 2);
    expect(repo.advance(), isTrue); // next exercise
    expect(s.setNo, 1);
    expect(repo.advance(), isTrue);
    expect(repo.advance(), isFalse); // all done
  });
}
