import 'dart:io';

import 'package:euphoria_health/data/repositories/physio_repository.dart';
import 'package:euphoria_health/data/services/api_client.dart';
import 'package:euphoria_health/data/services/memory_local_store.dart';
import 'package:euphoria_health/data/services/outbox.dart';
import 'package:euphoria_health/l10n/app_localizations.dart';
import 'package:euphoria_health/ui/core/theme/app_theme.dart';
import 'package:euphoria_health/ui/core/widgets/eh_widgets.dart';
import 'package:euphoria_health/ui/features/physio/views/physio_figure.dart';
import 'package:euphoria_health/ui/features/reports/views/reports_views.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

Future<void> pumpAt(WidgetTester tester, Widget child, {double width = 320, String lang = 'en', double textScale = 1}) async {
  tester.view.physicalSize = Size(width, 640);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MaterialApp(
    theme: buildEhTheme(),
    locale: Locale(lang),
    localizationsDelegates: AppLocalizations.localizationsDelegates,
    supportedLocales: AppLocalizations.supportedLocales,
    home: MediaQuery(
      data: MediaQueryData(size: Size(width, 640), textScaler: TextScaler.linear(textScale)),
      child: Scaffold(body: Padding(padding: const EdgeInsets.all(16), child: child)),
    ),
  ));
  await tester.pump();
}

