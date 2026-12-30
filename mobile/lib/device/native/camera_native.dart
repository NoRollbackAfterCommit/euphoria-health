import 'dart:async';
import 'dart:io';

import 'package:camera/camera.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:google_mlkit_pose_detection/google_mlkit_pose_detection.dart';

import '../document_camera.dart';
import '../pose.dart';

/// Opens the front or back camera. Null when there is none or permission is refused.
Future<CameraController?> _open(CameraLensDirection lens, ResolutionPreset preset, {ImageFormatGroup? format}) async {
  try {
    final cams = await availableCameras();
    if (cams.isEmpty) return null;
    final cam = cams.firstWhere((c) => c.lensDirection == lens, orElse: () => cams.first);
    final c = CameraController(cam, preset, enableAudio: false, imageFormatGroup: format);
    await c.initialize();
    return c;
  } on CameraException {
    return null;
  }
}

/// Shows [c]'s picture (letterboxed) with [overlay] on exactly the same box.
Widget _preview(ValueListenable<CameraController?> c, [Widget? overlay]) => ValueListenableBuilder(
      valueListenable: c,
      builder: (_, ctrl, _) => ctrl == null ? (overlay ?? const SizedBox.shrink()) : Center(child: CameraPreview(ctrl, child: overlay)),
    );

// ============================================================================ Physio: camera + ML Kit pose
/// Front camera frames go to ML Kit pose detection on the phone; only the
/// landmarks leave this class. Nothing is recorded or stored.
class MlKitPoseTracker implements PoseTracker {
  final _ctrl = ValueNotifier<CameraController?>(null);
  final _out = StreamController<BodyPose?>.broadcast();
  PoseDetector? _detector;
  bool _busy = false;

  @override
  bool get shared => true;

  @override
  Stream<BodyPose?> get poses => _out.stream;

  @override
  Future<bool> start() async {
    if (_ctrl.value != null) return true;
    final c = await _open(CameraLensDirection.front, ResolutionPreset.medium,
        format: Platform.isAndroid ? ImageFormatGroup.nv21 : ImageFormatGroup.bgra8888);
    if (c == null) return false;
    _detector ??= PoseDetector(options: PoseDetectorOptions(mode: PoseDetectionMode.stream));
    _ctrl.value = c;
    await c.startImageStream((frame) => _process(c, frame));
    return true;
  }

  Future<void> _process(CameraController c, CameraImage frame) async {
    final detector = _detector;
    if (_busy || detector == null) return; // drop frames while the model is working
    _busy = true;
    try {
      final rotation = InputImageRotationValue.fromRawValue(c.description.sensorOrientation) ?? InputImageRotation.rotation0deg;
      final format = InputImageFormatValue.fromRawValue(frame.format.raw as int);
      if (format == null) return;
      final bytes = frame.planes.length == 1
          ? frame.planes.first.bytes
          : Uint8List.fromList([for (final p in frame.planes) ...p.bytes]);
      final input = InputImage.fromBytes(
        bytes: bytes,
        metadata: InputImageMetadata(size: Size(frame.width.toDouble(), frame.height.toDouble()), rotation: rotation, format: format, bytesPerRow: frame.planes.first.bytesPerRow),
      );
      final found = await detector.processImage(input);
      if (_ctrl.value != c) return; // stopped meanwhile
      // Landmarks come in the upright image; normalise and mirror like the front preview.
      final turned = rotation == InputImageRotation.rotation90deg || rotation == InputImageRotation.rotation270deg;
      final w = (turned ? frame.height : frame.width).toDouble(), h = (turned ? frame.width : frame.height).toDouble();
      final mirror = c.description.lensDirection == CameraLensDirection.front;
      _out.add(found.isEmpty
          ? null
          : BodyPose({
              for (final p in BodyPoint.values)
                if (found.first.landmarks[PoseLandmarkType.values.byName(p.name)] case final l?)
                  p: Landmark(mirror ? 1 - l.x / w : l.x / w, l.y / h, l.likelihood),
            }, aspect: w / h));
    } catch (_) {
      // A bad frame is skipped.
    } finally {
      _busy = false;
    }
  }

  @override
  Future<void> stop() async {
    final c = _ctrl.value;
    _ctrl.value = null;
    if (c != null) {
      if (c.value.isStreamingImages) await c.stopImageStream();
      await c.dispose();
    }
    final d = _detector;
    _detector = null;
    await d?.close();
  }

  @override
  Widget preview(Widget overlay) => _preview(_ctrl, overlay);
}

// ============================================================================ Claims: back camera photo
class NativeDocumentCamera implements DocumentCamera {
  final _ctrl = ValueNotifier<CameraController?>(null);

  @override
  bool get live => true;

  @override
  Future<bool> open() async {
    _ctrl.value ??= await _open(CameraLensDirection.back, ResolutionPreset.high);
    return _ctrl.value != null;
  }

  @override
  Future<void> close() async {
    final c = _ctrl.value;
    _ctrl.value = null;
    await c?.dispose();
  }

  @override
  Future<void> setFlash(bool on) async => _ctrl.value?.setFlashMode(on ? FlashMode.torch : FlashMode.off);

  @override
  Widget preview() => _preview(_ctrl);

  @override
  Future<CapturedPhoto?> capture() async {
    final c = _ctrl.value;
    if (c == null) return null;
    final bytes = await (await c.takePicture()).readAsBytes();
    final q = await compute(assessPhoto, bytes);
    return q == null ? null : CapturedPhoto(bytes, q);
  }
}
