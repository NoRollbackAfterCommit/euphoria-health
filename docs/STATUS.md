# Development status

| Area | Status | Notes |
|---|---|---|
| Repo, schema, design pack import | Done | 129 tables load on PostgreSQL 16 |
| Backend core (auth, DB, audit, AI gateway, seeds) | Done | OTP sign-in, JWT, auto-mounted routers |
| Web shell + colourful UI kit | Done | Module colours, hero, chips, charts, approval bar |
| Platform shell (web 10 + API) | Done | 10 pages, app endpoints, 17 tests pass |
| Lab Reports + Claims (web + API) | Done | 20 pages, app endpoints, tests pass |
| Aftercare + Scribe (web + API) | Done | 20 pages, app endpoints, tests pass |
| Infection Watch + Physio + Elder Care (web + API) | Done | 29 pages, app endpoints, tests pass |
| Mobile app (Flutter, 60 screens) | Done | analyze clean, 13 tests, web build; API with sample-data fallback |

## Checkpoint — 19 Dec 2026
- Web portal: 79 pages across platform + 7 modules, all on the real API with seeded sample data.
- Backend: full reseed + 65 tests pass; `tsc` and production build clean.
- Known gaps: role permissions are seeded but not enforced; AI uses the stub gateway; connection tests are simulated;
  Claims rule editor cannot add a new document type; Elder Care past-alert timestamps repetitive.
- Done since: mobile app (60 screens), role-based access (72 backend tests), 61 Playwright e2e tests, CI workflow.
- Done since: Ollama gateway with fallback, SQLite offline outbox on mobile, Claims "add a document", SMS sign-in codes (console/MSG91/Twilio; 123456 only in dev). 84 backend tests, 61 e2e, 24 mobile.
- Done since: local AI engine layer (documents, speech, LLM JSON), Aftercare telephony (simulated/Asterisk/Exotel), worker container, EH_MODULES, device registration, native phone features (pose, speech, photo quality, push, app lock), code audits of backend/web/mobile.
- Tests: backend 128, e2e 61, mobile 53; web tsc/oxlint/build clean (0 `any`).
- Next: GitHub push (needs account link), staging VM (needs GCP account), real models on hospital server, native Android/iOS builds, Firebase config, MSG91 keys, Asterisk event relay.
- Mobile release builds (20 Dec 2026): app id `com.euphoriainfotech.health`, "Euphoria Health" 1.0.0+1, release signing via `android/key.properties`, R8, HTTPS-only, adaptive icon + splash; Android APKs (arm64/armv7/x86_64) and AAB built locally (debug-signed until the upload keystore exists); iOS via `.github/workflows/mobile-release.yml` / `codemagic.yaml` (needs Apple account). Steps: `docs/MOBILE_RELEASE.md`.
- Staging deploy: `deploy/gcp/create-vm.sh` + `deploy/gcp/deploy.sh` (Cloud Shell), Docker Compose + Caddy HTTPS on staging.euphoriainfotech.com.
