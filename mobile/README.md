# Euphoria Health — mobile app (Flutter)

One app for Meghna Hospital staff, patients and families. It has 60 screens across 8 areas, uses Material 3, and gives every module its own colour. Patient and family screens show Bengali first, with an English switch always visible and Hindi as a third option.

| Area | Screens | Who | Colour |
|---|---|---|---|
| Platform shell | A01–A07 (staff home, welcome, sign in, family home, alerts, settings Android/iOS) | everyone | cobalt |
| Lab Reports | A01–A08 | patient/family (A07 pathologist) | violet |
| Claims | A01–A07 | ward nurse | amber |
| Aftercare | A01–A07 | coordinator (A01–A03), patient (A04–A07) | pink |
| Scribe | A01–A07 | doctor | teal |
| Infection Watch | A01–A06 | infection control nurse | rose |
| Physio | A01–A09 | patient | green |
| Elder Care | A01–A09 | family | sky |

The **Gallery** (`/#/gallery`, or "See all 60 screens" on the welcome screen) opens any screen in one tap.

## Run it

```bash
export PATH=/opt/flutter/bin:$PATH
cd mobile
flutter pub get            # also generates lib/l10n/app_localizations*.dart (generate: true)
flutter analyze            # no issues
flutter test               # 24 tests
# Web (used for screenshots):
flutter build web --no-web-resources-cdn --dart-define=API_BASE=http://localhost:8005/api
python3 -m http.server 8095 -d build/web
# Device / emulator:
flutter run --dart-define=API_BASE=http://10.0.2.2:8000/api
```

`API_BASE` defaults to `http://localhost:8000/api`. Use `--no-web-resources-cdn` so the web build carries its own CanvasKit and does not download it from gstatic.

To run the backend against its own database:

```bash
createdb -h localhost -U postgres euphoria_mobile
cd backend
EH_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/euphoria_mobile .venv/bin/python -m seeds.run
EH_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/euphoria_mobile .venv/bin/uvicorn app.main:app --port 8005
```

## Demo logins

Sign in with a phone number. The dev code is **123456**. You can also tap **Demo login** on the welcome screen.

| Phone | Person | Lands on |
|---|---|---|
| 9000000000 | Demo Admin (every staff role) | Staff home |
| 9000000007 | Sr. Lipika Mondal, ward nurse | Claims photos |
| 9000000008 | Rina Banerjee, care coordinator | Aftercare callbacks |
| 9000000010 | Dr. Arindam Bose | Scribe |
| 9000000012 | Sr. Rupa Saha, infection nurse | Infection Watch |
| 9000000004 | Pathologist | Held results |
| 9100000001 | Mitali Das, patient | Family/patient home (Bengali) |
| 9100000002 | Ritwik Das, family (son of Mitali, grandson of Gopal Biswas "Dadu") | Family home, Elder Care |

When the server can't be reached, these demo phones still sign in as an **offline demo session**. Every screen then shows the bundled sample data and is marked with a "Sample" dot. Data from the server is marked "Live".

## Structure

```
lib/
  main.dart, app.dart            go_router: a StatefulShellRoute for staff (Home/Work/Alerts/Me) and
                                 one for patient+family (Home/Reports/Plan/Exercise/Home news)
  l10n/                          app_en/bn/hi.arb + generated AppLocalizations
  domain/models/user.dart        AppUser, demo personas
  data/local/                    drift database: tables + generated app_database.g.dart
  data/models/                   local-store models (OutboxRecord, CachedResponse)
  data/services/                 ApiClient (http, bearer token), LocalStore (SQLite via drift; memory on web),
                                 Outbox (offline queue), SyncService, AppState, locator
  data/repositories/             one repository per module; reads fall back to the saved copy, then demo data
  ui/core/                       theme (EhColors, EhModule), i18n (L, context.tr / n / date),
                                 widgets (ModulePage hero, TaskCard, StatusChip, ProgressRing, CameraStage…)
  ui/features/<module>/views/    the screens
test/                            i18n, repositories, outbox flush + response cache (drift in memory), screen smoke tests
assets/fonts/                    Anek Latin, Anek Bangla, Hind Siliguri, Hind (bundled, works offline)
```

## What's wired to the API

All reads call the endpoints in `docs/api/*.md`. When there's no token, or the call fails, the read falls back to demo data.

