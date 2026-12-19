"""Voice stack: speech to text and text to speech, both local.

EH_STT_BACKEND=stub     no segments (the phone's own transcript segments are used, as today)
EH_STT_BACKEND=whisper  faster-whisper-server / speaches, OpenAI-compatible POST /v1/audio/transcriptions (EH_WHISPER_URL)
EH_TTS_BACKEND=stub     a short silent WAV
EH_TTS_BACKEND=http     an AI4Bharat Indic-TTS style server (EH_TTS_URL): POST {input:[{source}], config:{language, gender}};
                        answers audio bytes, or JSON {audio:[{audioContent: base64}]}
"""
import base64
import io
import wave

from pydantic import BaseModel

from ..config import settings
from .engine import Backend, Ctx, Engine, Result, http

LANG = {"english": "en", "bengali": "bn", "bangla": "bn", "hindi": "hi"}


class Segment(BaseModel):
    start_ms: int
    end_ms: int
    text: str
    language: str | None = None


class Transcript(BaseModel):
    language: str | None = None
    segments: list[Segment] = []


def _lang(x: str | None) -> str | None:
    x = (x or "").strip().lower()
    return LANG.get(x, x[:2] or None)


def _whisper(audio: bytes, lang: str | None, filename: str) -> Transcript:
    data = {"model": settings.whisper_model, "response_format": "verbose_json", **({"language": lang} if lang else {})}
    out = http("POST", f"{settings.whisper_url}/v1/audio/transcriptions", data=data, files={"file": (filename, audio)}).json()
    language = _lang(out.get("language")) or lang
    segs = [Segment(start_ms=int(s["start"] * 1000), end_ms=int(s["end"] * 1000), text=s["text"].strip(), language=language)
            for s in out.get("segments") or [] if s["text"].strip()]
    if not segs and out.get("text", "").strip():
        segs = [Segment(start_ms=0, end_ms=0, text=out["text"].strip(), language=language)]
    return Transcript(language=language, segments=segs)


def _tts(text: str, lang: str) -> bytes:
    r = http("POST", settings.tts_url, json={"input": [{"source": text}],
                                              "config": {"language": {"sourceLanguage": lang}, "gender": settings.tts_gender}})
    if r.headers.get("content-type", "").startswith("audio/"):
        return r.content
    return base64.b64decode(r.json()["audio"][0]["audioContent"])


def silence(ms: int = 300, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\0\0" * (rate * ms // 1000))
    return buf.getvalue()


stt = Engine("speech_to_text", "stt_backend", {
    "whisper": Backend(_whisper, url=lambda: f"{settings.whisper_url}/v1/models", model=lambda: settings.whisper_model)})
tts = Engine("text_to_speech", "tts_backend", {
    "http": Backend(_tts, url=lambda: settings.tts_url.rsplit("/", 1)[0] + "/", model=lambda: "Indic TTS")})


def transcribe(audio: bytes, lang: str | None = None, filename: str = "audio.wav", *, ctx: Ctx | None = None) -> Result[Transcript]:
    return stt.run(audio, lang, filename, stub=lambda: Transcript(language=lang), ctx=ctx)


def synthesize(text: str, lang: str, *, ctx: Ctx | None = None) -> Result[bytes]:
    return tts.run(text, lang, stub=silence, ctx=ctx)
