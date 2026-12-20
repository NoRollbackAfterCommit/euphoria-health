import 'package:cupertino_ui/cupertino_ui.dart'
    show
        CupertinoColors,
        CupertinoIcons,
        CupertinoListSection,
        CupertinoListTile,
        CupertinoListTileChevron,
        CupertinoNavigationBar,
        CupertinoPageScaffold,
        CupertinoSearchTextField,
        CupertinoSwitch;
import 'package:material_ui/material_ui.dart';

import '../../../../data/services/locator.dart';
import '../../../../l10n/app_localizations.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

const _sizes = [
  (0.9, 'Small', 'ছোট', 'small'),
  (1.0, 'Medium', 'মাঝারি', 'medium'),
  (1.15, 'Large', 'বড়', 'large'),
  (1.3, 'Extra large', 'খুব বড়', 'extra_large')
];
const _langs = [('bn', 'বাংলা', 'Bengali'), ('en', 'English', 'English'), ('hi', 'हिंदी', 'Hindi')];

String _sizeLabel(BuildContext c) {
  for (final s in _sizes) {
    if ((s.$1 - appState.textScale).abs() < 0.01) return c.tr(s.$2, s.$3);
  }
  return c.tr('Medium', 'মাঝারি');
}

String _langLabel(BuildContext c) => _langs.firstWhere((l) => l.$1 == c.lang, orElse: () => _langs[1]).$2;

void _saveSettings({String? language, String? textSize, bool? appLock, required bool ios}) =>
    repos.platform.saveSettings(language: language, textSize: textSize, appLock: appLock, platform: ios ? 'ios' : 'android');

