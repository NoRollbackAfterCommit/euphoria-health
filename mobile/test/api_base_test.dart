import 'package:euphoria_health/data/services/api_client.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('EH_API_URL is the server address; /api is added once', () {
    expect(resolveApiBase(apiUrl: 'https://api.example.org', apiBase: '', release: false), 'https://api.example.org/api');
    expect(resolveApiBase(apiUrl: 'https://api.example.org/', apiBase: '', release: true), 'https://api.example.org/api');
    expect(resolveApiBase(apiUrl: 'http://10.0.2.2:8000/api', apiBase: 'x', release: false), 'http://10.0.2.2:8000/api');
  });

  test('API_BASE is used as given; defaults depend on the build mode', () {
    expect(resolveApiBase(apiUrl: '', apiBase: 'http://localhost:8005/api/', release: true), 'http://localhost:8005/api');
    expect(resolveApiBase(apiUrl: '', apiBase: '', release: true), 'https://stageapi.health.demosites.co.in/api');
    expect(resolveApiBase(apiUrl: '', apiBase: '', release: false), 'http://localhost:8000/api');
  });
}
