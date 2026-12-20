# Releasing the Euphoria Health phone app

The Flutter app lives in `mobile/`. One code base gives the Android app (Google Play) and the iOS app (App Store).

| | Android | iOS |
|---|---|---|
| App id | `com.euphoriainfotech.health` | `com.euphoriainfotech.health` |
| Name on the phone | Euphoria Health | Euphoria Health |
| Version | `version:` in `mobile/pubspec.yaml` (`1.0.0+1` → versionName 1.0.0, versionCode 1) | same (CFBundleShortVersionString 1.0.0, CFBundleVersion 1) |
| Lowest OS | Android 7.0 (API 24) | iOS 15.5 |
| API server | `--dart-define=EH_API_URL=https://…` (default for release builds: `https://stageapi.health.demosites.co.in`) | same |

Builds run on GitHub Actions (`.github/workflows/mobile-release.yml`) or Codemagic (`codemagic.yaml`). iOS can only be built on a Mac, so use one of these for iOS.

## 1. Which server the app talks to

The app calls `<EH_API_URL>/api/...`. `EH_API_URL` is the server address; `/api` is added if missing.

- Release builds with no `EH_API_URL` use the staging API `https://stageapi.health.demosites.co.in` (the `API_ADDRESS` site in `deploy/staging/Caddyfile`, which forwards everything to the API container; the API serves `/api/...`).
- Debug builds default to `http://localhost:8000/api`. On the Android emulator use `--dart-define=EH_API_URL=http://10.0.2.2:8000`.
- Release builds only allow HTTPS (Android `network_security_config.xml`, iOS App Transport Security). Debug Android builds also allow plain http.
- For production, build with `--dart-define=EH_API_URL=https://<production api host>`, or set the `api_url` input when you run the GitHub workflow.

## 2. Android

Build machine: JDK 17 or newer, Flutter 3.50.3, Android SDK with `platforms;android-37` (androidx.core 1.19 from the plugins needs compileSdk 37; targetSdk stays 36), `build-tools;36.0.0`, `ndk;28.2.13676358` and CMake 3.22.1 (Gradle installs the last two itself once the SDK licences are accepted: `yes | flutter doctor --android-licenses`).

### 2.1 Create the upload keystore (once, keep it safe)

```bash
keytool -genkey -v -keystore upload-keystore.jks -storetype JKS \
  -keyalg RSA -keysize 2048 -validity 10000 -alias upload
```

Keep `upload-keystore.jks` and its passwords in your password manager. If you lose them, Google Play support has to reset the upload key.

Turn on **Play App Signing** when you create the app in Play Console (the default). Google then holds the final signing key, and this keystore is only the *upload* key.

### 2.2 Build on your own computer

1. Copy the keystore to `mobile/android/upload-keystore.jks`.
2. Create `mobile/android/key.properties` (it is gitignored, never commit it):

   ```properties
   storeFile=upload-keystore.jks
   storePassword=<store password>
   keyAlias=upload
   keyPassword=<key password>
   ```

   `storeFile` is relative to `mobile/android/`, or an absolute path.
3. Build:

   ```bash
   cd mobile
   flutter build apk --release --split-per-abi --dart-define=EH_API_URL=https://stageapi.health.demosites.co.in
   flutter build appbundle --release --dart-define=EH_API_URL=https://stageapi.health.demosites.co.in
   ```

   Outputs: `build/app/outputs/flutter-apk/app-{arm64-v8a,armeabi-v7a,x86_64}-release.apk` and `build/app/outputs/bundle/release/app-release.aab`. Copy them to `mobile/dist/` (gitignored) if you want them in one place.

Without `key.properties` the release build still works but Gradle prints **"this RELEASE build is signed with the DEBUG key"**. Such APKs install on phones for testing, but Google Play rejects them.

Release builds use R8 (code shrinking and obfuscation) and resource shrinking. Plugin keep rules are in `mobile/android/app/proguard-rules.pro`. Upload `build/app/outputs/mapping/release/mapping.txt` with each release in Play Console so crash reports are readable (the workflow keeps it in the artifact).

### 2.3 GitHub secrets for Android

In GitHub → repository → Settings → Secrets and variables → Actions → New repository secret:

| Secret | Value |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | `base64 -w0 upload-keystore.jks` (macOS: `base64 -i upload-keystore.jks`) |
| `ANDROID_STORE_PASSWORD` | the store password |
| `ANDROID_KEY_PASSWORD` | the key password |
| `ANDROID_KEY_ALIAS` | `upload` |

Then Actions → **Mobile release** → Run workflow (or push a tag `v1.0.0`). The `android-<version>` artifact holds the three APKs, the `.aab` and `mapping.txt`.

### 2.4 Google Play: internal testing