/// A06 Settings on Android (Material 3) and A07 Settings on iOS (Cupertino), one screen.
class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key, this.forceIos = false});
  final bool forceIos;

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late bool ios = widget.forceIos || appState.iosPreview;
  bool searching = false;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
      listenable: appState, builder: (context, _) => ios || Theme.of(context).platform == TargetPlatform.iOS ? _ios(context) : _android(context));

  Widget _previewSwitch() => Padding(
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
      child: SegmentedButton<bool>(
          segments: const [
            ButtonSegment(value: false, icon: Icon(Icons.android_rounded), label: Text('Android')),
            ButtonSegment(value: true, icon: Icon(Icons.phone_iphone_rounded), label: Text('iPhone'))
          ],
          selected: {
            ios
          },
          onSelectionChanged: (s) => setState(() {
                ios = s.first;
                appState.setIosPreview(ios);
              })));

  // ---------------------------------------------------------------- Android, Material 3
  Widget _android(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
        appBar: AppBar(
            backgroundColor: EhColors.mist,
            title: searching
                ? TextField(
                    autofocus: true, decoration: InputDecoration(hintText: context.tr('Search settings', 'সেটিংস খুঁজুন', 'सेटिंग्स खोजें'), isDense: true))
                : Text(t.settings, style: ehHeading(22)),
            actions: [
              IconButton(
                  tooltip: 'Search settings',
                  onPressed: () => setState(() => searching = !searching),
                  icon: Icon(searching ? Icons.close : Icons.search_rounded))
            ]),
        body: ListView(padding: const EdgeInsets.only(bottom: 24), children: [
          _previewSwitch(),
          _group(context, context.tr('Language and display', 'ভাষা ও দেখা', 'भाषा और डिस्प्ले'), [
            _tile(Icons.translate_rounded, EhColors.cobalt, t.language, _langLabel(context), () => _langSheet(context)),
            _tile(Icons.format_size_rounded, EhColors.violet, t.textSize, _sizeLabel(context), () => _sizeSheet(context))
          ]),
          _group(context, context.tr('Security and privacy', 'নিরাপত্তা ও গোপনীয়তা', 'सुरक्षा और गोपनीयता'), [
            SwitchListTile.adaptive(
                secondary: const IconTile(Icons.fingerprint_rounded, color: EhColors.teal, size: 40),
                title: Text(t.appLock, style: const TextStyle(fontWeight: FontWeight.w700)),
                subtitle: Text(context.tr('Fingerprint or PIN, after ${appLock.after.inMinutes} min away',
                    '${context.n(appLock.after.inMinutes)} মিনিট বাইরে থাকলে আঙুলের ছাপ বা পিন', 'फ़िंगरप्रिंट या पिन, ${appLock.after.inMinutes} मिनट बाद')),
                value: appState.appLock,
                onChanged: (v) {
                  appState.setAppLock(v);
                  _saveSettings(appLock: v, ios: false);
                }),
            _tile(Icons.verified_user_rounded, EhColors.pink, t.consent, context.tr('What you agreed to', 'আপনি কীসে রাজি', 'आपकी सहमति'),
                () => _consentSheet(context))
          ]),
          const Padding(padding: EdgeInsets.fromLTRB(16, 16, 16, 0), child: _OnDeviceCard())
        ]));
  }

  Widget _group(BuildContext context, String title, List<Widget> tiles) => Padding(
      padding: const EdgeInsets.fromLTRB(16, 18, 16, 0),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Padding(
            padding: const EdgeInsets.only(left: 4, bottom: 8),
            child: Text(title.toUpperCase(), style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 12.5, letterSpacing: 0.5, color: EhColors.text3))),
        Card(child: Column(children: tiles))
      ]));

  Widget _tile(IconData icon, Color color, String title, String value, VoidCallback onTap) => ListTile(
      minTileHeight: 64,
      leading: IconTile(icon, color: color, size: 40),
      title: Text(title, style: const TextStyle(fontWeight: FontWeight.w600, color: EhColors.midnight)),
      subtitle: Text(value),
      trailing: const Icon(Icons.chevron_right_rounded),
      onTap: onTap);

  // ---------------------------------------------------------------- iPhone, Cupertino
  Widget _ios(BuildContext context) {
    final t = AppLocalizations.of(context);
    return CupertinoPageScaffold(
        backgroundColor: const Color(0xFFF2F2F7),
        navigationBar: CupertinoNavigationBar(previousPageTitle: AppLocalizations.of(context).navMe, middle: Text(t.settings)),
        child: SafeArea(
            child: Material(
                color: Colors.transparent,
                child: ListView(children: [
                  _previewSwitch(),
                  const Padding(padding: EdgeInsets.fromLTRB(16, 12, 16, 0), child: CupertinoSearchTextField()),
                  CupertinoListSection.insetGrouped(
                      header: Text(context.tr('Language and display', 'ভাষা ও দেখা', 'भाषा और डिस्प्ले').toUpperCase()),
                      children: [
                        CupertinoListTile(
                            leading: _iosIcon(CupertinoIcons.globe, EhColors.cobalt),
                            title: Text(t.language),
                            additionalInfo: Text(_langLabel(context)),
                            trailing: const CupertinoListTileChevron(),
                            onTap: () => _langSheet(context)),
                        CupertinoListTile(
                            leading: _iosIcon(CupertinoIcons.textformat_size, EhColors.violet),
                            title: Text(t.textSize),
                            additionalInfo: Text(_sizeLabel(context)),
                            trailing: const CupertinoListTileChevron(),
                            onTap: () => _sizeSheet(context))
                      ]),
                  CupertinoListSection.insetGrouped(
                      header: Text(context.tr('Security and privacy', 'নিরাপত্তা ও গোপনীয়তা', 'सुरक्षा और गोपनीयता').toUpperCase()),
                      footer: Text(context.tr(
                          'App lock asks for Face ID or your passcode when the app opens, or after ${appLock.after.inMinutes} min away.',
                          'অ্যাপ খুললে বা ${context.n(appLock.after.inMinutes)} মিনিট বাইরে থাকলে Face ID বা পাসকোড চাইবে।',
                          'ऐप खुलने पर या ${appLock.after.inMinutes} मिनट बाद Face ID या पासकोड माँगेगा।')),
                      children: [
                        CupertinoListTile(
                            leading: _iosIcon(CupertinoIcons.lock_shield_fill, EhColors.teal),
                            title: Text(t.appLock),
                            trailing: CupertinoSwitch(
                                value: appState.appLock,
                                onChanged: (v) {
                                  appState.setAppLock(v);
                                  _saveSettings(appLock: v, ios: true);
                                })),
                        CupertinoListTile(
                            leading: _iosIcon(CupertinoIcons.checkmark_shield_fill, EhColors.pink),
                            title: Text(t.consent),
                            trailing: const CupertinoListTileChevron(),
                            onTap: () => _consentSheet(context))
                      ]),
                  const Padding(padding: EdgeInsets.fromLTRB(20, 8, 20, 24), child: _OnDeviceCard(iphone: true))
                ]))));
  }

  Widget _iosIcon(IconData icon, Color color) => Container(
      width: 30,
      height: 30,
      decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(7)),
      child: Icon(icon, color: CupertinoColors.white, size: 19));

  // ---------------------------------------------------------------- sheets
  Future<void> _langSheet(BuildContext context) => showEhSheet(
      context,
      Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            for (final l in _langs)
              Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: ListTile(
                      minTileHeight: 60,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(EhSpace.radius), side: const BorderSide(color: EhColors.line)),
                      title: Text(l.$2, style: ehHeading(19)),
                      subtitle: Text(l.$3),
                      trailing: context.lang == l.$1 ? const Icon(Icons.radio_button_checked_rounded, color: EhColors.cobalt) : null,
                      onTap: () {
                        appState.setLocale(l.$1);
                        _saveSettings(language: l.$1, ios: ios);
                        Navigator.pop(context);
                      }))
          ])));

  Future<void> _sizeSheet(BuildContext context) => showEhSheet(
      context,
      StatefulBuilder(
          builder: (context, set) => Padding(
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                Text('Aa অ आ', style: ehHeading(28 * appState.textScale)),
                const SizedBox(height: 12),
                Wrap(spacing: 8, runSpacing: 8, children: [
                  for (final s in _sizes)
                    ChoiceChip(
                        label: Text(context.tr(s.$2, s.$3)),
                        selected: (s.$1 - appState.textScale).abs() < 0.01,
                        onSelected: (_) {
                          appState.setTextScale(s.$1);
                          _saveSettings(textSize: s.$4, ios: ios);
                          set(() {});
                        })
                ])
              ]))));

  Future<void> _consentSheet(BuildContext context) => showEhSheet(
      context,
      Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(AppLocalizations.of(context).consent, style: ehHeading(22)),
            const SizedBox(height: 10),
            for (final c in [
              (Icons.science_rounded, EhColors.violet, context.tr('Lab reports explained', 'রিপোর্টের ব্যাখ্যা', 'रिपोर्ट की व्याख्या')),
              (Icons.phone_in_talk_rounded, EhColors.pink, context.tr('Aftercare calls', 'ছুটির পরে ফোন', 'छुट्टी के बाद कॉल')),
              (Icons.directions_run_rounded, EhColors.green, context.tr('Exercise camera on this phone', 'ব্যায়ামে ফোনের ক্যামেরা', 'व्यायाम कैमरा'))
            ])
              Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Row(children: [
                    IconTile(c.$1, color: c.$2, size: 36),
                    const SizedBox(width: 12),
                    Expanded(child: Text(c.$3, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15.5))),
                    StatusChip(context.tr('Active', 'চালু', 'चालू'), tone: Tone.good)
                  ])),
            const SizedBox(height: 6),
            Text(context.tr('To withdraw, ask the hospital desk or call [PHONE].', 'সম্মতি তুলতে হাসপাতালের ডেস্কে বলুন বা [PHONE]-এ ফোন করুন।',
                'सहमति वापस लेने के लिए [PHONE] पर कॉल करें।'))
          ])));
}

