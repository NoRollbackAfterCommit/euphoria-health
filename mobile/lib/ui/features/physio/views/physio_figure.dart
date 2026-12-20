import 'package:material_ui/material_ui.dart';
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

/// Opens the exercise's animated GIF (to keep, print or send on WhatsApp from the browser's share menu).
class FigureGifButton extends StatelessWidget {
  const FigureGifButton({super.key, required this.e, this.light = false, this.repo});
  final PhysioExercise e;
  final bool light;
  final PhysioRepository? repo;

  @override
  Widget build(BuildContext context) => TextButton.icon(
      style: TextButton.styleFrom(foregroundColor: light ? Colors.white : const Color(0xFF15803D), minimumSize: const Size(48, 48)),
      onPressed: () async {
        final ok = await launchGif((repo ?? repos.physio).gifUrl(e));
        if (!ok && context.mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(content: Text(context.tr('Could not open the picture', 'ছবিটি খোলা গেল না', 'तस्वीर नहीं खुली'))));
        }
      },
      icon: const Icon(Icons.share_rounded),
      label: Text(context.tr('Share the moving picture', 'চলমান ছবি পাঠান', 'चलती तस्वीर भेजें')));
}
