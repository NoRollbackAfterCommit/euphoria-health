import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/widgets.dart';
import 'package:image/image.dart' as img;

/// Phone-side photo checks before a claims document is uploaded (A02/A07).
/// The server checks again; this only stops obviously unusable photos.
class PhotoQuality {
  const PhotoQuality({required this.sharpness, required this.brightness, required this.edgesFound});

  /// Variance of the Laplacian on a 320 px grey copy. Low = blurred.
  final double sharpness;

  /// Mean grey level, 0..255.
  final double brightness;

  /// A bright page stands out from a darker border on all four sides.
  final bool edgesFound;

  static const minSharpness = 60.0, minBrightness = 60.0;

  bool get sharp => sharpness >= minSharpness;
  bool get lit => brightness >= minBrightness;
  bool get ok => sharp && lit && edgesFound;

  /// Same shape as the server's checks (`{label, passed}`).
  List<Map<String, dynamic>> get checks => [
        {'label': sharp ? 'It is sharp' : 'The print is blurred', 'passed': sharp},
        {'label': edgesFound ? 'All four corners are in' : 'The page edges are not in view', 'passed': edgesFound},
        {'label': lit ? 'The light is fine' : 'It is too dark', 'passed': lit},
      ];
}

/// Scores an encoded photo (JPEG/PNG). Null when it cannot be decoded.
PhotoQuality? assessPhoto(Uint8List encoded, {int width = 320}) {
  final decoded = img.decodeImage(encoded);
  if (decoded == null) return null;
  return assessGrey(img.grayscale(img.copyResize(decoded, width: width)));
}

/// Scores a grey image (the red channel is read).
PhotoQuality assessGrey(img.Image g) {
  final w = g.width, h = g.height;
  final px = Float64List(w * h);
  var sum = 0.0;
  for (var y = 0; y < h; y++) {
    for (var x = 0; x < w; x++) {
      sum += px[y * w + x] = g.getPixel(x, y).r.toDouble();
    }
  }
  final mean = sum / px.length;

  // Laplacian variance (4-neighbour kernel) over the inner pixels.
  var n = 0, s = 0.0, s2 = 0.0;
  for (var y = 1; y < h - 1; y++) {
    for (var x = 1; x < w - 1; x++) {
      final i = y * w + x;
      final lap = px[i - 1] + px[i + 1] + px[i - w] + px[i + w] - 4 * px[i];
      s += lap;
      s2 += lap * lap;
      n++;
    }
  }
  final variance = n == 0 ? 0.0 : s2 / n - math.pow(s / n, 2);

  // Edges: the bright page (above the mean) covers a sensible part of the
  // frame and leaves a darker margin along most of every border.
  final area = px.where((v) => v > mean).length / px.length;
  double share(int len, int Function(int i) at) {
    var b = 0;
    for (var i = 0; i < len; i++) {
      if (px[at(i)] > mean) b++;
    }
    return b / len;
  }

  final edgesFound = area > 0.2 &&
      area < 0.95 &&
      [share(w, (i) => i), share(w, (i) => (h - 1) * w + i), share(h, (i) => i * w), share(h, (i) => i * w + w - 1)].every((t) => t < 0.5);
  return PhotoQuality(sharpness: variance.toDouble(), brightness: mean, edgesFound: edgesFound);
}

/// A photo taken for a claims document, with the phone's checks.
class CapturedPhoto {
  const CapturedPhoto(this.bytes, this.quality);
  final Uint8List bytes;
  final PhotoQuality quality;
}

/// The back camera for claims documents. Android/iOS: the camera plugin.
/// Web and tests: [live] is false and the screens use the drawn stand-in.
abstract class DocumentCamera {
  bool get live;
  Future<bool> open();
  Future<void> close();
  Future<void> setFlash(bool on);
  Widget preview();

  /// Takes the photo and scores it. Null when no camera.
  Future<CapturedPhoto?> capture();
}

class SimulatedDocumentCamera implements DocumentCamera {
  @override
  bool get live => false;
  @override
  Future<bool> open() async => false;
  @override
  Future<void> close() async {}
  @override
  Future<void> setFlash(bool on) async {}
  @override
  Widget preview() => const SizedBox.shrink();
  @override
  Future<CapturedPhoto?> capture() async => null;
}
