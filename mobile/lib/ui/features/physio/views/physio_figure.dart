import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:material_ui/material_ui.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../../data/repositories/physio_repository.dart';
import '../../../../data/services/locator.dart';
import '../../../core/i18n.dart';
import '../../../core/widgets/exercise_figure.dart';

/// The animated figure of one programme exercise: the app's library drawing, or
/// for an exercise recorded by the physiotherapist (`rec:<id>`) the figure from
/// the server (the generic figure until it arrives).
class PhysioFigure extends StatefulWidget {
  const PhysioFigure({super.key, required this.e, this.size = 120, this.animate, this.background = true, this.repo});
  final PhysioExercise e;
  final double size;
  final bool? animate;
  final bool background;
  final PhysioRepository? repo;

  @override
  State<PhysioFigure> createState() => _PhysioFigureState();
}

class _PhysioFigureState extends State<PhysioFigure> {
  Figure? recorded;

  @override
  void initState() {
    super.initState();
    if (widget.e.drawing.startsWith('rec:')) {
      (widget.repo ?? repos.physio).recordedFigure(widget.e.drawing).then((f) {
        if (mounted && f != null) setState(() => recorded = f);
      });
    }
  }

  @override
  Widget build(BuildContext context) =>
      ExerciseFigure(drawing: widget.e.drawing, figure: recorded, size: widget.size, animate: widget.animate, background: widget.background);
}

/// Opens a GIF link outside the app (browser or viewer, which can share it).
Future<bool> launchGif(String url) async {
  try {
    return await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
  } catch (_) {
    return false;
  }
}

/// Where the share sheet should point from on iPad (the button that was tapped).
Rect? _origin(BuildContext context) {
  final box = context.findRenderObject();
  return box is RenderBox && box.hasSize ? box.localToGlobal(Offset.zero) & box.size : null;
}

/// A file name for the GIF from the exercise name (letters and digits only).
String gifFileName(String name) {
  final slug = name.toLowerCase().replaceAll(RegExp(r'[^a-z0-9]+'), '-').replaceAll(RegExp(r'^-+|-+$'), '');
  return '${slug.isEmpty ? 'exercise' : slug}.gif';
}

/// Shares the exercise's animated GIF itself through the system share sheet
/// (WhatsApp, Messages, e-mail, save to files…), with the exercise name as the
/// text. The GIF is downloaded to a temporary file first; if that fails the
/// link is shared instead, and if sharing fails too the link is opened.
/// False only when nothing could be done.
Future<bool> shareGif(BuildContext context, {required String url, required String name, PhysioRepository? repo}) async {
  final origin = _origin(context);
  final bytes = await (repo ?? repos.physio).gifBytes(url);
  if (bytes != null) {
    try {
      final fileName = gifFileName(name);
      XFile file;
      if (kIsWeb) {
        file = XFile.fromData(bytes, mimeType: 'image/gif', name: fileName);
      } else {
        final path = p.join((await getTemporaryDirectory()).path, fileName);
        await XFile.fromData(bytes, mimeType: 'image/gif').saveTo(path);
        file = XFile(path, mimeType: 'image/gif', name: fileName);
      }
      await SharePlus.instance.share(ShareParams(files: [file], text: name, subject: name, sharePositionOrigin: origin));
      return true;
    } catch (_) {/* fall back to the link */}
  }
  try {
    await SharePlus.instance.share(ShareParams(text: '$name\n$url', subject: name, sharePositionOrigin: origin));
    return true;
  } catch (_) {
    return launchGif(url);
  }
}

/// Shares the exercise's animated GIF (to send on WhatsApp, keep or print).
class FigureGifButton extends StatefulWidget {
  const FigureGifButton({super.key, required this.e, this.light = false, this.repo});
  final PhysioExercise e;
  final bool light;
  final PhysioRepository? repo;

  @override
  State<FigureGifButton> createState() => _FigureGifButtonState();
}

class _FigureGifButtonState extends State<FigureGifButton> {
  bool busy = false;

  @override
  Widget build(BuildContext context) => TextButton.icon(
      style: TextButton.styleFrom(foregroundColor: widget.light ? Colors.white : const Color(0xFF15803D), minimumSize: const Size(48, 48)),
      onPressed: busy
          ? null
          : () async {
              setState(() => busy = true);
              final repo = widget.repo ?? repos.physio;
              final ok = await shareGif(context, url: repo.gifUrl(widget.e), name: widget.e.name.of(context), repo: repo);
              if (!context.mounted) return;
              setState(() => busy = false);
              if (!ok) {
                ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(content: Text(context.tr('Could not share the picture', 'ছবিটি পাঠানো গেল না', 'तस्वीर नहीं भेजी जा सकी'))));
              }
            },
      icon: busy
          ? SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2, color: widget.light ? Colors.white : const Color(0xFF15803D)))
          : const Icon(Icons.share_rounded),
      label: Text(context.tr('Share the moving picture', 'চলমান ছবি পাঠান', 'चलती तस्वीर भेजें')));
}
