# Build conventions (read before writing code)

Euphoria Health = shared platform + 7 modules, three surfaces:
`backend/` (FastAPI + PostgreSQL), `web/` (React portal for staff), `mobile/` (Flutter app, Android + iOS).

Reference material (the source of truth for *what* each screen does):
- `docs/design-pack/Screen list.csv` — all 139 screens: purpose, actions, states, Flutter route, widgets.
- `docs/design-pack/screens-html/<Module>/<Screen>.html` — original screen mock-ups (content and layout reference).
- `docs/design-pack/plan.txt` — development plan; `docs/design-pack/notes.txt` — Flutter build notes.
- `db/schema.sql` — PostgreSQL schema (8 schemas, 129 tables). Do **not** change it; build on it.
- `docs/design-pack/Data dictionary columns.csv` — every column explained.

## Design direction: colourful, visual, low-text (client request)
The client asked for the original "midnight and cobalt" design to be **more colourful and less text based**. So:
- Every module has a signature colour (`web/src/modules/theme.ts`, mirrored in Flutter):
  platform cobalt `#2545F5`, reports violet `#8B5CF6`, claims amber `#F59E0B`, aftercare pink `#EC4899`,
  scribe teal `#14B8A6`, infection rose `#F43F5E`, physio green `#22C55E`, eldercare sky `#0EA5E9`.
- Module home opens with a gradient `ModuleHero` with 2–4 stat pills, then the work queue (work first).
- Prefer icons, colour-coded chips, progress rings/bars, sparklines, steppers, charts and avatars over paragraphs.
  Labels short (1–3 words). Put long explanations in tooltips or detail views, not on the page.
- Keep the product principles: work first; show the source (`SourceChip`); a person decides (`ApprovalBar`);
  local AI is visible (`LocalAIBadge`); status always has a word, never colour alone (`StatusChip`).
- Sample data only: Meghna Hospital, Kolkata. Official values stay placeholders like `[RATE]`, `[DOSE]`, `[LIMIT]`.

## Backend (FastAPI)
- One file per module area: `backend/app/modules/<module>.py` exposing `router = APIRouter(prefix="/<module>", tags=[...])`.
  It is auto-mounted under `/api`. Split large modules into `<module>_admin.py` etc. if you like (each with its own router/prefix-compatible paths).
