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
flutter test               # 13 tests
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
  data/services/                 ApiClient (http, bearer token), Outbox (offline queue), AppState, locator
  data/repositories/             one repository per module; every read falls back to bundled demo data
  ui/core/                       theme (EhColors, EhModule), i18n (L, context.tr / n / date),
                                 widgets (ModulePage hero, TaskCard, StatusChip, ProgressRing, CameraStage…)
  ui/features/<module>/views/    the screens
test/                            i18n, repositories/outbox, physio session, screen smoke tests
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

Writes go through `Repository.act`. If the phone is offline, or the server answers 404/405/5xx or a network error, the action waits in the **Outbox**, which is stored in shared_preferences. Staff see the Outbox under Work and can send it again.

## Demo stand-ins and next steps

- **Camera, pose and speech** are stand-ins: an animated midnight "camera stage" with aqua line drawings, simulated rep counting and knee angles, and sample "heard" speech segments. The next step is the camera, `google_mlkit_pose_detection` or MediaPipe, and on-device speech-to-text.
- **Offline storage** uses shared_preferences for the outbox and session. The next step is drift/SQLite for cached reads and larger queues, plus a background sync worker.
- **Not added yet**: push notifications (FCM/APNs), biometric app lock (the switch is there but not enforced), real phone dialling on web (uses `tel:`), native Android/iOS builds (this machine has no Android SDK or Xcode).
- **Offline physio sessions**: if a session starts while offline, its sets stay in memory and aren't uploaded later.
