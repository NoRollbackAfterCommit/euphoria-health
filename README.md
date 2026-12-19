# Euphoria Health

A healthcare AI suite for Indian hospitals: one shared platform and seven modules —
**Lab Reports, Claims, Aftercare, Scribe, Infection Watch, Physio and Elder Care**.
All AI runs on local models inside the hospital; every AI output is approved by a named person.

| Part | Stack | Folder |
|---|---|---|
| API | Python 3.13, FastAPI, PostgreSQL 16 (8 schemas, 129 tables) | `backend/` |
| Staff web portal | React 19, Vite, Tailwind CSS 4, TanStack Query, Recharts | `web/` |
| Mobile app (Android + iOS) | Flutter 3, Material 3, go_router | `mobile/` |
| Database | PostgreSQL schema from the design pack | `db/schema.sql` |
| Design pack | Screen list, mock-ups, plans, data dictionary | `docs/design-pack/` |

Design: the original "midnight and cobalt" language, made **more colourful and visual** —
every module has a signature colour, gradient headers, icon-first queues, charts and rings, few words.

## Run with Docker

```bash
docker compose up --build
```
Web portal on http://localhost:5173, API on http://localhost:8000/docs.

## Run locally

```bash
# database
createdb -h localhost -U postgres euphoria
# API
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m seeds.run          # loads schema + sample data
.venv/bin/uvicorn app.main:app --reload --port 8000
# web
cd web && npm install && npm run dev
# mobile
cd mobile && flutter pub get && flutter run --dart-define=API_BASE=http://<your-ip>:8000/api
```

## Demo sign-in (no passwords; one-time code is `123456` in development)

| Who | Phone |
|---|---|
| Demo admin (every staff role) | 9000000000 |
| Soma Dutta, insurance desk | 9000000005 |
| Dr. Arindam Bose, physician | 9000000010 |
| Sr. Rupa Saha, infection control | 9000000012 |
| Debjani Mitra, physiotherapist | 9000000014 |
| Mitali Das, patient (app) | 9100000001 |
| Ritwik Das, family (app) | 9100000002 |

All names, numbers and dates are sample data. Meghna Hospital, Kolkata is invented.
Official values (package codes, rates, doses, clinical limits) are placeholders like `[RATE]`.

## Sign-in codes by SMS

`POST /api/auth/request-code` sends a random 6-digit code; `POST /api/auth/verify` checks it. Only an HMAC of the
code is stored (in `core.notification`, keyed with `EH_JWT_SECRET`, so set a long random secret in production); the
code is never returned by the API. A code lasts 5 minutes, allows 5 wrong tries, and a new request replaces the old
one. Sign-in successes and failures are written to the audit log.

| Variable | Default | Meaning |
|---|---|---|
| `EH_ENV` | `dev` | `dev` also accepts `EH_DEV_OTP_CODE`; any other value (e.g. `prod`) rejects it |
| `EH_DEV_OTP_CODE` | `123456` | Fixed demo code, development only |
| `EH_SMS_PROVIDER` | `console` | `console` (writes the code to the API log), `msg91` or `twilio` |
| `EH_SMS_COUNTRY_CODE` | `91` | Prefixed to 10-digit numbers |
| `EH_MSG91_AUTH_KEY`, `EH_MSG91_TEMPLATE_ID`, `EH_MSG91_SENDER_ID` | — | MSG91 OTP API (DLT template with `##OTP##`) |
| `EH_TWILIO_ACCOUNT_SID`, `EH_TWILIO_AUTH_TOKEN`, `EH_TWILIO_FROM` | — | Twilio Messages API (`From` number or `MG…` messaging service) |
| `EH_EMAIL_PROVIDER` | `console` | Email logins: `console` or `smtp` |
| `EH_SMTP_HOST`, `EH_SMTP_PORT`, `EH_SMTP_USER`, `EH_SMTP_PASSWORD`, `EH_SMTP_FROM`, `EH_SMTP_STARTTLS` | —, 587, —, —, —, true | SMTP server |
| `EH_OTP_TTL_SECONDS`, `EH_OTP_MAX_ATTEMPTS` | 300, 5 | Code lifetime and wrong tries |
| `EH_OTP_RESEND_SECONDS`, `EH_OTP_MAX_PER_HOUR` | 30, 5 | Request limits per login |
| `EH_OTP_RATE_LIMIT` | on outside `dev`, off in `dev` | Force request limits on/off |

Production example: `EH_ENV=prod EH_JWT_SECRET=<long random> EH_SMS_PROVIDER=msg91 EH_MSG91_AUTH_KEY=… EH_MSG91_TEMPLATE_ID=…`.
Keep keys in the environment or a secrets store, never in code. Do not run production with the `console` provider.

## Docs
- `docs/STATUS.md` — development status
- `docs/CONVENTIONS.md` — how the code is organised
- `docs/api/*.md` — API endpoints per module

## Local AI
By default the API uses a stub that returns placeholder drafts. To use a real local model:
```bash
ollama pull gemma3:4b
EH_AI_BACKEND=ollama EH_OLLAMA_MODEL=gemma3:4b .venv/bin/uvicorn app.main:app --port 8000
```
If the model server is down, drafts fall back to the stub and `/api/health` reports `degraded`.

## Staging on Google Cloud
In Google Cloud Shell (signed in, project with billing):
```bash
bash deploy/gcp/create-vm.sh <PROJECT_ID>          # Mumbai e2-standard-2 VM, static IP, ports 80/443
bash deploy/gcp/deploy.sh euphoria-health.bundle     # builds and starts on the VM; re-run to update
```
DNS: A record `staging.euphoriainfotech.com` → VM IP (optional `staging-api`, `staging-app`).
No DNS yet: `bash deploy/gcp/deploy.sh euphoria-health.bundle asia-south1-a sslip`.
