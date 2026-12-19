# Local AI engines

All AI runs on the hospital's own machines. Code lives in `backend/app/ai/`:

| Engine (`core.ai_engine.key`) | Module | Functions | Backends (`EH_*`) |
|---|---|---|---|
| `note_model` | `gateway.py` | `generate`, `draft`, `generate_json` | `EH_AI_BACKEND` = `stub` \| `ollama` |
| `document_reader` | `documents.py` | `read_document`, `save_reading` | `EH_DOC_BACKEND` = `stub` \| `ollama_vision` \| `paddleocr` |
| `speech_to_text` | `speech.py` | `transcribe` | `EH_STT_BACKEND` = `stub` \| `whisper` |
| `text_to_speech` | `speech.py` | `synthesize` | `EH_TTS_BACKEND` = `stub` \| `http` |

One pattern for all (`engine.py`): an `Engine` picks its backend from settings, calls it through the one HTTP helper
(`http()`: retries connection errors and 5xx, never uses a proxy), validates the answer, and on any failure returns the
**stub** output instead. So tests and demos run with no model, and screens keep working when a model server is down.
Pass `ctx=Ctx(db, org, module, subject_table, subject_id)` and the call is recorded in `core.ai_job`
(`done`, or `failed` with the error when it fell back); a real backend also sets `core.ai_engine.status` to `ready` / `down`.
`GET /api/health` returns `engines` with each engine's backend, model, reachability and last error.

## Where engines are used

| Screen / endpoint | Engine | Stub behaviour (unchanged sample output) |
|---|---|---|
| Lab Reports upload `POST /api/reports/upload` | document reader → `core.extraction`, `core.extracted_field`, `reports.result` (status `needs_check`) | no fields; report stays `reading` |
| Lab Reports staff summary `POST /api/reports/{id}/explanation/draft-note` | note model | `[Local AI draft] …` |
| Lab Reports approve explanation | text to speech → `GET /api/reports/app/voice/{explanation_id}` (WAV in `EH_MEDIA_DIR`) | keeps `sample://voice/…` |
| Aftercare automated calls | text to speech for questions without a recorded file (`/api/aftercare/telephony/audio/<hash>.wav`); speech to text for spoken replies | text prompt; spoken reply → unclear task |
| Claims upload `POST /api/claims/{id}/documents/{cd}/upload` | document reader (fields + quality; `unreadable` marks the line) | quality ok, no fields |
| Claims phone capture `POST /api/claims/app/capture` | document reader quality check after the size check | passes |
| Claims payer-query reply `POST /api/claims/queries/{id}/draft` | note model `draft()` | the filled approved template |
| Scribe audio chunk `POST /api/scribe/consultations/{id}/audio` (multipart `file`, `speaker`, `language`) | speech to text → transcript segments | adds nothing (phone segments are used) |
| Scribe speakers (on stop, before the draft) | note model `generate_json()`: segments still `other` get `{seq, speaker: doctor\|patient}`, stored in `transcript_segment.speaker` | questions and examination / plan phrases → doctor, the rest → patient |
| Scribe note draft (on stop) | note model `generate_json()`: one call, lines `{seq, section, text}`; lines without a source segment are dropped | each segment's words under a rule-picked section |
| Scribe patient summary | note model `draft()` | "What we discussed: …" |

Approved patient wording in Lab Reports explanations is never rewritten by a model; only voiced.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `EH_AI_TIMEOUT_SECONDS` | `120` | per request |
| `EH_AI_RETRIES` | `1` | extra attempts on connection error / 5xx |
| `EH_OLLAMA_URL`, `EH_OLLAMA_MODEL` | `http://localhost:11434`, `gemma3:4b` | note model |
| `EH_DOC_MODEL` | `gemma3:4b` | Ollama multimodal model for `ollama_vision` (images only; PDFs fall back) |
| `EH_PADDLEOCR_URL` | `http://localhost:8080` | PaddleX OCR pipeline server (`POST /ocr`) |
| `EH_DOC_MIN_CONFIDENCE` | `0.85` | fields below it are flagged "check this" (`needs_check`) |
| `EH_WHISPER_URL`, `EH_WHISPER_MODEL` | `http://localhost:8001`, `Systran/faster-whisper-small` | OpenAI-compatible `POST /v1/audio/transcriptions` |
| `EH_TTS_URL`, `EH_TTS_GENDER` | `http://localhost:5002/tts`, `female` | Indic TTS server |
| `EH_MEDIA_DIR` | `var/media` | where synthesised voice notes are written |

## Running the engines locally

All four are in `docker-compose.yml` under the `ai` profile: `docker compose --profile ai up -d`. Or one by one:

```bash
# Note model + vision (Ollama)
docker run -d --name ollama -p 11434:11434 -v ollama:/root/.ollama ollama/ollama
docker exec ollama ollama pull gemma3:4b            # text and images
export EH_AI_BACKEND=ollama EH_DOC_BACKEND=ollama_vision

# Speech to text: faster-whisper-server (now "speaches"), OpenAI-compatible
docker run -d --name whisper -p 8001:8000 -v whisper:/home/ubuntu/.cache/huggingface \
  ghcr.io/speaches-ai/speaches:latest-cpu            # use :latest-cuda with --gpus all on a GPU box
export EH_STT_BACKEND=whisper EH_WHISPER_URL=http://localhost:8001

# Document reader: PaddleOCR through PaddleX serving (OCR pipeline, POST /ocr)
docker run -d --name paddleocr -p 8080:8080 \
  ccr-2vdh3abv-pub.cnc.bj.baidubce.com/paddlex/paddlex:paddlex3.0.1-paddlepaddle3.0.0-cpu \
  sh -c "paddlex --install serving && paddlex --serve --pipeline OCR --port 8080"
export EH_DOC_BACKEND=paddleocr EH_PADDLEOCR_URL=http://localhost:8080

# Text to speech: AI4Bharat Indic-TTS (github.com/AI4Bharat/Indic-TTS) inference server
#   POST /tts {"input":[{"source": text}], "config":{"language":{"sourceLanguage":"bn"},"gender":"female"}}
#   -> {"audio":[{"audioContent": base64 wav}]}   (a server answering audio/* bytes also works)
git clone https://github.com/AI4Bharat/Indic-TTS ai/indic-tts   # add its models, then build/run its server on :5002
export EH_TTS_BACKEND=http EH_TTS_URL=http://localhost:5002/tts
```

Check with `curl localhost:8000/api/health | jq .engines`: each engine shows `running` and `degraded`.

## Adding a backend

Write `fn(*args) -> value` that calls `engine.http(...)`, add it to the engine's `backends` dict with its probe URL and model
name, and add a mocked-HTTP test in `backend/tests/test_ai_engines.py`. Nothing else changes: fallback, tracking and health
come from `Engine`.
