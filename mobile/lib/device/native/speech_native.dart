import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';

import '../speech.dart';

/// The phone's speech recogniser in on-device mode. The recogniser stops after
/// a pause, so it is restarted until [stop]; each final result is one segment.
/// It cannot tell speakers apart: each segment gets the speaker the doctor
/// selected on the toggle ([SpeechCapture.speaker]).
class OnDeviceSpeech extends SpeechBase {
  final _stt = SpeechToText();
  bool _on = false;

  static const _locales = {'bn': 'bn_IN', 'en': 'en_IN', 'hi': 'hi_IN'};

  @override
  Future<String?> start(String language) async {
    this.language = language;
    final ready = await _stt.initialize(
      onStatus: (s) {
        if (_on && (s == SpeechToText.doneStatus || s == SpeechToText.notListeningStatus)) _listen();
      },
      onError: (e) {
        if (_on && !e.permanent) _listen();
      },
    );
    if (!ready) return 'Speech recognition is not available on this phone, or the microphone was not allowed.';
    clock.start();
    _on = true;
    await _listen();
    return null;
  }

  Future<void> _listen() async {
    if (!_on || _stt.isListening) return;
    try {
      await _stt.listen(
        onResult: _result,
        listenOptions: SpeechListenOptions(
          localeId: _locales[language],
          onDevice: true, // never fall back to a cloud recogniser
          partialResults: true,
          listenMode: ListenMode.dictation,
          pauseFor: const Duration(seconds: 4),
          listenFor: const Duration(minutes: 5),
        ),
      );
    } catch (_) {/* retried on the next status change */}
  }

  void _result(SpeechRecognitionResult r) {
    captionCtrl.add(r.recognizedWords);
    if (r.finalResult) emit(r.recognizedWords);
  }

  @override
  Future<void> pause() async {
    _on = false;
    clock.stop();
    await _stt.stop();
  }

  @override
  Future<void> resume() async {
    _on = true;
    clock.start();
    await _listen();
  }

  @override
  Future<void> stop() => pause();
}
