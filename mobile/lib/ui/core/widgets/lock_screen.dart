import 'package:material_ui/material_ui.dart';

import '../../../data/services/locator.dart';
import '../i18n.dart';
import '../theme/app_theme.dart';

/// Covers the app while [appLock] is locked; the button asks for the fingerprint, face or PIN again.
class LockScreen extends StatelessWidget {
  const LockScreen({super.key});

  @override
  Widget build(BuildContext context) => Material(
        color: EhColors.midnight,
        child: SafeArea(
          child: Center(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              const Icon(Icons.lock_rounded, color: EhColors.aqua, size: 72),
              const SizedBox(height: 16),
              Text(context.tr('Euphoria Health is locked', 'ইউফোরিয়া হেলথ লক করা আছে', 'यूफ़ोरिया हेल्थ लॉक है'), style: ehHeading(20, color: Colors.white)),
              const SizedBox(height: 24),
              FilledButton.icon(
                onPressed: appLock.unlock,
                icon: const Icon(Icons.fingerprint_rounded),
                label: Text(context.tr('Unlock', 'খুলুন', 'खोलें')),
              ),
            ]),
          ),
        ),
      );
}