1. Create a Google Play developer account (one-off fee) at play.google.com/console. An organisation account needs a D-U-N-S number.
2. **Create app** → name "Euphoria Health", app, free. Accept the declarations.
3. Fill in **App content** (privacy policy, data safety, health apps declaration, target audience 18+, ads: none) — see section 4.
4. **Testing → Internal testing → Create new release** → upload the `.aab` → add release notes → **Review release → Start rollout**.
5. **Testers** tab: create an email list (up to 100 people), copy the opt-in link and send it to testers. They install from the Play Store link.
6. When ready, promote the same release to Closed → Open → Production. New personal developer accounts must run a closed test with at least 12 testers for 14 days before production.

To side-load without Play: send testers `app-arm64-v8a-release.apk` (almost all current phones; `armeabi-v7a` for old 32-bit phones). They must allow "Install unknown apps".

## 3. iOS

### 3.1 Apple accounts (once)

1. Enrol in the **Apple Developer Program** (developer.apple.com/programs, yearly fee). For a company account you need a D-U-N-S number.
2. Certificates, Identifiers & Profiles → **Identifiers → +** → App IDs → App → Bundle ID `com.euphoriainfotech.health` (explicit). Tick **Push Notifications** if you will use Firebase push.
3. **Certificates → +** → **Apple Distribution**. Create the CSR in Keychain Access on a Mac (Certificate Assistant → Request a Certificate From a Certificate Authority), upload it, download the `.cer`, double-click it, then in Keychain Access export the certificate *with its private key* as `dist.p12` with a password.
4. **Profiles → +** → **App Store Connect** → App ID `com.euphoriainfotech.health` → the distribution certificate → name it e.g. "Euphoria Health App Store" → download `.mobileprovision`.
5. App Store Connect (appstoreconnect.apple.com) → **Apps → +** → New App → iOS, name "Euphoria Health", bundle ID `com.euphoriainfotech.health`, SKU `euphoria-health`.
6. App Store Connect → Users and Access → **Integrations → App Store Connect API → +** → name "CI", access **App Manager** → download `AuthKey_XXXXXXXXXX.p8` (only downloadable once). Note the **Key ID** and **Issuer ID**.

### 3.2 GitHub secrets for iOS

| Secret | Value |
|---|---|
| `IOS_P12_BASE64` | `base64 -i dist.p12` |
| `IOS_P12_PASSWORD` | the `.p12` export password |
| `IOS_PROVISION_PROFILE_BASE64` | `base64 -i Euphoria_Health_App_Store.mobileprovision` |
| `APPSTORE_API_KEY_ID` | Key ID from step 6 |
| `APPSTORE_ISSUER_ID` | Issuer ID from step 6 |
| `APPSTORE_API_KEY` | the full text of `AuthKey_XXXXXXXXXX.p8` (including the BEGIN/END lines) |

What the `ios` job does:

- No signing secrets → `flutter build ios --no-codesign`, uploads `Runner-unsigned.app.zip` (proves the project compiles; cannot be installed).
- With the certificate and profile → imports them into a temporary keychain, writes `ios/Flutter/Signing.xcconfig` (manual signing; gitignored, included by `Release.xcconfig`) and an `ExportOptions.plist` (method `app-store-connect`), runs `flutter build ipa` and uploads the `.ipa`.
- With the API key too, and the run was started from a `v*` tag or with **Upload to TestFlight** ticked → `xcrun altool --upload-app` sends the IPA to App Store Connect.

### 3.3 TestFlight

1. After the upload, App Store Connect → the app → **TestFlight**. The build shows "Processing" for 5–30 minutes.
2. Answer the export compliance question if asked (the app declares `ITSAppUsesNonExemptEncryption = NO`: it only uses standard HTTPS).
3. **Internal testing**: add up to 100 App Store Connect users; they install with the TestFlight app straight away.
4. **External testing**: create a group, add the build, fill "What to test" and the beta review contact; the first build goes through a short Beta App Review. Then share the public link.

### 3.4 Building on a Mac by hand

```bash
cd mobile
flutter pub get
cd ios && pod install && cd ..
open ios/Runner.xcworkspace   # Runner → Signing & Capabilities → choose your Team (automatic signing)
flutter build ipa --release --dart-define=EH_API_URL=https://stageapi.health.demosites.co.in
# Upload build/ios/ipa/*.ipa with the Transporter app, or:
xcrun altool --upload-app --type ios -f build/ios/ipa/*.ipa --apiKey <KEY_ID> --apiIssuer <ISSUER_ID>
```

Push notifications also need: Signing & Capabilities → + Push Notifications, `GoogleService-Info.plist` in `ios/Runner/`, and the APNs key uploaded in Firebase (see `mobile/README.md`, "Native setup").

### 3.5 Codemagic instead of GitHub Actions

`codemagic.yaml` has `android-release` and `ios-release` workflows (triggered by `v*` tags or by hand). In Codemagic: add the repo; Team settings → Code signing identities → upload the Android keystore as **euphoria_upload**, and let Codemagic fetch the iOS certificate/profile for `com.euphoriainfotech.health`; Integrations → App Store Connect → add the API key as **euphoria_asc**; optionally an environment group **google_play** with `GCLOUD_SERVICE_ACCOUNT_CREDENTIALS` (a Play Console service account JSON) to publish the AAB to the internal track.

