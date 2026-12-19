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
