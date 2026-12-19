import 'dart:async';

/// One stretch of speech, in the shape of `POST /scribe/consultations/{id}/segments`.
class HeardSegment {
  const HeardSegment({required this.seq, required this.speaker, required this.language, required this.startMs, required this.endMs, required this.text});
  final int seq, startMs, endMs;
  final String speaker, language, text;

  Map<String, dynamic> toJson() => {'seq': seq, 'speaker': speaker, 'language': language, 'start_ms': startMs, 'end_ms': endMs, 'text': text};
}

/// Speech to text for Scribe. Android/iOS: the phone's own recogniser in
/// on-device mode (no audio leaves the phone; if the phone has no offline
/// model for the language, [start] fails rather than using a cloud service).
/// Web and tests: [SimulatedSpeech] replays sample lines.
abstract class SpeechCapture {
  /// Live caption while someone is speaking (partial words).
  Stream<String> get caption;

  /// Finished segments, numbered from 1.
  Stream<HeardSegment> get segments;

  /// Who is speaking now, 'doctor' or 'patient' (the doctor's toggle on A03).
  /// Each finished segment gets the speaker selected when it ends.
  abstract String speaker;

  /// Starts listening in 'bn', 'en' or 'hi'. Returns an error message, or null.
  Future<String?> start(String language);
  Future<void> pause();
  Future<void> resume();
  Future<void> stop();
}

/// Helper shared by implementations: numbering and timing of segments.
abstract class SpeechBase implements SpeechCapture {
  final captionCtrl = StreamController<String>.broadcast();
  final segmentCtrl = StreamController<HeardSegment>.broadcast();
  final clock = Stopwatch();
  int _seq = 0, _segStart = 0;
  String language = 'bn';
  @override
  String speaker = 'doctor';

  @override
  Stream<String> get caption => captionCtrl.stream;
  @override
  Stream<HeardSegment> get segments => segmentCtrl.stream;

  void emit(String text, {String? lang}) {
    final end = clock.elapsedMilliseconds;
    if (text.trim().isNotEmpty) {
      segmentCtrl.add(HeardSegment(seq: ++_seq, speaker: speaker, language: lang ?? language, startMs: _segStart, endMs: end, text: text.trim()));
    }
    _segStart = end;
  }
}

/// Plays the given sample lines, one every [every], as if heard.
class SimulatedSpeech extends SpeechBase {
  SimulatedSpeech(this.lines, {this.every = const Duration(seconds: 6)});

  /// (language, text); each gets the selected [speaker], as on the phone.
  final List<(String, String)> lines;
  final Duration every;
  Timer? _t;
  int _i = 0;

  void _play() {
    final (lang, text) = lines[_i++ % lines.length];
    captionCtrl.add(text);
    emit(text, lang: lang);
  }

  @override
  Future<String?> start(String language) async {
    this.language = language;
    clock.start();
    _play();
    await resume();
    return null;
  }

  @override
  Future<void> pause() async {
    _t?.cancel();
    clock.stop();
  }

  @override
  Future<void> resume() async {
    clock.start();
    _t?.cancel();
    _t = Timer.periodic(every, (_) => _play());
  }

  @override
  Future<void> stop() => pause();
}
