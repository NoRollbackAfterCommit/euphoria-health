# Automated aftercare calls (telephony)

Code: `backend/app/telephony.py` (providers, one HTTP helper) and `backend/app/modules/aftercare_calls.py` (call engine + endpoints).

## How a call runs
1. A `scheduled_call` (channel `call`, status `scheduled`/`retry`, `due_at` passed, enrolment active) is picked up inside the
   calling hours of web P10 (`calling_setting.calling_hours`: days, start, end).
2. A `call_attempt` is written and the provider dials the patient. The attempt id doubles as the provider's channel/call id.
3. Questions come from the enrolment's **approved** script version (else the protocol's latest approved one), filtered to the
   call day, in the patient's language, followed by "Press 1 for Yes…". Audio: `audio_uri_<lang>` → local TTS
   (`app.ai.speech.synthesize`, when `EH_TTS_BACKEND` is not the stub): the WAV is stored once per language+text under
   `EH_MEDIA_DIR/calls/` and played from `EH_TELEPHONY_MEDIA_URL` + `/api/aftercare/telephony/audio/<hash>.wav` (no sign-in;
   content-hash names) → text only (stub TTS or any failure).
4. Replies: DTMF 1/2/3 map to the allowed answers (yes/all, no/some, not sure/none); speech: the provider's recording is
   fetched (`Provider.fetch_recording`: Asterisk stored recordings via ARI, or an http(s) URL such as Exotel's) and transcribed by
   local STT (`app.ai.speech.transcribe`); stub STT or a failed fetch → "(no reply)", an unclear task. Then the same fixed matching as P07 "test a reply". Branching (`next_question_id`, `then_action=end`) is honoured.
5. Every reply is stored in `aftercare.answer`; red-flag answers open an **urgent** `core.task` + `aftercare.red_flag`,
   `raise_task` answers a normal routine task, unmatched replies a high `unclear_reply` task (same helper as the patient app).
6. On hang-up: reached → `reached`. Not reached → `retry` after `retry_wait_min` while attempts ≤ `max_retries`; after the last try
   `moved_to_whatsapp` (queued WhatsApp) or `no_answer` (+ a "Not reached" task when P10 says *task*). The patient gets an in-app
   "We missed you on the phone" notice; app A06 (`/me/missed-call`) lets them pick a call-back slot, which sets the call back to `retry`.
7. Attempts with no hang-up event after 5 minutes are closed as `no_answer` on the next run.

## Environment variables
| Variable | Default | Meaning |
|---|---|---|
| `EH_TELEPHONY` | `simulated` | `simulated`, `asterisk` or `exotel` |
| `EH_TELEPHONY_SEED` | `meghna` | Seed for the simulated provider's answers |
| `EH_TELEPHONY_WEBHOOK_SECRET` | *(empty = webhook refuses everything)* | Must match header `X-Telephony-Secret` |
| `EH_TELEPHONY_TIMEOUT_SECONDS` | `10` | HTTP timeout to the provider |
| `EH_CALL_SCHEDULER` | `off` | `on` = the background worker (`python -m app.worker`, see CONVENTIONS) places due calls every tick. The API never runs the loop; several workers are safe (calls are claimed with `FOR UPDATE SKIP LOCKED`) |
| `EH_TELEPHONY_MEDIA_URL` | (empty) | Public base URL of the API from which the provider fetches synthesised prompts |
| `EH_ASTERISK_URL` / `_USER` / `_PASSWORD` | `http://localhost:8088` | ARI base URL and ARI user (`ari.conf`) |
| `EH_ASTERISK_APP` | `euphoria-aftercare` | Stasis application name |
| `EH_ASTERISK_ENDPOINT` | `PJSIP/{number}@trunk` | Dial string; `{number}` = `91XXXXXXXXXX` |
| `EH_ASTERISK_CALLER_ID` | | Caller id shown to the patient |
| `EH_EXOTEL_SID` / `_API_KEY` / `_API_TOKEN` | | Exotel account and API credentials |
| `EH_EXOTEL_SUBDOMAIN` | `api.exotel.com` | `api.in.exotel.com` for the Mumbai cluster |
| `EH_EXOTEL_CALLER_ID` / `_FLOW_ID` / `_STATUS_CALLBACK` | | ExoPhone, flow (app) id, public webhook URL |

`GET /api/aftercare/telephony/status` shows the provider, missing variables, scheduler, webhook secret set, TTS/STT availability,
calls due now and calls on the line.

## Simulated (default)
No phone line. Answers in-process and deterministically from seed + patient MRN + day + attempt number: ~70 % answered, 5 % red-flag
and 5 % unclear replies per question, the rest misses/busy — so demos show red flags, unclear replies, retries and WhatsApp fallbacks.

## Asterisk (ARI) outline
1. SIP trunk to your carrier in `pjsip.conf` (endpoint name used in `EH_ASTERISK_ENDPOINT`, e.g. `PJSIP/{number}@jio`).
2. `http.conf`: `enabled=yes`, bind on a private address; `ari.conf`: a user with password (`EH_ASTERISK_USER/PASSWORD`).
3. Prompt audio: upload per-language question audio (`audio_uri_*`) or enable `app.ai.synthesize`; URIs are played as `sound:<uri>`
   (http URLs need Asterisk 18+). Without audio the patient hears a beep and keys in the answer.
4. Run a small relay that opens `ws://<asterisk>:8088/ari/events?app=euphoria-aftercare&api_key=user:pass` and POSTs every event
   JSON unchanged to `https://<api>/api/aftercare/telephony/webhook` with `X-Telephony-Secret`. The API handles `StasisStart`
   (answered → first question), `ChannelDtmfReceived`, `RecordingFinished` (speech) and `ChannelDestroyed` (hang-up; cause 17 busy, 18/19 no answer).
5. The engine drives the call: `POST /ari/channels` (originate with `channelId` = attempt id), `POST /channels/{id}/play`,
   `POST /channels/{id}/record` (stops on any key), `DELETE /channels/{id}`.

## Exotel (optional)
Build a flow in Exotel: Greeting → Gather per question (1/2/3) → Passthru to the webhook URL (Exotel sends
`CustomField`, `digits`) → Hangup; set `EH_EXOTEL_STATUS_CALLBACK` to the same URL. Exotel cannot pass custom headers, so put the
webhook behind a proxy that adds `X-Telephony-Secret`, or on a private path. Questions must follow the script order.
The engine calls `POST /v1/Accounts/{sid}/Calls/connect.json` with `From`, `CallerId`, `Url` (flow), `CustomField` = attempt id.