## 4. Store listing checklist

Both stores:

- [ ] App name "Euphoria Health"; short description (80 chars) and full description.
- [ ] Icon: `mobile/store/play-icon-512.png` (Play, 512×512) and `mobile/store/app-store-icon-1024.png` (App Store, 1024×1024, no transparency). Regenerate all icons with `python3 mobile/tool/make_icons.py mobile` (Pillow).
- [ ] Screenshots: phone (Play: 2–8, 16:9 or 9:16; App Store: 6.9" iPhone 1320×2868 and 13" iPad 2064×2752 since the app supports iPad).
- [ ] Play feature graphic 1024×500.
- [ ] **Privacy policy URL** — must be a public web page, e.g. `https://<site>/privacy`. It must name the hospital/Euphoria Infotech as data controller and describe the data below.
- [ ] Support URL / email, and a demo account for reviewers: phone `9000000000`, code `123456` (works while the staging server runs with `EH_ENV=dev`). Put it in Play "App access" and App Store "Sign-In Information".
- [ ] Category: Medical. Fill the content rating questionnaire (no violence, gambling or user-to-user chat with strangers). Play target audience: 18+.
- [ ] Play **Health apps declaration**: the app handles health records and medical/clinical info for a hospital's staff and patients; it is not a medical device.

### What the app collects (for Play "Data safety" and App Store "App Privacy")

| Data | Collected (sent to the server)? | Why | Notes |
|---|---|---|---|
| Phone number | Yes | Sign-in (one-time code by SMS) and account | Linked to the user. Required. |
| Name, user id, role | Yes (from the server) | Account management | Linked. |
| Health info: lab reports, medicines, care plan, check-in answers, pain/difficulty scores, exercise repetitions, Elder Care alerts | Yes | App functionality | Linked, sensitive. Physio sends counts and angles only, never video. |
| Photos (Claims document photos taken by ward nurses) | Yes | App functionality | Only the final photo of a document is uploaded. |
| Camera frames for Physio pose tracking | **No** | Counting repetitions | Processed on the phone (ML Kit); never stored or sent. Declare camera use but not collection. |
| Audio (Scribe) | **No** | Doctor's consultation note | Speech is turned into text on the phone; only the text transcript is sent. The text is health info (above). |
| Device id / push token, app version, app-lock setting | Yes | Push notifications, device list | Linked. |
| Location, contacts, advertising id, browsing history, financial info | No | — | — |
| Crash logs / analytics | No (no analytics SDK in the app) | — | Update this row if you add Crashlytics. |

Answers for Play Data safety:

- Is all user data encrypted in transit? **Yes** (HTTPS only in release builds).
- Can users ask for their data to be deleted? **Yes** — through the hospital (give the email/process in the privacy policy). Play also requires an account-deletion web link.
- Data shared with third parties? **No** (Firebase Cloud Messaging only delivers notifications; Google treats it as a service provider).
- Data collected is **required** for the app to work, and **not** used for ads.

App Store App Privacy: "Data Linked to You" → Contact Info (phone number, name), Health & Fitness (health, fitness), User Content (photos), Identifiers (user id, device id). Tracking: **No**.

The app turns off Android cloud backup and device-to-device transfer of its data (`allowBackup=false`, `data_extraction_rules.xml`) so health data and the sign-in token stay on the phone.

## 5. Version bump procedure

1. Edit `version:` in `mobile/pubspec.yaml`: `MAJOR.MINOR.PATCH+BUILD`, e.g. `1.0.1+2`.
   - The build number (after `+`) must go up for **every** upload to Play or App Store Connect, even for a re-upload of the same version name.
   - Split APKs add 1000×ABI to the versionCode automatically (arm64 build of `+2` is 2002); the AAB uses the plain number.
2. Commit, then tag and push: `git tag v1.0.1 && git push origin v1.0.1`. The tag starts the **Mobile release** workflow (and Codemagic, if set up).
3. Download the artifacts, upload the AAB to Play internal testing; the iOS build goes to TestFlight automatically when the App Store Connect key secrets are set.
4. Note the release in `docs/STATUS.md`.

## 6. Permissions the app asks for

| Android | iOS | Used by |
|---|---|---|
| `INTERNET`, `ACCESS_NETWORK_STATE` | — | API calls, offline outbox sync |
| `CAMERA` | `NSCameraUsageDescription` | Physio pose tracking (on-device), Claims document photos |
| `RECORD_AUDIO` | `NSMicrophoneUsageDescription`, `NSSpeechRecognitionUsageDescription` | Scribe speech-to-text (on-device) |
| `POST_NOTIFICATIONS` | notification prompt at run time | Push, Elder Care fall alerts |
| `USE_BIOMETRIC` | `NSFaceIDUsageDescription` | App lock |
| WorkManager's `WAKE_LOCK`, `RECEIVE_BOOT_COMPLETED` (merged from the library) | Background modes `fetch`, `processing` (+ `remote-notification` for push) | Background outbox sync every 15 min |
