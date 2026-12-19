import 'package:material_ui/material_ui.dart';

/// A screen from a deferred library: loads the library once (on web: a separate
/// download), showing an empty page meanwhile, then builds [screen].
class DeferredScreen extends StatefulWidget {
  const DeferredScreen({super.key, required this.load, required this.screen});
  final Future<void> Function() load;
  final Widget Function() screen;

  static final _loaded = <Object>{};

  @override
  State<DeferredScreen> createState() => _DeferredScreenState();
}

class _DeferredScreenState extends State<DeferredScreen> {
  late bool _ready = DeferredScreen._loaded.contains(widget.load);

  @override
  void initState() {
    super.initState();
    if (!_ready) {
      widget.load().then((_) {
        DeferredScreen._loaded.add(widget.load);
        if (mounted) setState(() => _ready = true);
      });
    }
  }

  @override
  Widget build(BuildContext context) => _ready ? widget.screen() : const Scaffold();
}
