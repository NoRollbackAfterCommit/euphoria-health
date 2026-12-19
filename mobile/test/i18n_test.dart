import 'package:euphoria_health/ui/core/i18n.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers.dart';

void main() {
  testWidgets('tr picks the language and n uses Bengali digits', (tester) async {
    late String bn, digits, hiFallback;
    await pumpScreen(
      tester,
      Builder(builder: (context) {
        bn = context.tr('Hello', 'নমস্কার');
        digits = context.n('10:42');
        hiFallback = const L('Only English', 'শুধু বাংলা').of(context);
        return const SizedBox();
      }),
      lang: 'bn',
    );
    expect(bn, 'নমস্কার');
    expect(digits, '১০:৪২');
    expect(hiFallback, 'শুধু বাংলা');
  });

  testWidgets('Hindi falls back to English when no Hindi text is given', (tester) async {
    late String s;
    await pumpScreen(tester, Builder(builder: (context) {
      s = context.tr('Hello', 'নমস্কার');
      return const SizedBox();
    }), lang: 'hi');
    expect(s, 'Hello');
  });
}
