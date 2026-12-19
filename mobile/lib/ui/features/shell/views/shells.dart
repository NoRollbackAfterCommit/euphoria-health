import 'package:cupertino_ui/cupertino_ui.dart' show CupertinoTabBar;
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/services/locator.dart';
import '../../../../l10n/app_localizations.dart';
import '../../../core/theme/app_theme.dart';

class _Dest {
  const _Dest(this.icon, this.selected, this.label, this.color, {this.badge = false});
  final IconData icon, selected;
  final String label;
  final Color color;
  final bool badge;
}

/// Bottom navigation: Material NavigationBar on Android/web, CupertinoTabBar on iPhone.
class _AdaptiveNav extends StatelessWidget {
  const _AdaptiveNav({required this.shell, required this.items});
  final StatefulNavigationShell shell;
  final List<_Dest> items;

  void _go(int i) => shell.goBranch(i, initialLocation: i == shell.currentIndex);

  @override
  Widget build(BuildContext context) {
    final ios = Theme.of(context).platform == TargetPlatform.iOS || appState.iosPreview;
    if (ios) {
      return CupertinoTabBar(
        currentIndex: shell.currentIndex,
        onTap: _go,
        height: 58,
        activeColor: items[shell.currentIndex].color,
        items: [
          for (final d in items)
            BottomNavigationBarItem(icon: Badge(isLabelVisible: d.badge, smallSize: 9, child: Icon(d.icon)), activeIcon: Icon(d.selected), label: d.label),
        ],
      );
    }
    return NavigationBar(
      selectedIndex: shell.currentIndex,
      onDestinationSelected: _go,
      indicatorColor: items[shell.currentIndex].color.withValues(alpha: 0.16),
      destinations: [
        for (final d in items)
          NavigationDestination(
            icon: Badge(isLabelVisible: d.badge, smallSize: 9, backgroundColor: EhColors.critical, child: Icon(d.icon)),
            selectedIcon: Icon(d.selected, color: d.color),
            label: d.label,
          ),
      ],
    );
  }
}

/// Staff shell: Home, Work, Alerts, Me.
class StaffShell extends StatelessWidget {
  const StaffShell({super.key, required this.shell});
  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
      body: shell,
      bottomNavigationBar: _AdaptiveNav(shell: shell, items: [
        _Dest(Icons.home_outlined, Icons.home_rounded, t.navHome, EhColors.cobalt),
        _Dest(Icons.grid_view_outlined, Icons.grid_view_rounded, t.navTasks, EhColors.violet),
        _Dest(Icons.notifications_none_rounded, Icons.notifications_rounded, t.navAlerts, EhColors.rose, badge: true),
        _Dest(Icons.person_outline_rounded, Icons.person_rounded, t.navMe, EhColors.teal),
      ]),
    );
  }
}

/// Patient and family shell, Bengali first: Home, Reports, Plan, Exercise, Home care.
class FamilyShell extends StatelessWidget {
  const FamilyShell({super.key, required this.shell});
  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
      body: shell,
      bottomNavigationBar: _AdaptiveNav(shell: shell, items: [
        _Dest(Icons.home_outlined, Icons.home_rounded, t.navHome, EhColors.cobalt),
        _Dest(Icons.science_outlined, Icons.science_rounded, t.navReports, EhColors.violet),
        _Dest(Icons.favorite_border_rounded, Icons.favorite_rounded, t.navPlan, EhColors.pink),
        _Dest(Icons.directions_run_outlined, Icons.directions_run_rounded, t.navExercise, EhColors.green),
        _Dest(Icons.elderly_outlined, Icons.elderly_rounded, t.navCare, EhColors.sky),
      ]),
    );
  }
}
