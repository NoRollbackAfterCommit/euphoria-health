import 'package:material_ui/material_ui.dart';

/// A short piece of text in English, Bengali and (optionally) Hindi.
/// Used for screen content and demo data; core UI words live in the ARB files.
class L {
  const L(this.en, this.bn, [this.hi]);
  final String en, bn;
  final String? hi;
  String of(BuildContext context) => context.tr(en, bn, hi);
}

const _bnDigits = ['০', '১', '২', '৩', '৪', '৫', '৬', '৭', '৮', '৯'];

extension Tr on BuildContext {
  String get lang => Localizations.localeOf(this).languageCode;
  bool get isBn => lang == 'bn';
  bool get isHi => lang == 'hi';

  /// Pick the text for the current language. Hindi falls back to English.
  String tr(String en, String bn, [String? hi]) => switch (lang) {
        'bn' => bn,
        'hi' => hi ?? en,
        _ => en,
      };

  /// Numbers in Bengali digits when the app is in Bengali.
  String n(Object value) {
    final s = '$value';
    if (!isBn) return s;
    return s.replaceAllMapped(RegExp(r'[0-9]'), (m) => _bnDigits[int.parse(m[0]!)]);
  }

  /// Text from the API or demo data: a String, an [L], or a {en, bn, hi} map.
  String txt(Object? v) {
    if (v == null) return '';
    if (v is L) return v.of(this);
    if (v is Map) return tr('${v['en'] ?? v['bn'] ?? ''}', '${v['bn'] ?? v['en'] ?? ''}', v['hi'] as String?);
    return '$v';
  }
}

const _mEn = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const _mBn = ['জানুয়ারি', 'ফেব্রুয়ারি', 'মার্চ', 'এপ্রিল', 'মে', 'জুন', 'জুলাই', 'আগস্ট', 'সেপ্টেম্বর', 'অক্টোবর', 'নভেম্বর', 'ডিসেম্বর'];
const _mHi = ['जन', 'फ़र', 'मार्च', 'अप्रै', 'मई', 'जून', 'जुला', 'अग', 'सितं', 'अक्टू', 'नवं', 'दिसं'];

extension DateTr on BuildContext {
  /// "19 Dec 2026" / "১৯ ডিসেম্বর ২০২৬" from an ISO date (or any text as given).
  String date(Object? v, {bool year = true}) {
    if (v is L || v is Map) return txt(v);
    final d = DateTime.tryParse('$v');
    if (d == null) return txt(v);
    final m = switch (lang) { 'bn' => _mBn, 'hi' => _mHi, _ => _mEn }[d.month - 1];
    return n(year ? '${d.day} $m ${d.year}' : '${d.day} $m');
  }
}