- SQL helpers in `app/db.py`: `q`, `q1`, `scalar`, `run` (plain SQL, named params). Dependency `db: Connection = Depends(get_db)`.
- Auth: `user: CurrentUser = Depends(current_user)` (or `staff_only`). Always filter by `org_id = user.org_id`.
- Every approve / release / sign / send-back / settings change: write `core.approval` where relevant and call `app.audit.audit(...)`.
- Shared helpers live in `app/common.py` — use them instead of writing your own copy:
  `now()`, `IST`, `today_bounds()`, `age(dob)`, `minutes_since(ts)`, `week_start(d)`; `PATIENT_COLS` + `patient_obj(row)` for patient cards;
  `or_404(q1(...), "X not found")` for org-scoped lookups; `record_approval(db, user, module, table, id, decision, reason=, role=)`
  (role defaults to the user's first role); `add_task(db, org, module, kind, title, role="nurse_key", due_in="4 hours", ...)`;
  `close_tasks(db, user, "where sql", outcome=..., **params)`; `require_link(db, user, patient_id)` for patient/family access
  (staff: any patient of their org); `csv_response(header, rows, filename)` for CSV exports.
- One request = one transaction (`get_db` uses `engine.begin()`): an approval, its audit row and task changes commit together or not at all.
  Never commit inside an endpoint.
- List endpoints must not query per row (N+1): select aggregates with joins / `lateral` / `= any(:ids)` and group in Python.
  `tests/test_queries.py` caps the statement count of the main lists (fixture `count_queries` in `tests/conftest.py`).
- Extra indexes go in `db/indexes.sql` (applied by `seeds.run`, or `python -m seeds.run --indexes-only` on a live database),
  only where EXPLAIN shows a sequential scan on a hot filter. `db/schema.sql` stays untouched.
- Lint: `.venv/bin/ruff check .` (config `backend/ruff.toml`) must stay clean.
- Background work (schedules, queues) never runs in the API. It goes in the worker: `python -m app.worker` (`--once` for one tick),
  a `worker` service in both compose files. Jobs: `outbox` (queued WhatsApp/SMS/push in `core.notification`, `app/outbox.py`,
  `EH_OUTBOX_PROVIDER=console`) and `calls` (aftercare, when `EH_CALL_SCHEDULER=on`). A job claims rows with
  `FOR UPDATE SKIP LOCKED` in short transactions so any number of workers can run. Add a job in `app/worker.py:jobs()`.
- Module switches: `EH_MODULES=all` (default) or a comma list (`reports,claims,...`). Only those module routers mount
  (`app/modules/<module>[_part].py`; platform and auth are always on); `GET /api/auth/me` and `GET /api/health` return `modules`
  so the web and phone apps can hide the rest. The canonical list is `app.config.MODULES`.
- Deployment claims: `EH_DEPLOYMENT=hospital` (default, the hospital's own server) or `cloud` (hosted staging/demo).
  Public `GET /api/health?probe=false` returns `deployment` and `ai_mode` (`local` | `partial` | `stub`, from the engine
  settings, no probing). The web sign-in page, shell footer and home say "nothing leaves the hospital" / "no cloud" only
  for `hospital` with real engines (`web/src/lib/deployment.ts`); otherwise "Staging environment" / "AI: demonstration mode".
- AI calls only through `app/ai/` (see `docs/AI.md`): `gateway.generate/draft/generate_json`, `documents.read_document`,
  `speech.transcribe/synthesize`. Stub by default; real local engines by `EH_*` env vars, always falling back to the stub.
  Pass `ctx=Ctx(db, org, module, table, id)` so the call is tracked in `core.ai_job`.
- Seeds: `backend/seeds/<module>.py` with `seed(db, ctx)`; `ctx` from `seeds/core.py` holds org, facility, wards, roles, users, patients, encounters.
  Make sample data rich enough that every screen shows its "states shown" from the screen list.
- Tests: `backend/tests/test_<module>.py` using fixtures in `tests/conftest.py` (`client`, `admin`, `login(client, phone)`).
- Reset + seed: `cd backend && .venv/bin/python -m seeds.run`. Tests: `.venv/bin/pytest -q`.
- Staff demo logins (code 123456): admin 9000000000 (all roles); see `seeds/core.py` USERS for personas
  (e.g. Soma Dutta 9000000005, Dr. Arindam Bose 9000000010, Sr. Rupa Saha 9000000012, Debjani Mitra 9000000014).
  Patient Mitali Das 9100000001, family Ritwik Das 9100000002.

## Web portal (React + Vite + Tailwind v4)
- Module folder `web/src/modules/<module>/`; `index.tsx` exports `module: ModuleDef` (tabs + routes relative to base).
  One file per page under `pages/`. Only touch your own module folder (and your backend files).
- UI kit: `web/src/components/ui.tsx` and `charts.tsx`. Reuse it; if you need a new generic component, add it inside your module folder.
- Data: `@tanstack/react-query` + `api/post/put/patch` from `web/src/lib/api.ts`; `useAuth()` for the current user.
- Icons: `lucide-react`. Charts: `recharts` via `charts.tsx`.
- Check: `cd web && npx tsc -b && npx vite build`.

## Mobile (Flutter)
- See `mobile/README.md` (written by the mobile build). go_router, one shell per role, Bengali-first for patients/family.

## Working in parallel (several builders share this checkout)
- Use **your own database**: `createdb -h localhost -U postgres euphoria_<you>` then export
  `EH_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/euphoria_<you>` for seeds, pytest and uvicorn.
- Seed only what you need: `.venv/bin/python -m seeds.run --only <your seed modules>`.
- Use your own ports: API `uvicorn app.main:app --port 80xx`, web `VITE_API_TARGET=http://localhost:80xx npx vite --port 51xx`.
- Only edit files you own. Shared files (`ui.tsx`, `charts.tsx`, `app/db.py`, `seeds/core.py`, `registry.ts`) are read-only;
  if you truly need a change there, note it in your final report instead.
- When type-checking, fix errors in your files; errors in another builder's folder are theirs.
- Do not run git commands that change history or the index (no commit, add, stash, checkout, reset). The lead commits.
- Screenshots: Playwright is installed (`NODE_PATH=$(npm root -g) node script.cjs`); see `docs/shot.cjs` for a sign-in-and-capture helper.
