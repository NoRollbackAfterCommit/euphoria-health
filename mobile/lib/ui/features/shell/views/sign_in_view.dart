import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/services/locator.dart';
import '../../../../l10n/app_localizations.dart';
import '../../../core/i18n.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/eh_widgets.dart';

/// A03 Sign in with phone. Phone, then a six-digit code; the role is detected after sign-in.
class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key, this.phone});
  final String? phone;

  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  late final phone = TextEditingController(text: widget.phone ?? '');
  final code = TextEditingController();
  bool codeSent = false;
  bool busy = false;
  String? error;

  @override
  void dispose() {
    phone.dispose();
    code.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final p = phone.text.replaceAll(RegExp(r'\D'), '');
    if (p.length < 10) {
      setState(() => error = context.tr('Enter a 10-digit phone number.', '১০ সংখ্যার ফোন নম্বর লিখুন।', '10 अंकों का नंबर डालें।'));
      return;
    }
    setState(() {
      busy = true;
      error = null;
    });
    final err = await appState.requestCode(p);
    if (!mounted) return;
    setState(() {
      busy = false;
      error = err;
      codeSent = err == null;
    });
  }

  Future<void> _verify() async {
    setState(() {
      busy = true;
      error = null;
    });
    final err = await appState.verify(phone.text.replaceAll(RegExp(r'\D'), ''), code.text);
    if (!mounted) return;
    setState(() {
      busy = false;
      error = err;
    });
    if (err == null) context.go(appState.user!.isStaff ? '/staff/home' : '/family/home');
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
        backgroundColor: Colors.white,
        body: SafeArea(
            child: ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 24), children: [
          Row(children: [
            IconButton.filledTonal(
                tooltip: t.back, onPressed: () => context.canPop() ? context.pop() : context.go('/welcome'), icon: const Icon(Icons.arrow_back_rounded)),
            const Spacer(),
            const LangSwitch(light: false)
          ]),
          const SizedBox(height: 18),
          Center(
              child: Container(
                  width: 96,
                  height: 96,
                  decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      gradient: const LinearGradient(colors: [EhColors.cobalt, EhColors.violet]),
                      boxShadow: [BoxShadow(color: EhColors.cobalt.withValues(alpha: 0.35), blurRadius: 20, offset: const Offset(0, 8))]),
                  child: Icon(codeSent ? Icons.sms_rounded : Icons.phone_iphone_rounded, color: Colors.white, size: 48))),
          const SizedBox(height: 18),
          Text(t.signInPhone, textAlign: TextAlign.center, style: ehHeading(25)),
          const SizedBox(height: 4),
          Text(t.noPassword, textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodyMedium),
          const SizedBox(height: 22),
          Text(t.phoneNumber, style: const TextStyle(fontWeight: FontWeight.w700, color: EhColors.midnight)),
          const SizedBox(height: 6),
          TextField(
              controller: phone,
              keyboardType: TextInputType.phone,
              autofillHints: const [AutofillHints.telephoneNumber],
              style: const TextStyle(fontSize: 21, letterSpacing: 1.5, fontWeight: FontWeight.w600),
              decoration: InputDecoration(
                  prefixIcon: Container(
                      margin: const EdgeInsets.all(6),
                      padding: const EdgeInsets.symmetric(horizontal: 10),
                      alignment: Alignment.center,
                      width: 64,
                      decoration: BoxDecoration(color: EhColors.cobaltTint, borderRadius: BorderRadius.circular(10)),
                      child: const Text('+91', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700, color: EhColors.cobaltText))),
                  hintText: '90000 00007',
                  suffixIcon: codeSent ? const Icon(Icons.check_circle_rounded, color: EhColors.good) : null),
              onChanged: (_) => setState(() => codeSent = false)),
          if (codeSent) ...[
            const SizedBox(height: 10),
            StatusChip(context.tr('Code sent to this number', 'এই নম্বরে ৬ সংখ্যার কোড পাঠানো হয়েছে', 'इस नंबर पर कोड भेजा गया'),
                tone: Tone.good, icon: Icons.sms_rounded),
            const SizedBox(height: 18),
            Text(t.enterCode, style: const TextStyle(fontWeight: FontWeight.w700, color: EhColors.midnight)),
            const SizedBox(height: 8),
            CodeBoxes(controller: code, onCompleted: (_) => _verify()),
            const SizedBox(height: 4),
            Row(children: [
              Text(context.tr('Dev code', 'ডেভ কোড', 'डेव कोड'), style: const TextStyle(color: EhColors.text3)),
              const SizedBox(width: 6),
              Text(context.n('123456'), style: const TextStyle(fontWeight: FontWeight.w700, color: EhColors.text2)),
              const Spacer(),
              TextButton.icon(onPressed: busy ? null : _send, icon: const Icon(Icons.refresh_rounded), label: Text(t.resendCode))
            ])
          ],
          if (error != null) ...[const SizedBox(height: 10), StatusChip(error!, tone: Tone.critical, big: true)],
          const SizedBox(height: 20),
          FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(56)),
              onPressed: busy ? null : (codeSent ? (code.text.length == 6 ? _verify : null) : _send),
              child: busy
                  ? const SizedBox(width: 24, height: 24, child: CircularProgressIndicator(strokeWidth: 3, color: Colors.white))
                  : Text(codeSent ? t.signIn : t.sendCode)),
          const SizedBox(height: 18),
          Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(color: EhColors.mist, borderRadius: BorderRadius.circular(16)),
              child: Row(children: [
                const IconTile(Icons.auto_awesome_rounded, color: EhColors.violet, size: 40),
                const SizedBox(width: 12),
                Expanded(child: Text(t.roleDetected, style: const TextStyle(fontSize: 15, color: EhColors.midnight)))
              ]))
        ])));
  }
}

/// Six boxes over one hidden field, so paste and SMS autofill both work.
class CodeBoxes extends StatefulWidget {
  const CodeBoxes({super.key, required this.controller, this.onCompleted});
  final TextEditingController controller;
  final ValueChanged<String>? onCompleted;

  @override
  State<CodeBoxes> createState() => _CodeBoxesState();
}

class _CodeBoxesState extends State<CodeBoxes> {
  final focus = FocusNode();

  @override
  void dispose() {
    focus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final text = widget.controller.text;
    return GestureDetector(
        onTap: focus.requestFocus,
        child: Stack(children: [
          Row(children: [
            for (var i = 0; i < 6; i++)
              Expanded(
                  child: AnimatedContainer(
                      duration: const Duration(milliseconds: 150),
                      height: 60,
                      margin: EdgeInsets.only(right: i == 5 ? 0 : 8),
                      alignment: Alignment.center,
                      decoration: BoxDecoration(
                          color: i < text.length ? EhColors.cobaltTint : Colors.white,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(
                              color: i == text.length && focus.hasFocus ? EhColors.cobalt : EhColors.lineStrong, width: i == text.length ? 2.2 : 1.4)),
                      child: Text(i < text.length ? context.n(text[i]) : '', style: ehHeading(26, weight: FontWeight.w700))))
          ]),
          Positioned.fill(
              child: Opacity(
                  opacity: 0.01,
                  child: TextField(
                      controller: widget.controller,
                      focusNode: focus,
                      autofocus: true,
                      keyboardType: TextInputType.number,
                      maxLength: 6,
                      autofillHints: const [AutofillHints.oneTimeCode],
                      decoration: const InputDecoration(counterText: '', border: InputBorder.none, filled: false),
                      onChanged: (v) {
                        setState(() {});
                        if (v.length == 6) widget.onCompleted?.call(v);
                      })))
        ]));
  }
}
