import 'package:cupertino_ui/cupertino_ui.dart' show CupertinoPageTransitionsBuilder;
import 'package:material_ui/material_ui.dart';

/// Design tokens for Euphoria Health.
///
/// A calm clinical look: neutral surfaces, one deep navy for text and headers,
/// one cobalt for primary actions. Module colours are muted and used only as
/// small accents (icon tint, thin indicator). Status colours are used only for
/// status and pass WCAG AA on white and on their own tint.
abstract final class EhColors {
  static const midnight = Color(0xFF0E1633);
  static const cobalt = Color(0xFF2545F5);
  static const cobaltText = Color(0xFF1B34C4);
  static const cobaltTint = Color(0xFFEEF1FE);
  static const aqua = Color(0xFF0E7490);
  static const mist = Color(0xFFF5F6F8);
  static const surface2 = Color(0xFFF9FAFB);
  static const line = Color(0xFFE3E6EC);
  static const lineStrong = Color(0xFFC9CED8);
  static const text2 = Color(0xFF4A5470);
  static const text3 = Color(0xFF5E677F);
  static const critical = Color(0xFFB42335);
  static const criticalTint = Color(0xFFFCEEEF);
  static const watch = Color(0xFF8A5300);
  static const watchTint = Color(0xFFFDF4E3);
  static const good = Color(0xFF0B7046);
  static const goodTint = Color(0xFFE8F4EE);

  // Muted module accents (each ≥ 4.5:1 on white).
  static const violet = Color(0xFF5847B0);
  static const amber = Color(0xFF8F5A00);
  static const pink = Color(0xFF9E3A63);
  static const teal = Color(0xFF0F6F68);
  static const rose = Color(0xFFA63A4B);
  static const green = Color(0xFF2B7A4B);
  static const sky = Color(0xFF1D679E);
}

/// Spacing scale (8pt grid) and corner radii.
abstract final class EhSpace {
  static const xs = 4.0, s = 8.0, m = 16.0, l = 24.0, xl = 32.0;
  static const radius = 12.0, radiusSmall = 8.0;
}

/// The eight areas of the suite, each with its accent colour, icon and short name.
enum EhModule {
  platform(EhColors.cobalt, EhColors.cobaltText, Icons.hub_rounded, 'Euphoria', 'ইউফোরিয়া', 'यूफोरिया'),
  reports(EhColors.violet, Color(0xFF473994), Icons.science_rounded, 'Lab Reports', 'ল্যাব রিপোর্ট', 'लैब रिपोर्ट'),
  claims(EhColors.amber, Color(0xFF734800), Icons.receipt_long_rounded, 'Claims', 'ক্লেম', 'क्लेम'),
  aftercare(EhColors.pink, Color(0xFF7F2E4F), Icons.favorite_rounded, 'Aftercare', 'ছুটির পরে যত্ন', 'छुट्टी के बाद देखभाल'),
  scribe(EhColors.teal, Color(0xFF0B5753), Icons.mic_rounded, 'Scribe', 'স্ক্রাইব', 'स्क्राइब'),
  infection(EhColors.rose, Color(0xFF842E3C), Icons.coronavirus_rounded, 'Infection Watch', 'সংক্রমণ নজর', 'संक्रमण निगरानी'),
  physio(EhColors.green, Color(0xFF22613C), Icons.directions_run_rounded, 'Physio', 'ফিজিও', 'फिज़ियो'),
  eldercare(EhColors.sky, Color(0xFF17537F), Icons.elderly_rounded, 'Elder Care', 'বাড়ির খবর', 'बुज़ुर्ग देखभाल');

  const EhModule(this.color, this.deep, this.icon, this.en, this.bn, this.hi);

  /// Accent for icons and thin indicators.
  final Color color;

  /// Darker accent for text on [tint].
  final Color deep;
  final IconData icon;
  final String en, bn, hi;

  /// Very light wash of the accent, for icon backgrounds only.
  Color get tint => Color.alphaBlend(color.withValues(alpha: 0.08), Colors.white);
}

