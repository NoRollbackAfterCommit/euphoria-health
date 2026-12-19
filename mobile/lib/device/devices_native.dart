import 'dart:io';

import 'devices.dart';
import 'native/app_lock_native.dart';
import 'native/camera_native.dart';
import 'native/push_native.dart';
import 'native/speech_native.dart';

/// Android/iOS: the real plugins. Desktop and `flutter test`: simulations.
Devices createDevices() {
  if (!(Platform.isAndroid || Platform.isIOS) || Platform.environment.containsKey('FLUTTER_TEST')) return Devices.simulated();
  return Devices(
    pose: (joint, target) => MlKitPoseTracker(),
    speech: (_) => OnDeviceSpeech(),
    documentCamera: NativeDocumentCamera(),
    push: FirebasePush(),
    lock: LocalAuthLock(),
  );
}
