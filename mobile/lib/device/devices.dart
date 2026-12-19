import 'app_lock.dart';
import 'document_camera.dart';
import 'pose.dart';
import 'push.dart';
import 'speech.dart';

export 'devices_web.dart' if (dart.library.io) 'devices_native.dart' show createDevices;

/// The phone's hardware features, one interface each. [createDevices] picks
/// the real plugins on Android/iOS and the simulations on web and in tests.
class Devices {
  const Devices({required this.pose, required this.speech, required this.documentCamera, required this.push, required this.lock});

  /// Simulations: the web demo build and `flutter test`.
  Devices.simulated()
      : this(
          pose: (joint, target) => SimulatedPoseTracker(joint: joint, target: target),
          speech: SimulatedSpeech.new,
          documentCamera: SimulatedDocumentCamera(),
          push: NoPush(),
          lock: NoAppLock(),
        );

  /// A tracker for one exercise (a new camera session each time).
  final PoseTracker Function(Joint joint, double target) pose;

  /// A recogniser for one consultation; [lines] are the sample lines the simulation plays.
  final SpeechCapture Function(List<(String, String, String)> lines) speech;
  final DocumentCamera documentCamera;
  final PushService push;
  final AppLock lock;
}
