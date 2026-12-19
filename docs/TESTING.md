# Testing

Four layers, all run in CI (`.github/workflows/ci.yml`, one job each).

| Layer | Where | Command | CI job |
|---|---|---|---|
| API tests (pytest) | `backend/tests/` | `.venv/bin/pytest -q` | `backend` |
| Web type-check + build | `web/` | `npx tsc -b && npx vite build` | `web` |
| Mobile analyze + widget tests | `mobile/test/` | `flutter analyze && flutter test` | `mobile` |
| End-to-end browser tests (Playwright) | `e2e/tests/` | `npx playwright test --trace off` | `e2e` |

## Backend

```bash
cd backend
export EH_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/euphoria_<you>
.venv/bin/python -m seeds.run     # tests expect a freshly seeded database
.venv/bin/pytest -q
```

## Web

```bash
cd web && npm ci && npx tsc -b && npx vite build
```

## Mobile

```bash
cd mobile && flutter pub get && flutter analyze && flutter test
```

## End-to-end (Playwright)

Package `e2e/` (own `package.json`, `@playwright/test`). It drives the real web portal against the real API and database.

```bash
createdb -h localhost -U postgres euphoria_e2e    # once
cd e2e && npm ci
npx playwright test --trace off                   # all tests, 2 workers, ~45 s
npx playwright test tests/flows.spec.ts           # one file
npx playwright test -g "Claims"                   # by name
```

What happens on a run:
1. `webServer` starts uvicorn on **8021** (`EH_DATABASE_URL` → `euphoria_e2e`) and Vite on **5191** (proxying `/api` to 8021).
   Locally an already-running server on those ports is reused; in CI they are always started fresh.
2. `global-setup.ts` resets + seeds the database (`backend/.venv/bin/python -m seeds.run`), then signs in each persona
   through the API and saves its token as `localStorage.eh_token` in `e2e/.auth/<persona>.json`.
3. Tests run as the demo admin (9000000000, all roles) unless they set their own storage state.

Overrides: `E2E_API_PORT`, `E2E_WEB_PORT`, `EH_DATABASE_URL`, `E2E_PYTHON`, `E2E_SKIP_SEED=1` (skip the reseed),
`PW_CHROMIUM_PATH` (browser binary; defaults to `/opt/pw-browsers/chromium` when that exists, otherwise Playwright's own).
Locally, do not run `playwright install`; CI runs `npx playwright install --with-deps chromium`.

Test files:
- `tests/smoke.spec.ts` — every module's home (hero visible) and every shell tab (heading visible, nothing left loading).
- `tests/sign-in.spec.ts` — signed-out redirect; sign-in with code 123456 through the UI as Demo Admin and Soma Dutta (9000000005); sign out.
- `tests/flows.spec.ts` — approve a task on My tasks; release a held critical lab result; open a claim file and run the
  readiness check; sign a Scribe note; dismiss an Infection Watch cluster; close an Elder Care alert.
- `tests/fixtures.ts` — every test fails on any console error, uncaught page error or API response ≥ 400.

Flows change seeded data, so they each pick a different record and the database is reseeded at the start of every run.
When role enforcement lands, add personas to `PERSONAS` in `e2e/env.ts` and use `test.use({ storageState: ... })` per file.
Failure screenshots go to `e2e/test-results/`; CI uploads them with the HTML report as an artifact.
