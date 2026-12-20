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
flutter analyze            # no issues (strict casts/raw types, avoid_dynamic_calls, unawaited_futures, const lints)
flutter test
# Web (used for screenshots):
flutter build web --no-web-resources-cdn --dart-define=EH_API_URL=http://localhost:8005
python3 -m http.server 8095 -d build/web
# Device / emulator:
flutter run --dart-define=EH_API_URL=http://10.0.2.2:8000
# Release builds for the stores (signing, CI, store upload): ../docs/MOBILE_RELEASE.md
flutter build apk --release --split-per-abi
flutter build appbundle --release
```

`EH_API_URL` is the API server address (`/api` is added). Without it, debug builds use `http://localhost:8000/api` and release builds use the staging API `https://stageapi.health.demosites.co.in/api` (`lib/data/services/api_client.dart`, `resolveApiBase`). The older `--dart-define=API_BASE=http://host:port/api` still works. Use `--no-web-resources-cdn` so the web build carries its own CanvasKit and does not download it from gstatic.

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
  domain/format.dart             short date/time words for API timestamps (hm, dayMonth, timeOrDay)
  device/                        one interface per phone feature + its web/test simulation:
                                 pose.dart (PoseTracker, angle + rep maths), speech.dart, document_camera.dart
                                 (photo checks), push.dart, app_lock.dart; devices.dart picks native/ or simulated
  data/local/                    drift database: tables + generated app_database.g.dart
  data/models/                   local-store models (OutboxRecord, CachedResponse)
  data/services/                 ApiClient (http, bearer token), LocalStore (SQLite via drift; memory on web),
                                 Outbox (offline queue), SyncService, AppState, DeviceRegistration, locator
  data/repositories/             one repository per module on one base (repository.dart): fetch (live → saved copy → demo),
                                 act (send or outbox), postOrQueue, attempt; JsonX helpers (s/i/d/b/l/m)
  ui/core/                       theme (EhColors, EhModule), i18n (L, context.tr / n / date),
                                 widgets (ModulePage hero, TaskCard, StatusChip, ProgressRing, CameraStage…)
  ui/features/<module>/views/    the screens; app.dart loads each module's views as a deferred library (smaller first download on web)
