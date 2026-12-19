/// Push notifications and local alerts.
///
/// Android/iOS: Firebase Cloud Messaging (only when the Firebase config files
/// are in the app, see mobile/README.md) plus local notifications for Elder
/// Care fall alerts. Web and tests: [NoPush].
///
/// The token is sent to the server by `DeviceRegistration` (POST /platform/devices).
abstract class PushService {
  /// FCM token once registered; null when push is off.
  String? get token;

  /// Emits whenever [token] is first known or refreshed.
  Stream<String?> get tokens;

  /// Routes to open when a notification is tapped (for example `/eldercare/alert/12`).
  Stream<String> get opened;

  /// Asks permission, starts FCM when configured, and shows Elder Care fall
  /// alerts as urgent local notifications.
  Future<void> init();
}

/// Where a push message should lead: its `route`, else the Elder Care alert.
String? routeFor(Map<String, dynamic> data) {
  final route = data['route'];
  if (route is String && route.startsWith('/')) return route;
  final alert = data['alert_id'];
  return data['module'] == 'eldercare' && alert != null ? '/eldercare/alert/$alert' : null;
}

/// True when a push message is an Elder Care fall alert.
bool isFallAlert(Map<String, dynamic> data) => data['module'] == 'eldercare' && data['kind'] == 'fall';

class NoPush implements PushService {
  @override
  String? get token => null;
  @override
  Stream<String?> get tokens => const Stream.empty();
  @override
  Stream<String> get opened => const Stream.empty();
  @override
  Future<void> init() async {}
}