TextStyle ehHeading(double size, {Color color = EhColors.midnight, FontWeight weight = FontWeight.w600}) => TextStyle(
      fontFamily: 'Anek Latin',
      fontFamilyFallback: const ['Anek Bangla', 'Hind Siliguri', 'Hind'],
      fontSize: size,
      height: 1.25,
      letterSpacing: size >= 22 ? -0.2 : 0,
      fontWeight: weight,
      color: color,
    );

const _bodyFont = 'Hind Siliguri';
const _radius = BorderRadius.all(Radius.circular(EhSpace.radius));
const _radiusSmall = BorderRadius.all(Radius.circular(EhSpace.radiusSmall));

ThemeData buildEhTheme() {
  final scheme = ColorScheme.fromSeed(seedColor: EhColors.cobalt).copyWith(
    primary: EhColors.cobalt,
    onPrimary: Colors.white,
    primaryContainer: EhColors.cobaltTint,
    onPrimaryContainer: EhColors.cobaltText,
    secondary: EhColors.midnight,
    onSecondary: Colors.white,
    secondaryContainer: EhColors.cobaltTint,
    onSecondaryContainer: EhColors.midnight,
    surface: Colors.white,
    onSurface: EhColors.midnight,
    onSurfaceVariant: EhColors.text2,
    surfaceContainerLowest: Colors.white,
    surfaceContainerLow: EhColors.surface2,
    surfaceContainer: EhColors.mist,
    surfaceContainerHigh: EhColors.mist,
    surfaceContainerHighest: const Color(0xFFEDEFF3),
    surfaceTint: Colors.transparent,
    error: EhColors.critical,
    outline: EhColors.lineStrong,
    outlineVariant: EhColors.line,
  );
  const buttonText = TextStyle(fontSize: 16, fontWeight: FontWeight.w600, fontFamily: _bodyFont, letterSpacing: 0.1);
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: EhColors.mist,
    fontFamily: _bodyFont,
    fontFamilyFallback: const ['Hind', 'Anek Latin'],
    dividerColor: EhColors.line,
    dividerTheme: const DividerThemeData(color: EhColors.line, thickness: 1, space: 1),
    textTheme: TextTheme(
      headlineLarge: ehHeading(32),
      headlineMedium: ehHeading(26),
      headlineSmall: ehHeading(23),
      titleLarge: ehHeading(20),
      titleMedium: ehHeading(17),
      titleSmall: ehHeading(15),
      bodyLarge: const TextStyle(fontSize: 16, height: 1.45, color: EhColors.midnight),
      bodyMedium: const TextStyle(fontSize: 15, height: 1.45, color: EhColors.text2),
      bodySmall: const TextStyle(fontSize: 13, height: 1.4, color: EhColors.text3),
      labelLarge: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
      labelMedium: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: EhColors.text2),
      labelSmall: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: EhColors.text3, letterSpacing: 0.3),
    ),
    iconTheme: const IconThemeData(color: EhColors.text2),
    appBarTheme: AppBarTheme(
      backgroundColor: Colors.white,
      foregroundColor: EhColors.midnight,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      titleTextStyle: ehHeading(19),
      shape: const Border(bottom: BorderSide(color: EhColors.line)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(64, 52),
        elevation: 0,
        shape: const RoundedRectangleBorder(borderRadius: _radius),
        textStyle: buttonText,
        disabledBackgroundColor: const Color(0xFFE6E8EE),
        disabledForegroundColor: EhColors.text3,
      ),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        minimumSize: const Size(64, 52),
        elevation: 0,
        shape: const RoundedRectangleBorder(borderRadius: _radius),
        textStyle: buttonText,
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(64, 52),
        side: const BorderSide(color: EhColors.lineStrong),
        foregroundColor: EhColors.midnight,
        shape: const RoundedRectangleBorder(borderRadius: _radius),
        textStyle: buttonText,
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        minimumSize: const Size(44, 44),
        foregroundColor: EhColors.cobaltText,
        shape: const RoundedRectangleBorder(borderRadius: _radiusSmall),
        textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600, fontFamily: _bodyFont),
      ),
    ),
    iconButtonTheme: IconButtonThemeData(style: IconButton.styleFrom(minimumSize: const Size(44, 44), foregroundColor: EhColors.midnight)),
    cardTheme: const CardThemeData(
      color: Colors.white,
      elevation: 0,
      margin: EdgeInsets.zero,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(borderRadius: _radius, side: BorderSide(color: EhColors.line)),
    ),
    chipTheme: const ChipThemeData(
      backgroundColor: Colors.white,
      selectedColor: EhColors.cobaltTint,
      shape: RoundedRectangleBorder(borderRadius: _radiusSmall),
      labelStyle: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: EhColors.midnight),
      side: BorderSide(color: EhColors.line),
    ),
    listTileTheme: const ListTileThemeData(
      iconColor: EhColors.text2,
      minVerticalPadding: 12,
      titleTextStyle: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: EhColors.midnight, fontFamily: _bodyFont),
      subtitleTextStyle: TextStyle(fontSize: 14, color: EhColors.text2, fontFamily: _bodyFont),
    ),
    switchTheme: SwitchThemeData(
      thumbColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? Colors.white : EhColors.text3),
      trackColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? EhColors.cobalt : const Color(0xFFE6E8EE)),
      trackOutlineColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? EhColors.cobalt : EhColors.lineStrong),
    ),
    progressIndicatorTheme: const ProgressIndicatorThemeData(color: EhColors.cobalt, linearTrackColor: Color(0xFFE6E8EE)),
    snackBarTheme: const SnackBarThemeData(
      backgroundColor: EhColors.midnight,
      contentTextStyle: TextStyle(color: Colors.white, fontSize: 15, fontFamily: _bodyFont),
      behavior: SnackBarBehavior.floating,
      shape: RoundedRectangleBorder(borderRadius: _radiusSmall),
    ),
    dialogTheme: const DialogThemeData(
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.all(Radius.circular(16))),
    ),
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      showDragHandle: true,
      dragHandleColor: EhColors.lineStrong,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(16))),
    ),
    navigationBarTheme: NavigationBarThemeData(
      height: 68,
      elevation: 0,
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      indicatorColor: EhColors.cobaltTint,
      indicatorShape: const RoundedRectangleBorder(borderRadius: _radiusSmall),
      iconTheme: WidgetStateProperty.resolveWith(
          (s) => IconThemeData(color: s.contains(WidgetState.selected) ? EhColors.cobaltText : EhColors.text3, size: 24)),
      labelTextStyle: WidgetStateProperty.resolveWith((s) => TextStyle(
          fontSize: 12.5,
          fontFamily: _bodyFont,
          fontWeight: s.contains(WidgetState.selected) ? FontWeight.w700 : FontWeight.w500,
          color: s.contains(WidgetState.selected) ? EhColors.midnight : EhColors.text3)),
    ),
    inputDecorationTheme: const InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      contentPadding: EdgeInsets.symmetric(horizontal: 16, vertical: 16),
      hintStyle: TextStyle(color: Color(0xFF8A92A6)),
      border: OutlineInputBorder(borderRadius: _radius, borderSide: BorderSide(color: EhColors.lineStrong)),
      enabledBorder: OutlineInputBorder(borderRadius: _radius, borderSide: BorderSide(color: EhColors.lineStrong)),
      focusedBorder: OutlineInputBorder(borderRadius: _radius, borderSide: BorderSide(color: EhColors.cobalt, width: 2)),
      errorBorder: OutlineInputBorder(borderRadius: _radius, borderSide: BorderSide(color: EhColors.critical)),
    ),
    pageTransitionsTheme: const PageTransitionsTheme(builders: {
      TargetPlatform.android: PredictiveBackPageTransitionsBuilder(),
      TargetPlatform.iOS: CupertinoPageTransitionsBuilder(),
    }),
  );
}