- **Platform**: `/auth/request-code`, `/auth/verify`, `/auth/me`, `/platform/staff-home`, `/platform/alerts` (+read, read-all), `/platform/me/settings` GET/PUT, `/platform/family-home` (+all-fine), `/platform/tasks` (the claims "paper is faint" task).
- **Reports**: profiles, reports list/detail, test detail, questions, family add/confirm, share create/close, holds list/detail/release.
- **Claims**: documents to photograph, multipart capture upload (the server does the quality check), claim progress, query task, "cannot find".
- **Aftercare**: callbacks, task, start call-back, outcome, patient check-in/answers/done, plan, medicine taken, missed call, ask for a call.
- **Scribe**: today, consultations (consent), transcript segments plus stop, pause, sync-status ping, note, line edit, confirm, prescription, formulary search, choose/keep medicine, sign-preview, sign.
- **Infection**: alerts (to review/decided), cluster detail, checklist GET/PUT, decision reasons, decision, team message, notify.
- **Physio**: me/today, sessions, sets (numbers only), done (pain + difficulty), progress, messages (+read).
- **Elder Care**: family/home, alerts/{id}, respond, timeline, summary/yesterday, medicines, contacts, contacts/order, sensors.

Writes go through `Repository.act`. If the phone is offline, or the server answers 404/405/5xx or a network error, the action waits in the **Outbox** (see below). Staff see the Outbox under Work and Me and can send it again.

## Offline and sync

The phone keeps its own SQLite database (`euphoria_health.sqlite` in the app support folder), built with **drift**. `LocalStore` (`lib/data/services/local_store.dart`) is the only way in:

| Table | What it holds |
|---|---|
| `outbox_entries` | Actions waiting to be sent: id, module, method, path, JSON body, label, created_at, attempts, last_error, status (`pending`/`failed`), next_attempt_at, local_ref |
| `cached_responses` | The latest server answer per endpoint key (path + sorted query), with fetched_at |
| `local_refs` | Server ids for things created offline (local ref → server id) |

- **Reads** (`Repository.fetch`): live answer → saved on the phone. If the server can't be reached (network error or 5xx), the screen shows the saved copy, with a small "Saved copy 10:42" pill at the top. Only if there is no saved copy does it show bundled demo data ("Sample"). A 4xx answer is the server's word and is not covered up by a saved copy. Saved answers are cleared on sign-out.
- **Writes** wait in the outbox. `Outbox.flush` sends them oldest first:
  - no network → stop, back off (10 s, 20 s, 40 s … up to 15 min);
  - 5xx / 404 / 405 / 429 → back off that item and hold the rest of its module so order is kept; other modules carry on;
  - other 4xx → marked **failed** (shown in red with the error; "Send now" retries it, the bin removes it);
  - 8 tries → marked failed.
- **When it syncs** (`SyncService`, started in `main.dart`): when connectivity comes back (`connectivity_plus`), when the app returns to the foreground, every minute while open (only items whose back-off has passed), and on pull-to-refresh or "Send now" (these skip the back-off).
- **Indicator**: the Outbox card (Work and Me) shows "N waiting to send" and "N not sent", and every screen shows a small "N waiting to send" pill while anything waits.
- **Physio offline**: a session started offline queues "create session" first; its sets and "done" are queued with the path `/physio/me/sessions/@ref:<local ref>`. When the session is created, the server's id replaces the token and the sets follow, in order.
- **Migration**: on first start, any outbox entries from the old shared_preferences version (`eh.outbox`) are moved into SQLite and the old key is removed.
- **Web build** (demo/screenshots) and widget tests use `MemoryLocalStore` (same interface, nothing kept after reload). The conditional import is in `local_store.dart`.
- `sqlite3_flutter_libs` is not needed: it is end-of-life, and `sqlite3` 3.x (used by drift 2.36) bundles SQLite for Android/iOS through build hooks.
- After changing tables: `dart run build_runner build` (regenerates `app_database.g.dart`; `build.yaml` limits drift to `lib/data/local`), bump `schemaVersion` and add a migration.

## Demo stand-ins and next steps

- **Camera, pose and speech** are stand-ins: an animated midnight "camera stage" with aqua line drawings, simulated rep counting and knee angles, and sample "heard" speech segments. The next step is the camera, `google_mlkit_pose_detection` or MediaPipe, and on-device speech-to-text.
- **Offline storage**: the outbox and saved answers are in SQLite (above); settings and the session token stay in shared_preferences. Next steps: typed tables for the 51 "Synced to app" tables, a background sync worker (WorkManager/BGTaskScheduler) for when the app is closed, and keeping each person's outbox separate when several people share a phone (today, waiting items are sent with whoever is signed in).
- **Not added yet**: push notifications (FCM/APNs), biometric app lock (the switch is there but not enforced), real phone dialling on web (uses `tel:`), native Android/iOS builds (this machine has no Android SDK or Xcode).
