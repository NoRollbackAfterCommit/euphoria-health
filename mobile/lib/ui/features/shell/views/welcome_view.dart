import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/services/locator.dart';
import '../../../../domain/models/user.dart';
import '../../../../l10n/app_localizations.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

/// A02 Welcome and language. No bottom navigation. Bengali preselected.
class WelcomeScreen extends StatelessWidget {
  const WelcomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final top = MediaQuery.paddingOf(context).top;
    return Scaffold(
        backgroundColor: Colors.white,
        body: ListView(padding: EdgeInsets.zero, children: [
          Container(
              padding: EdgeInsets.fromLTRB(20, top + 16, 20, 24),
              decoration: const BoxDecoration(color: Colors.white, border: Border(bottom: BorderSide(color: EhColors.line))),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  const AppMark(),
                  const Spacer(),
                  TextButton.icon(onPressed: () => _demoSheet(context), icon: const Icon(Icons.login_rounded, size: 20), label: Text(t.demoLogins))
                ]),
                const SizedBox(height: 28),
                Text(t.appName, style: ehHeading(30, weight: FontWeight.w700)),
                const SizedBox(height: 2),
                Text(t.hospital, style: const TextStyle(color: EhColors.text2, fontSize: 16)),
                const SizedBox(height: 14),
                Text(t.welcomeLine, style: const TextStyle(color: EhColors.midnight, fontSize: 16.5, height: 1.45))
              ])),
          Padding(
              padding: const EdgeInsets.fromLTRB(20, 24, 20, 8),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  const Icon(Icons.translate_rounded, color: EhColors.text3, size: 20),
                  const SizedBox(width: 8),
                  Expanded(child: Text(t.chooseLanguage, style: ehHeading(19)))
                ]),
                const SizedBox(height: 12),
                const _LangCard('bn', 'বাংলা', 'Bengali', 'অ'),
                const SizedBox(height: 10),
                const _LangCard('en', 'English', 'ইংরেজি', 'A'),
                const SizedBox(height: 10),
                const _LangCard('hi', 'हिंदी', 'হিন্দি · Hindi', 'अ'),
                const SizedBox(height: 10),
                Text(t.changeLater, style: Theme.of(context).textTheme.bodySmall),
                const SizedBox(height: 18),
                FilledButton(
                    style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(56)),
                    onPressed: () {
                      appState.setLocale(context.lang);
                      context.push('/sign-in');
                    },
                    child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [Text(t.continueBtn), const SizedBox(width: 8), const Icon(Icons.arrow_forward_rounded)])),
                const SizedBox(height: 10),
                Center(
                    child: TextButton.icon(
                        onPressed: () => context.push('/gallery'),
                        icon: const Icon(Icons.apps_rounded),
                        label: Text(context.tr('See all 60 screens', 'সব ৬০টি স্ক্রিন দেখুন', 'सभी 60 स्क्रीन देखें'))))
              ]))
        ]));
  }
}

class _LangCard extends StatelessWidget {
  const _LangCard(this.code, this.name, this.sub, this.glyph);
  final String code, name, sub, glyph;

  @override
  Widget build(BuildContext context) {
    final on = context.lang == code;
    return Semantics(
        selected: on,
        button: true,
        child: InkWell(
            borderRadius: BorderRadius.circular(EhSpace.radius),
            onTap: () => appState.setLocale(code),
            child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                decoration: BoxDecoration(
                    color: on ? EhColors.cobaltTint : Colors.white,
                    borderRadius: BorderRadius.circular(EhSpace.radius),
                    border: Border.all(color: on ? EhColors.cobalt : EhColors.line, width: on ? 2 : 1)),
                child: Row(children: [
                  Container(
                      width: 44,
                      height: 44,
                      alignment: Alignment.center,
                      decoration: BoxDecoration(
                          color: Colors.white, borderRadius: BorderRadius.circular(10), border: Border.all(color: EhColors.line)),
                      child: Text(glyph, style: ehHeading(21, color: EhColors.midnight, weight: FontWeight.w600))),
                  const SizedBox(width: 14),
                  Expanded(
                      child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [Text(name, style: ehHeading(18)), Text(sub, style: const TextStyle(color: EhColors.text3, fontSize: 14))])),
                  on
                      ? const Icon(Icons.radio_button_checked_rounded, color: EhColors.cobalt, size: 26)
                      : const Icon(Icons.radio_button_unchecked_rounded, color: EhColors.lineStrong, size: 26)
                ]))));
  }
}

/// Role and demo switcher: one tap signs in as a seeded person (code 123456).
Future<void> _demoSheet(BuildContext context) => showEhSheet(context, const DemoPersonaSheet());

class DemoPersonaSheet extends StatefulWidget {
  const DemoPersonaSheet({super.key});

  @override
  State<DemoPersonaSheet> createState() => _DemoPersonaSheetState();
}

class _DemoPersonaSheetState extends State<DemoPersonaSheet> {
  String? busy;

  static const _style = {
    'ward_nurse': (EhModule.claims, Icons.photo_camera_rounded),
    'care_coordinator': (EhModule.aftercare, Icons.phone_in_talk_rounded),
    'doctor': (EhModule.scribe, Icons.mic_rounded),
    'infection_nurse': (EhModule.infection, Icons.coronavirus_rounded),
    'pathologist': (EhModule.reports, Icons.biotech_rounded),
    'patient': (EhModule.physio, Icons.accessibility_new_rounded),
    'family': (EhModule.eldercare, Icons.family_restroom_rounded)
  };

  @override
  Widget build(BuildContext context) => SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(AppLocalizations.of(context).demoLogins, style: ehHeading(22)),
        Text(context.tr('One tap signs in with code 123456.', 'এক ছোঁয়ায় ঢুকুন, কোড ১২৩৪৫৬।', 'एक टैप में साइन इन, कोड 123456।'),
            style: Theme.of(context).textTheme.bodyMedium),
        const SizedBox(height: 12),
        GridView.count(
            crossAxisCount: 2,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 10,
            crossAxisSpacing: 10,
            childAspectRatio: 1.35,
            children: [
              for (final p in personas)
                Builder(builder: (context) {
                  final st = _style[p.roles.first] ?? (EhModule.platform, Icons.admin_panel_settings_rounded);
                  return Stack(children: [
                    Positioned.fill(
                        child: BigTile(
                            icon: st.$2,
                            color: st.$1.color,
                            label: p.name,
                            sub: context.isBn ? p.labelBn : p.label,
                            onTap: busy != null ? null : () => _go(p))),
                    if (busy == p.phone) const Positioned.fill(child: Center(child: CircularProgressIndicator()))
                  ]);
                })
            ])
      ]));

  Future<void> _go(Persona p) async {
    setState(() => busy = p.phone);
    final router = GoRouter.of(context);
    final nav = Navigator.of(context);
    final err = await appState.signInAs(p);
    if (!mounted) return;
    setState(() => busy = null);
    if (err != null) {
      toast(context, err, icon: Icons.error_rounded, color: EhColors.critical);
      return;
    }
    nav.pop();
    router.go(p.kind == 'staff' ? '/staff/home' : '/family/home');
  }
}