void main() {
  group('range bar labels never collide', () {
    // Haemoglobin, as in the sample report: 12.0–15.5 g/dL.
    const low = 12.0, high = 15.5;
    final cases = {
      'at the low limit': 12.0,
      'at the high limit': 15.5,
      'below range': 9.8,
      'far below range': 2.0,
      'above range': 17.2,
      'far above range': 40.0,
      'just inside low': 12.1,
    };
    for (final lang in ['en', 'bn']) {
      for (final big in [false, true]) {
        for (final scale in [1.0, 1.3]) {
          for (final MapEntry(key: name, value: v) in cases.entries) {
            testWidgets('$name ($lang, ${big ? 'detail' : 'list'}, text ×$scale) at 320 wide', (tester) async {
              await pumpAt(tester, RangeBar(value: v, low: low, high: high, color: EhColors.critical, big: big), lang: lang, textScale: scale);
              final bar = tester.getRect(find.byType(RangeBar));
              final rects = <String, Rect>{
                'value': tester.getRect(find.byKey(RangeBar.valueKey)),
                'low': tester.getRect(find.byKey(RangeBar.lowKey)),
                if (find.byKey(RangeBar.highKey).evaluate().isNotEmpty) 'high': tester.getRect(find.byKey(RangeBar.highKey)),
              };
              expect(rects.length, 3, reason: 'both limits fit at 320 wide');
              final names = rects.keys.toList();
              for (var i = 0; i < names.length; i++) {
                final r = rects[names[i]]!;
                expect(r.left >= bar.left - 0.01 && r.right <= bar.right + 0.01, isTrue, reason: '${names[i]} $r inside $bar');
                for (var j = i + 1; j < names.length; j++) {
                  final o = rects[names[j]]!;
                  expect(r.overlaps(o), isFalse, reason: '${names[i]} $r overlaps ${names[j]} $o');
                }
              }
              expect(tester.takeException(), isNull);
            });
          }
        }
      }
    }
  });

  testWidgets('pain scale: severity bands, selected score repeated in words', (tester) async {
    int? pain;
    await pumpAt(tester, StatefulBuilder(builder: (context, set) => PainScale(value: pain, onChanged: (i) => set(() => pain = i))), width: 360);
    expect(painTone(0), Tone.good);
    expect(painTone(3), Tone.good);
    expect(painTone(4), Tone.watch);
    expect(painTone(6), Tone.watch);
    expect(painTone(7), Tone.critical);
    expect(painTone(10), Tone.critical);
    await tester.tap(find.byKey(PainScale.boxKey(8)));
    await tester.pumpAndSettle();
    expect(pain, 8);
    expect(find.text('Your answer: 8 · Severe'), findsOneWidget);
    await tester.tap(find.byKey(PainScale.boxKey(5)));
    await tester.pumpAndSettle();
    expect(find.text('Your answer: 5 · Moderate'), findsOneWidget);
  });

  test('GIF file name comes from the exercise name', () {
    expect(gifFileName('Seated knee bend'), 'seated-knee-bend.gif');
    expect(gifFileName('গোড়ালি'), 'exercise.gif');
  });

  group('sharing the GIF', () {
    final gif = Uint8List.fromList([0x47, 0x49, 0x46, 0x38, 0x39, 0x61, 1, 0, 1, 0, 0, 0, 0, 0x3b]);
    late List<MethodCall> shared;
    late Directory tmp;

    setUp(() {
      shared = [];
      tmp = Directory.systemTemp.createTempSync('eh_share');
      final m = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      m.setMockMethodCallHandler(const MethodChannel('dev.fluttercommunity.plus/share'), (c) async {
        shared.add(c);
        return 'dev.fluttercommunity.plus/share/unavailable';
      });
      m.setMockMethodCallHandler(const MethodChannel('plugins.flutter.io/path_provider'), (c) async => tmp.path);
    });
    tearDown(() {
      final m = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      m.setMockMethodCallHandler(const MethodChannel('dev.fluttercommunity.plus/share'), null);
      m.setMockMethodCallHandler(const MethodChannel('plugins.flutter.io/path_provider'), null);
      tmp.deleteSync(recursive: true);
    });

    PhysioRepository repoWith(MockClient client) {
      final api = ApiClient(baseUrl: 'https://api.example.test/api', client: client)..token = 't';
      return PhysioRepository(api, Outbox(api, MemoryLocalStore()));
    }

    testWidgets('shares the downloaded GIF file with the exercise name', (tester) async {
      final seen = <http.Request>[];
      final repo = repoWith(MockClient((r) async {
        seen.add(r);
        return http.Response.bytes(gif, 200, headers: {'content-type': 'image/gif'});
      }));
      final button = GlobalKey();
      await pumpAt(tester, SizedBox(key: button, width: 120, height: 48));
      final ctx = button.currentContext!;
      final ok = await tester.runAsync(() => shareGif(ctx, url: 'https://api.example.test/api/library/figures/knee_bend.gif', name: 'Seated knee bend', repo: repo));
      expect(ok, isTrue);
      expect(seen.single.headers['Authorization'], 'Bearer t');
      final args = shared.single.arguments as Map;
      final path = (args['paths'] as List).single as String;
      expect(path, endsWith('seated-knee-bend.gif'));
      expect(File(path).readAsBytesSync(), gif);
      expect(args['mimeTypes'], ['image/gif']);
      expect(args['text'], 'Seated knee bend');
    });

    testWidgets('falls back to the link when the GIF cannot be downloaded', (tester) async {
      final repo = repoWith(MockClient((r) async => http.Response('nope', 500)));
      final button = GlobalKey();
      await pumpAt(tester, SizedBox(key: button, width: 120, height: 48));
      final ctx = button.currentContext!;
      const url = 'https://api.example.test/api/library/figures/knee_bend.gif';
      final ok = await tester.runAsync(() => shareGif(ctx, url: url, name: 'Seated knee bend', repo: repo));
      expect(ok, isTrue);
      final args = shared.single.arguments as Map;
      expect(args.containsKey('paths'), isFalse);
      expect(args['text'], 'Seated knee bend\n$url');
    });

    test('the sign-in token is not sent to another host, and non-GIF answers are refused', () async {
      final seen = <http.Request>[];
      final repo = repoWith(MockClient((r) async {
        seen.add(r);
        return http.Response('<html>', 200);
      }));
      expect(await repo.gifBytes('https://cdn.other.test/x.gif'), isNull);
      expect(seen.single.headers.containsKey('Authorization'), isFalse);
    });
  });
}
