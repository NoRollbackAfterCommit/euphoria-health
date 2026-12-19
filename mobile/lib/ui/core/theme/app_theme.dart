import 'package:cupertino_ui/cupertino_ui.dart' show CupertinoPageTransitionsBuilder;
import 'package:material_ui/material_ui.dart';

/// Design tokens from the Euphoria Health design pack, made more colourful
/// at the client's request: every module has a signature colour.
abstract final class EhColors {
  static const midnight = Color(0xFF0E1633);
  static const cobalt = Color(0xFF2545F5);
  static const cobaltText = Color(0xFF1B34C4);
  static const cobaltTint = Color(0xFFE9EDFF);
  static const aqua = Color(0xFF19C2D8);
  static const mist = Color(0xFFF3F5FA);
  static const line = Color(0xFFE1E6F0);
  static const lineStrong = Color(0xFFC9D1E3);
  static const text2 = Color(0xFF4A5578);
  static const text3 = Color(0xFF5B6585);
  static const critical = Color(0xFFC62839);
  static const criticalTint = Color(0xFFFDE9EC);
  static const watch = Color(0xFF8F5400);
  static const watchTint = Color(0xFFFFF1D0);
  static const good = Color(0xFF0C7A4D);
  static const goodTint = Color(0xFFE2F5EA);

  static const violet = Color(0xFF8B5CF6);
  static const amber = Color(0xFFF59E0B);
  static const pink = Color(0xFFEC4899);
  static const teal = Color(0xFF14B8A6);
  static const rose = Color(0xFFF43F5E);
  static const green = Color(0xFF22C55E);
  static const sky = Color(0xFF0EA5E9);
}

/// The eight areas of the suite, each with its colour, icon and short name.
enum EhModule {
  platform(EhColors.cobalt, Color(0xFF5B2EE8), Icons.hub_rounded, 'Euphoria', 'ইউফোরিয়া', 'यूफोरिया'),
  reports(EhColors.violet, Color(0xFF6D28D9), Icons.science_rounded, 'Lab Reports', 'ল্যাব রিপোর্ট', 'लैब रिपोर्ट'),
  claims(EhColors.amber, Color(0xFFEA580C), Icons.receipt_long_rounded, 'Claims', 'ক্লেম', 'क्लेम'),
  aftercare(EhColors.pink, Color(0xFFBE185D), Icons.favorite_rounded, 'Aftercare', 'ছুটির পরে যত্ন', 'छुट्टी के बाद देखभाल'),
  scribe(EhColors.teal, Color(0xFF0F766E), Icons.mic_rounded, 'Scribe', 'স্ক্রাইব', 'स्क्राइब'),
  infection(EhColors.rose, Color(0xFFBE123C), Icons.coronavirus_rounded, 'Infection Watch', 'সংক্রমণ নজর', 'संक्रमण निगरानी'),
  physio(EhColors.green, Color(0xFF15803D), Icons.directions_run_rounded, 'Physio', 'ফিজিও', 'फिज़ियो'),
  eldercare(EhColors.sky, Color(0xFF0369A1), Icons.elderly_rounded, 'Elder Care', 'বাড়ির খবর', 'बुज़ुर्ग देखभाल');

  const EhModule(this.color, this.deep, this.icon, this.en, this.bn, this.hi);
  final Color color;
  final Color deep;
  final IconData icon;
  final String en, bn, hi;

  Color get tint => Color.alphaBlend(color.withValues(alpha: 0.12), Colors.white);
  LinearGradient get gradient => LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [deep, color, Color.lerp(color, Colors.white, 0.18)!],
      );
}

TextStyle ehHeading(double size, {Color color = EhColors.midnight, FontWeight weight = FontWeight.w600}) => TextStyle(
      fontFamily: 'Anek Latin',
      fontFamilyFallback: const ['Anek Bangla', 'Hind Siliguri', 'Hind'],
      fontSize: size,
      height: 1.2,
      fontWeight: weight,
      color: color,
    );

ThemeData buildEhTheme() {
  final scheme = ColorScheme.fromSeed(seedColor: EhColors.cobalt).copyWith(
    primary: EhColors.cobalt,
    onPrimary: Colors.white,
    secondary: EhColors.midnight,
    surface: Colors.white,
    onSurface: EhColors.midnight,
    error: EhColors.critical,
    outline: EhColors.lineStrong,
    outlineVariant: EhColors.line,
  );
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: EhColors.mist,
    fontFamily: 'Hind Siliguri',
    fontFamilyFallback: const ['Hind', 'Anek Latin'],
    textTheme: TextTheme(
      headlineLarge: ehHeading(34),
      headlineMedium: ehHeading(28),
      headlineSmall: ehHeading(24),
      titleLarge: ehHeading(20),
      titleMedium: ehHeading(17),
      bodyLarge: const TextStyle(fontSize: 16, height: 1.45, color: EhColors.midnight),
      bodyMedium: const TextStyle(fontSize: 15, height: 1.45, color: EhColors.text2),
      bodySmall: const TextStyle(fontSize: 13, height: 1.4, color: EhColors.text3),
      labelLarge: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
      labelMedium: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(64, 52),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600, fontFamily: 'Hind Siliguri'),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(64, 52),
        side: const BorderSide(color: EhColors.lineStrong, width: 1.5),
        foregroundColor: EhColors.midnight,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600, fontFamily: 'Hind Siliguri'),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(minimumSize: const Size(44, 44), textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600)),
    ),
    cardTheme: CardThemeData(
      color: Colors.white,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20), side: const BorderSide(color: EhColors.line)),
    ),
    chipTheme: ChipThemeData(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(999)),
      labelStyle: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: EhColors.midnight),
      side: const BorderSide(color: EhColors.line),
    ),
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: Colors.white,
      showDragHandle: true,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
    ),
    navigationBarTheme: NavigationBarThemeData(
      height: 68,
      backgroundColor: Colors.white,
      indicatorColor: EhColors.cobaltTint,
      labelTextStyle: WidgetStateProperty.all(const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: EhColors.midnight)),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: EhColors.lineStrong)),
      enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: EhColors.lineStrong)),
    ),
    pageTransitionsTheme: const PageTransitionsTheme(builders: {
      TargetPlatform.android: PredictiveBackPageTransitionsBuilder(),
      TargetPlatform.iOS: CupertinoPageTransitionsBuilder(),
    }),
  );
}
