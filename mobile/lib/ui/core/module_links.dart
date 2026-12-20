import 'theme/app_theme.dart';

/// Module key from the API (`reports`, `claims` …) to its design colour and icon.
EhModule moduleOf(String? key) => switch ((key ?? '').toLowerCase()) {
      'reports' || 'lab_reports' || 'lab' => EhModule.reports,
      'claims' => EhModule.claims,
      'aftercare' => EhModule.aftercare,
      'scribe' => EhModule.scribe,
      'infection' || 'infection_watch' => EhModule.infection,
      'physio' => EhModule.physio,
      'eldercare' || 'elder_care' => EhModule.eldercare,
      _ => EhModule.platform,
    };

/// Where a staff task opens in the app.
String routeForTask(Map<String, dynamic> t) {
  final id = '${t['subject_id'] ?? t['id'] ?? ''}';
  return switch (moduleOf(t['module'] as String?)) {
    EhModule.aftercare => '/aftercare/callbacks/${id.isEmpty ? 'rahim' : id}',
    EhModule.claims => '/claims/documents',
    EhModule.infection => '/infection/alerts',
    EhModule.reports => id.isEmpty ? '/staff/holds' : '/staff/holds/$id',
    EhModule.scribe => '/scribe/today',
    _ => '/staff/alerts',
  };
}

/// Module home routes in the staff app, and which roles see them first.
const staffModules = [
  (EhModule.claims, '/claims/documents', ['ward_nurse', 'insurance_desk']),
  (EhModule.aftercare, '/aftercare/callbacks', ['care_coordinator']),
  (EhModule.scribe, '/scribe/today', ['doctor']),
  (EhModule.infection, '/infection/alerts', ['infection_nurse', 'microbiologist']),
  (EhModule.reports, '/staff/holds', ['pathologist', 'lab_manager', 'lab_technician']),
  // Physio on the staff phone: record a new exercise with the camera (draft, approved on the web).
  (EhModule.physio, '/physio/record', ['physiotherapist']),
];
