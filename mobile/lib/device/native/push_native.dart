import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../push.dart';

final _local = FlutterLocalNotificationsPlugin();
const _fallChannel = AndroidNotificationDetails(
  'fall_alerts',
  'Fall alerts',
  channelDescription: 'Elder Care: a fall or a call for help at home',
  importance: Importance.max,
  priority: Priority.high,
  category: AndroidNotificationCategory.alarm,
  fullScreenIntent: true,
);

Future<void> _initLocal([void Function(String route)? onTap]) => _local.initialize(
      settings: const InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
        iOS: DarwinInitializationSettings(requestAlertPermission: false, requestBadgePermission: false, requestSoundPermission: false),
      ),
      onDidReceiveNotificationResponse: (r) {
        if (r.payload != null) onTap?.call(r.payload!);
      },
    );

Future<void> _showFall(String id, String title, String body) => _local.show(
      id: id.hashCode,
      title: title,
      body: body,
      notificationDetails: const NotificationDetails(android: _fallChannel, iOS: DarwinNotificationDetails(interruptionLevel: InterruptionLevel.timeSensitive)),
      payload: '/eldercare/alert/$id',
    );

/// Data-only fall alerts that arrive while the app is closed.
@pragma('vm:entry-point')
Future<void> _onBackground(RemoteMessage m) async {
  await Firebase.initializeApp();
  if (isFallAlert(m.data) && m.notification == null) {
    await _initLocal();
    await _showFall('${m.data['alert_id']}', '${m.data['title'] ?? 'Fall alert'}', '${m.data['body'] ?? ''}');
  }
}

/// FCM + local notifications. Starts only when the Firebase config is in the
/// app (google-services.json / GoogleService-Info.plist); otherwise push stays
/// off and [token] is null. Local fall alerts work either way.
class FirebasePush implements PushService {
  final _opened = StreamController<String>.broadcast();
  String? _token;

  @override
  String? get token => _token;
  @override
  Stream<String> get opened => _opened.stream;

  @override
  Future<void> init() async {
    await _initLocal(_opened.add);
    await _local.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>()?.requestNotificationsPermission();
    try {
      await Firebase.initializeApp();
    } catch (_) {
      return; // no Firebase config in this build: push off
    }
    final fcm = FirebaseMessaging.instance;
    await fcm.requestPermission();
    FirebaseMessaging.onBackgroundMessage(_onBackground);
    FirebaseMessaging.onMessage.listen((m) {
      if (isFallAlert(m.data)) {
        _showFall('${m.data['alert_id']}', m.notification?.title ?? '${m.data['title'] ?? 'Fall alert'}', m.notification?.body ?? '${m.data['body'] ?? ''}');
      }
    });
    void open(RemoteMessage m) {
      if (routeFor(m.data) case final r?) _opened.add(r);
    }

    FirebaseMessaging.onMessageOpenedApp.listen(open);
    if (await fcm.getInitialMessage() case final m?) open(m);
    // No device endpoint in docs/api/platform.md yet: keep the token on the phone.
    Future<void> keep(String? t) async {
      _token = t;
      if (t != null) await (await SharedPreferences.getInstance()).setString('eh.fcmToken', t);
    }

    // Token registration is the default path; register()/onRegistered need
    // FID registration switched on in the native config first.
    // ignore: deprecated_member_use
    await keep(await fcm.getToken());
    // ignore: deprecated_member_use
    fcm.onTokenRefresh.listen(keep);
  }
}