test/                            i18n, repositories, outbox flush + response cache (drift in memory), screen smoke tests
assets/fonts/                    Anek Latin, Anek Bangla, Hind Siliguri, Hind (bundled, works offline)
```

## What's wired to the API

All reads call the endpoints in `docs/api/*.md`. When there's no token, or the call fails, the read falls back to demo data.

- **Platform**: `/auth/request-code`, `/auth/verify`, `/auth/me`, `/platform/devices` POST/DELETE, `/platform/staff-home`, `/platform/alerts` (+read, read-all), `/platform/me/settings` GET/PUT, `/platform/family-home` (+all-fine), `/platform/tasks` (the claims "paper is faint" task).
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
| `outbox_entries` | Actions waiting to be sent: id, module, method, path, JSON body, label, created_at, attempts, last_error, status (`pending`/`failed`), next_attempt_at, local_ref, user_id |
| `cached_responses` | The latest server answer per endpoint key (path + sorted query), with fetched_at |
| `local_refs` | Server ids for things created offline (local ref → server id) |

- **Reads** (`Repository.fetch`): live answer → saved on the phone. If the server can't be reached (network error or 5xx), the screen shows the saved copy, with a small "Saved copy 10:42" pill at the top. Only if there is no saved copy does it show bundled demo data ("Sample"). A 4xx answer is the server's word and is not covered up by a saved copy. Saved answers are cleared on sign-out.
- **Writes** wait in the outbox. `Outbox.flush` sends them oldest first:
  - no network → stop, back off (10 s, 20 s, 40 s … up to 15 min);
  - 5xx / 404 / 405 / 429 → back off that item and hold the rest of its module so order is kept; other modules carry on;
  - other 4xx → marked **failed** (shown in red with the error; "Send now" retries it, the bin removes it);
  - 8 tries → marked failed.
- **When it syncs** (`SyncService`, started in `main.dart`): when connectivity comes back (`connectivity_plus`), when the app returns to the foreground, every minute while open (only items whose back-off has passed), and on pull-to-refresh or "Send now" (these skip the back-off).
- **While the app is closed** (`BackgroundSync`, `lib/data/services/background_sync*.dart`, package `workmanager`): Android runs a periodic WorkManager job every 15 min (the minimum) when a network is connected; iOS runs a `BGAppRefreshTask` (`com.euphoriainfotech.health.outboxSync`, listed in `Info.plist` `BGTaskSchedulerPermittedIdentifiers` with background modes `fetch` + `processing`, and registered in `AppDelegate.swift`; iOS decides when it actually runs). The background isolate opens the same drift database, reads the stored sign-in (`eh.token`, `eh.user`) and calls the normal `Outbox.flush` for that person only (`backgroundFlush`; back-off respected). Web and tests use `NoBackgroundSync`. The app and the background task can run at the same moment: each item is claimed with one atomic SQLite update (`claimOutbox`, status `sending`, 2-minute lease) before it is sent, so it is never sent twice; a claim left by a crashed sender is picked up after the lease ends.
- **Shared phones**: each item is tagged with the id of the person who queued it (`user_id`, schema v2). It is only shown and sent while that person is signed in; on sign-out it stays on the phone (never sent under someone else) and goes out when they sign in again. Items from before v2 (no user id) are **never sent on their own**: the Outbox card shows them as "From before the update: N" with "Send as me" (tags them with the signed-in person, then they sync normally) and "Discard" (after a confirm), for each item or all at once (`Outbox.legacy`, `adoptLegacy`, `discardLegacy`).
- **Indicator**: the Outbox card (Work and Me) shows "N waiting to send" and "N not sent", and every screen shows a small "N waiting to send" pill while anything waits.
- **Physio offline**: a session started offline queues "create session" first; its sets and "done" are queued with the path `/physio/me/sessions/@ref:<local ref>`. When the session is created, the server's id replaces the token and the sets follow, in order.
- **Migration**: on first start, any outbox entries from the old shared_preferences version (`eh.outbox`) are moved into SQLite (untagged, so they show as "From before the update") and the old key is removed.
- **Web build** (demo/screenshots) and widget tests use `MemoryLocalStore` (same interface, nothing kept after reload). The conditional import is in `local_store.dart`.
- `sqlite3_flutter_libs` is not needed: it is end-of-life, and `sqlite3` 3.x (used by drift 2.36) bundles SQLite for Android/iOS through build hooks.
- After changing tables: `dart run build_runner build` (regenerates `app_database.g.dart`; `build.yaml` limits drift to `lib/data/local`), bump `schemaVersion` and add a migration.

## Phone features: real vs simulated

Each feature is one interface in `lib/device/`. `createDevices()` (`devices.dart`, conditional import) uses the real plugins on Android/iOS (`lib/device/native/`) and the simulations on web and in `flutter test`, so the same screens and maths run everywhere.

| Feature | Android / iOS | Web build and tests |
|---|---|---|
| Physio pose (A03, A04, A09) | Front camera (`camera`) → `google_mlkit_pose_detection` on the phone. Landmarks → joint angle per exercise (`Joint.forExercise(key)`: knee, hip, shoulder, elbow, ankle; side from the programme or the better-seen side) → `RepCounter` (smoothing + hysteresis: a rep starts at 85 % of the target angle, counts on return below 35 %; peak and hold per rep). "In view" = needed landmarks seen with ≥ 0.5 confidence inside the frame; 3 s out of view stops counting and opens A09. Aqua lines are drawn from the landmarks. Only numbers are uploaded. | `SimulatedPoseTracker` moves the measured joint of a drawn seated figure through the same maths |
| Scribe speech (A03) | `speech_to_text` with `onDevice: true` (never falls back to a cloud recogniser, so "Runs on this phone" stays true); live caption, one segment per final result, tagged with the speaker chosen on the big **Doctor / Patient** toggle (default Doctor; tap anywhere on it to switch — no typing), Bengali / English / Hindi chosen on screen. Segments (text only) go to `/scribe/consultations/{id}/segments` on stop, or the `upload` outbox item offline. If the phone has no offline model for the language the screen says so. | `SimulatedSpeech` plays the sample lines (same toggle) |
| Claims photo (A02, A03, A07) | Back camera photo, then a phone check on a 320 px grey copy: Laplacian variance (blur), mean brightness (light), bright page with a dark margin on all sides (edges). Failing → A07 with the failed checks; passing → A03, then the real JPEG is uploaded (the server checks again). | Drawn stand-in; tap the picture to switch good/bad |
| Push (Elder Care fall alerts) | `firebase_messaging` when Firebase config is present; fall alerts (`data: {module: eldercare, kind: fall, alert_id}`) show as urgent local notifications (`flutter_local_notifications`, channel `fall_alerts`), also from a closed app; a tap opens `/eldercare/alert/{id}` (or `data.route`). `DeviceRegistration` sends `POST /platform/devices {platform, push_token, app_version, app_lock_enabled}` on sign-in, token refresh and app-lock change (through the outbox when offline; a new token's device replaces the old one) and `DELETE /platform/devices/{id}` on sign-out. | Off |
| App lock (A06/A07 switch) | `local_auth` (fingerprint, face, or the phone PIN) on start and after 2 min in the background, while the setting is on and someone is signed in. | Never locks |

`record` was not added: on-device recognition already holds the microphone, and audio is never stored or uploaded.

## Native setup

App id `com.euphoriainfotech.health` on both platforms, name "Euphoria Health", version from `pubspec.yaml`. Release builds, signing, CI (`.github/workflows/mobile-release.yml`, `codemagic.yaml`) and store upload: [docs/MOBILE_RELEASE.md](../docs/MOBILE_RELEASE.md).

- **Android**: minSdk 24 (ML Kit, local_auth), core library desugaring (local notifications), `MainActivity` (`com.euphoriainfotech.health`) is a `FlutterFragmentActivity` (local_auth). Permissions in `AndroidManifest.xml`: `INTERNET`, `ACCESS_NETWORK_STATE`, `CAMERA`, `RECORD_AUDIO`, `POST_NOTIFICATIONS`, `USE_BIOMETRIC` (WorkManager merges its own). Release builds: R8 + resource shrinking (`android/app/proguard-rules.pro`), HTTPS only (`res/xml/network_security_config.xml`; debug builds allow http), no cloud backup of app data. Signing: `android/key.properties` (gitignored):

  ```bash
  keytool -genkey -v -keystore android/upload-keystore.jks -storetype JKS -keyalg RSA -keysize 2048 -validity 10000 -alias upload
  printf 'storeFile=upload-keystore.jks\nstorePassword=...\nkeyAlias=upload\nkeyPassword=...\n' > android/key.properties
  ```

  Without `key.properties` release builds are signed with the debug key (Gradle prints a warning; Play rejects them).
- **Icons and splash**: adaptive launcher icon (`res/mipmap-anydpi-v26`, vector gradient background + pulse foreground + monochrome), legacy PNGs, Android 12+ splash (`values-v31`), iOS AppIcon and LaunchImage, store icons in `store/`. The PNGs are drawn from the logo by `python3 tool/make_icons.py .` (Pillow).
- **iOS**: bundle id `com.euphoriainfotech.health`, deployment target 15.5 (ML Kit; `ios/Podfile` `platform :ios, '15.5'`). App Transport Security allows HTTPS only (plus local network for development). `Info.plist` has camera, microphone, speech recognition and Face ID usage strings, the `remote-notification`, `fetch` and `processing` background modes, and the background sync task id. Test background sync in Xcode with `e -l objc -- (void)[[BGTaskScheduler sharedScheduler] _simulateLaunchForTaskWithIdentifier:@"com.euphoriainfotech.health.outboxSync"]`. Run `pod install` in `ios/` after `flutter pub get`.
- **Firebase (push)** — optional; without it the app runs with push off:
  1. Create a Firebase project, add the Android app `com.euphoriainfotech.health` and the iOS bundle id `com.euphoriainfotech.health`.
  2. Put `google-services.json` in `android/app/` (the Gradle file applies the Google services plugin only when this file exists).
  3. Put `GoogleService-Info.plist` in `ios/Runner/` (add it to the Runner target in Xcode), enable Push Notifications and Background Modes → Remote notifications, and upload the APNs key in Firebase.
  4. Send fall alerts as high-priority data messages: `{module: "eldercare", kind: "fall", alert_id, title, body}`.
- **On-device speech**: Android needs the offline speech pack for the language (Settings → Google → Speech); iOS 13+ downloads on-device models per language (Bengali may not be available on all iOS versions).

## Next steps

- Offline storage: typed tables for the 51 "Synced to app" tables. Claims photos taken offline are queued without the image (the outbox holds JSON only).
- Real phone dialling on web uses `tel:`.