class _OnDeviceCard extends StatelessWidget {
  const _OnDeviceCard({this.iphone = false});
  final bool iphone;

  @override
  Widget build(BuildContext context) => Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: Colors.white, border: Border.all(color: EhColors.line), borderRadius: BorderRadius.circular(EhSpace.radius)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        LocalAIBadge(text: AppLocalizations.of(context).runsOnPhone),
        const SizedBox(height: 12),
        Row(children: [
          for (final i in [
            (Icons.document_scanner_rounded, context.tr('Scanning', 'স্ক্যান', 'स्कैन')),
            (Icons.record_voice_over_rounded, context.tr('Speech to text', 'কথা থেকে লেখা', 'बोली से लिखाई')),
            (Icons.accessibility_new_rounded, context.tr('Exercise camera', 'ব্যায়াম ক্যামেরা', 'व्यायाम कैमरा'))
          ])
            Expanded(
                child: Column(children: [
              Container(
                  width: 48,
                  height: 48,
                  decoration: BoxDecoration(color: EhColors.mist, border: Border.all(color: EhColors.line), shape: BoxShape.circle),
                  child: Icon(i.$1, color: EhColors.text2, size: 24)),
              const SizedBox(height: 6),
              Text(i.$2, textAlign: TextAlign.center, style: const TextStyle(color: EhColors.midnight, fontSize: 13, fontWeight: FontWeight.w600))
            ]))
        ]),
        const SizedBox(height: 12),
        Text(
            context.tr('Photos and voice stay on this ${iphone ? 'iPhone' : 'phone'} until you send them to the hospital server.',
                'ছবি আর কথা হাসপাতালে না পাঠানো পর্যন্ত এই ফোনেই থাকে।', 'फ़ोटो और आवाज़ भेजने तक इसी फ़ोन में रहते हैं।'),
            style: const TextStyle(color: EhColors.text2, fontSize: 14))
      ]));
}
