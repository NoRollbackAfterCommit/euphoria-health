# Euphoria Health app — working manual

For the person who demos and tests the app. It covers the Android phone app and how its data shows on the web portal. Last updated 31 Dec 2026 (app version 1.0.1).

## 1. Getting started

### Install the app (Android)

1. Get the file `app-arm64-v8a-release.apk` from the team. This works on almost every current phone. Very old 32-bit phones need `app-armeabi-v7a-release.apk`.
2. Open the file on the phone.
3. If Android asks, allow "Install unknown apps" for the app you opened it from (Files, Chrome or WhatsApp).
4. Tap Install, then Open.
5. When you install a newer APK, install it over the old one. You stay signed in.

The app is called "Euphoria Health". Android 7 or newer is needed.

### The server it talks to

- The test (release) app talks to the staging server: **https://stageapi.health.demosites.co.in**.
- The web portal reads the same database. What the app sends shows on the portal.
- The phone needs internet to send data. Without internet it saves work and sends it later (see section 5).

### Sign in

1. On the first screen, choose a language: Bengali, English or Hindi. Tap Continue.
2. Enter the 10-digit phone number (no +91, the app adds it).
3. Tap to get the code.
4. Enter the 6-digit one-time code.
   - On staging the demo code is **123456**. It always works on staging.
   - A real SMS code is sent once the production server is switched on. A code lasts 5 minutes. You can ask for a new one after 30 seconds.
5. Staff land on the staff home. Patients and family land on the family home.

Shortcut: on the first screen, tap **Demo logins** (top right). One tap signs in as a demo person with code 123456.

If the server cannot be reached, the demo phones still sign in as an "Offline demo". Every screen then shows sample data. Nothing from an offline demo reaches the portal.

### Language, text size and app lock

Open **Me** (bottom bar), then **Settings**.

| Setting | What it does |
|---|---|
| Language | Bengali, English or Hindi. Most patient screens also have a language switch at the top. |
| Text size | Small, Medium, Large, Extra large. Changes text across the app. |
| App lock | Asks for fingerprint, face or the phone PIN when the app opens, and after 2 minutes away. |
| What you agreed to | Shows the consents (lab reports, aftercare calls, exercise camera). |

Settings are saved to the server too.

## 2. Which account to use

All demo accounts use the code **123456** on staging.

| Phone | Person | Role | What they see in the app |
|---|---|---|---|
| 9100000001 | Mitali Das | Patient (Bengali first) | Family home, My reports, Recovery plan, aftercare check-in, **Physio exercises** |
| 9100000002 | Ritwik Das | Family (Mitali's son, grandson of Gopal Biswas "Dadu") | Family home, Elder Care (Dadu's home), family reports |
| 9000000014 | Debjani Mitra | Physiotherapist | Staff home; Work > Physio = record a new exercise. Main work is on the web portal. |
| 9000000007 | Sr. Lipika Mondal | Ward nurse | Claims: photograph documents |
| 9000000008 | Rina Banerjee | Care coordinator | Aftercare callbacks |
| 9000000010 | Dr. Arindam Bose | Doctor | Scribe |
| 9000000012 | Sr. Rupa Saha | Infection control nurse | Infection Watch |
| 9000000004 | Dr. Mousumi Chatterjee | Pathologist | Held lab results |
| 9000000000 | Demo Admin | Every staff role | All staff modules. **No patient data.** |

### Test patient features with the patient account

**Physio exercises, a patient's reports and aftercare check-ins belong to a patient. Test them with 9100000001 (Mitali Das).**

- The admin account (9000000000) is staff. It has no exercise programme, no reports and no check-ins of its own.
- On patient screens, admin sees sample data or an empty list.
- In Physio, an account with no exercise plan sees an amber **Practice routine** notice on Today's exercises. The end screen shows a **Practice only** card, and the end button reads **Finish practice**.
- Practice and sample data stay on the phone. They never reach the portal. This is why an admin test shows "no changes" on the portal.

### The "Live" and "Sample" marker

Most screens have a small dot at the top:

| Marker | Meaning |
|---|---|
| Live | Data came from the hospital server. Actions are sent to the server. |
| Sample | Data bundled in the app, for demos. Nothing is sent. |
| Saved copy 10:42 | The server could not be reached. You see the last server data from 10:42. |
| N waiting to send | N actions are saved on the phone and will be sent when online. |

On the web portal, a **Demo hospital** label shows on hosted staging and demo servers. It means the hospital, staff and patients are sample records. The data is still live and actions are saved. The label is hidden on a hospital's own server.

## 3. Module by module

The bottom bar for patients and family: **Home, Reports, Plan, Exercise, Home news**. For staff: **Home, Work, Alerts, Me**. Staff open modules from **Work** (tiles marked "For you" match their role).

### Home (everyone)

- **Family home** (patient, family): greeting, a new report card, today's exercises card, and tiles for My plan, Check-in, Home care, Reports, Family and Me. Family members can mark "All fine" for Dadu's home.
- **Staff home**: tasks for today in three tabs, Now, Later today and Done, plus "Scan a document".
- **Alerts** (staff): all alerts, unread and urgent. "Mark all as read".
- **Me**: who is signed in (Signed in / Offline demo), Settings, Family, sign out. Staff also see the Outbox card here.

### Lab Reports

Patient and family:
1. Open **Reports**. New reports are on top.
2. Tap a report to see **Report explained**: tests outside range first, then tests in range.
3. Tap **Listen** to hear the explanation.
4. Tap a test to see its normal range and trend. Tap **Questions and answers** for approved answers.
5. **Show doctor** makes a link to share (WhatsApp or copy). You can see who opened it and close the link.
6. **Family** (from Home): add a member by phone. They confirm with a code before they see reports.

Staff (pathologist): Work > Lab Reports opens **Held results**. Critical values wait here. Open one and release it.

### Claims (ward nurse)

1. Work > Claims shows documents to photograph for each patient.
2. Tap one, take the photo with the back camera.
3. The phone checks blur, light and page edges. If it fails, "Photo could not be read" says why. Take it again.
4. If it passes, check the photo and send. The server checks again.
5. Claim progress and "A query needs one document" tasks show what the insurer still needs.

### Aftercare

Patient:
1. **Check-in** (Home): answer a few questions, one per screen. Tap "Hear the question" to listen.
2. When done, "All answers received". A nurse reads the answers.
3. **Plan**: today's medicines (tap Taken), next doctor visit, warning signs and "Call emergency".
4. If the hospital missed you: "We could not reach you today". Choose a time for a call back.

Staff (care coordinator): Work > Aftercare shows **Callbacks**. Open a task, call the patient, then record the outcome.

### Scribe (doctor)

1. Work > Scribe shows today's patients.
2. **Ask before you record**: read the consent to the patient. Recording starts only after they agree.
3. Record the consultation. Tap the big Doctor / Patient switch for who is speaking. Speech is turned into text on the phone; audio is not kept.
4. **Check the note**, then **Check medicines**.
5. **Sign and share**: send a Bengali summary to the patient's phone or print it.

### Infection Watch (infection control nurse)

1. Work > Infection Watch shows alerts to review and decided ones.
2. Open a **Possible cluster**. Do the ward round checklist.
3. Decide: "Confirm and tell the team" or "Dismiss with this reason" (choose a reason first).
4. **Tell the team**: check the message, edit if needed, then send.

### Physio

Patient (Mitali Das): **Exercise** tab. Today's exercises, the session on camera, My progress, and messages from the physiotherapist. Full steps in section 4.

Staff (physiotherapist): in the app, Work > Physio opens **Record an exercise**. Everything else (patients, progress, prescribing, approving) is on the web portal.

### Elder Care (family)

Signed in as Ritwik Das (9100000002):
1. **Home news** tab: how Dadu's home is today, from the sensors.
2. A fall alert opens "Dadu may have fallen": **Call Dadu** or **Tell next** (the next person on the list). The alert timeline shows who did what.
3. Also: yesterday's summary, medicines ("Call Dadu to remind him"), people to alert (drag to change order), and sensors with battery help.

## 4. Physio in detail

### What it does

The phone's front camera watches the patient do each exercise. On the phone it finds body points, draws a stick figure over the body and measures the joint angle. It counts repetitions. Only numbers are sent: angles, repetition counts, hold time and the pain score. **No video is stored or sent.**

### Before you start

| Check | How |
|---|---|
| App version | 1.0.1 or newer (Settings > Apps > Euphoria Health shows the version). |
| Account | Signed in as **Mitali Das, 9100000001**. The Exercise tab shows "Live" and no "Practice routine" notice. |
| Internet | On, so results go to the physiotherapist straight away. |
| Phone position | Stand the phone upright against something on a table. Front camera (screen) facing you. |
| Distance | 2 to 2.5 m away. Your **whole body** must be in the picture, feet included. |
| Side view | For knee and leg exercises, the camera sees you from the side. |
| Light | Room light on. Avoid a bright window behind you. |
| During | Do not move the phone. |

Camera position for each exercise in Mitali's programme (set by the physiotherapist on the portal):

| Exercise | Camera position |
|---|---|
| Seated knee bend | Side, hip height, 2 m away |
| Straight leg raise | Side, floor level, 2.5 m away |
| Heel slide | Side, bed height, 2 m away |

From version 1.0.1, step 2 of the "Set up your phone" screen shows the camera position for the exercise, as in the table above. If the physiotherapist has not set one, it says to step back about 2 metres.

### Step by step

1. **Today's exercises** (Exercise tab). You see each exercise with a moving figure, its sets and repetitions, and a "Changed" tag if the physiotherapist changed it. A message card shows if the physiotherapist sent a new message.
2. Tap **Start**.
3. **Set up your phone**. Watch the moving figure: it shows the whole movement. Tap the figure to stop or start it. **Share the moving picture** sends the animation as a GIF (WhatsApp or print). Follow the 3 steps, then tap **The phone is set up**.
4. **Are you in view?** The camera opens. A label says what it sees:
   - "Looking for you…"
   - "Feet not in view" or "Part of you is out of view": step back or fix the phone.
   - "Whole body in view": the green **Start the exercise** button turns on.
5. **The exercise screen**:
   - The live camera picture with the stick figure (aqua lines) on your body.
   - A **Live camera** sign shows the camera is following you. An amber "Camera starting…" shows while it opens or reopens.
   - The big number top left is the joint angle now, for example "85° knee bend".
   - A small moving figure top right shows the movement to copy.
   - The label at the bottom: "A little more" (keep going) or "Good, hold it" (you reached the target; hold).
   - The ring at the bottom counts repetitions: "times done", "10 in all".
   - **Pause** stops counting. **Go on** carries on.
   - The camera button (crossed camera) means "Camera cannot see me".
   - If you are out of view for 3 seconds, counting stops and the camera problem screen opens.
6. When all repetitions of a set are counted, the set is sent and **Take a short rest** opens: a 20-second countdown. Tap **Start now** to skip it, or **That's all for today** to finish early.
7. The next set or the next exercise starts. Repeat.
8. **Exercises done**: you see the minutes, the best angle and the repetitions counted.
   - Choose **How much pain now?** (0 to 10).
   - Choose **How did the exercises feel?** Easy, Fine or Very hard.
   - Tap **Send to Debjani Mitra**.
   - The screen then says whether the session was **sent to the physiotherapist** or is **saved and waiting to send** (no internet). Waiting items go out on their own when the phone is back online.
   - If the pain is high, the physiotherapist gets a task.
9. **My progress** opens: days done this week, the knee bend each week against the goal, and the next review day.

With an account that has no exercise plan (for example admin), Today's exercises shows an amber **Practice routine** notice, the end screen shows a **Practice only** card, and the button reads **Finish practice**. Practice is not sent.

### Camera problem screen

"The camera cannot see you". Counting has stopped, and what you did is saved.
- Step a little further from the phone.
- Stand the phone up straight.
- Switch on the room light.
- Tap **Look again** to go back, or **Do it later**. If some sets were already done, **Do it later** opens the end screen: give the pain score and tap Send, and the session is sent as "ended early" with the sets done so far.

### Fixed in version 1.0.1

In earlier builds, after "Start the exercise" the camera picture and stick figure froze on the last picture from "Are you in view?". Nothing was counted or sent. Version 1.0.1 hands the camera over properly between screens:
- The picture keeps moving and the stick figure follows you.
- The **Live camera** sign shows the camera is following.
- The end screen tells you if the session was sent or is waiting to send.

Install version 1.0.1 or newer before testing. If the picture still does not move, see section 6.

### What is sent, and when

| What | When |
|---|---|
| Session start time | When you tap Start |
| Each set: repetition number, peak angle, hold time, within limits or not | At the end of each set |
| Pain score (0–10), how it felt, completed or partial | When you tap Send to Debjani Mitra |
| Video or pictures | **Never** |

If the phone is online, each item is sent at once. If not, it waits in the outbox and is sent in order when the phone is back online.

### Check it on the web portal

1. Open the web portal in a browser (the staging portal address from the team).
2. Sign in with phone **9000000014** (Debjani Mitra, physiotherapist) or **9000000000** (Demo Admin), code 123456.
3. Open **Physio**. The first tab is **Patients**.
4. The top panel "Needs a person now" lists open tasks, such as high pain.
5. In the patient list, click **Mitali Das** (condition "Right knee replacement, week 6").
6. On her progress page check:
   - **Range of motion toward target**: best angle per session. Today's session is the last point.
   - **Pain after each session**: today's pain score.
   - **Sessions by week**: today's square is coloured and shows "Pain N".
7. Click today's square. **Session detail** opens: each exercise, **Angle each repetition** per set, and left against right.
8. Other Physio tabs: **Tasks**, **Exercise library**, **Clinic results**, **Clinic settings**. From a patient, **Adjust the programme** changes the exercises.

If today's session is not there, see section 6, "Nothing shows on the portal".

### Staff: record a new exercise

The camera turns a movement into an animated stick figure. Only body points are kept, no video.

On the phone (physiotherapist account, 9000000014):
1. Work > **Physio** opens **Record an exercise**.
2. Stand so the whole body is in view. Tap **Record (3–15 s)**. Do the whole movement 2 or 3 times. Tap **Stop**.
3. **Check the recording**: name (English, optional Bengali and Hindi), body region, category, joint measured (suggested), lowest and highest angle (filled in from the recording), hold time, camera position, steps and a spoken cue.
4. Tap **Save draft**. It goes to the exercise library as a draft. Offline, it says "Saved on this phone" and is sent later.
5. You can **Share the moving picture (GIF)**.

On the web portal: Physio > **Exercise library** > Record an exercise. Same steps with the computer's camera.

Approve it (web portal, physiotherapist or admin):
1. Physio > **Exercise library**. Recorded drafts show "Recorded" and "Draft, not approved".
2. Open it, check the movement, angle limits and cues.
3. Click **Approve for use**. Only then can it be prescribed.

## 5. Offline use and sync

### What works offline

- Screens you opened before show the last saved server data ("Saved copy" with the time).
- Screens never opened show sample data.
- Actions are saved on the phone in the **outbox**: exercise sets and session results, check-in answers, medicines taken, claims, scribe notes, and more.
- A physio session done offline is saved in full and sent in the right order later.
- Not offline: signing in for the first time, and claims photos (the photo itself is not queued; only the form).

### When it sends

- As soon as the internet comes back.
- When you open the app again.
- Every minute while the app is open.
- About every 15 minutes while the app is closed (Android decides the exact time).
- At once when you pull down to refresh, or tap **Send now**.

Items are only sent for the person who saved them. If someone else signs in on the same phone, the items wait until the first person signs in again.

### The outbox card

Staff see it under **Work** and **Me**. Every screen also shows a small "N waiting to send" pill while anything waits.

| You see | Meaning | What to do |
|---|---|---|
| All sent | Nothing waiting | Nothing |
| N waiting to send | Saved, will be sent | Wait, or tap Send now |
| N not sent (red, with the error) | The server refused it, or 8 tries failed | Tap Send now to try again, or the bin to remove it |
| From before the update: N | Items saved by an older app version, with no owner | **Send as me** sends them under your name. **Discard** deletes them (they are never sent). |

### Force a sync

1. Make sure the phone has internet.
2. Pull down on any list screen, or open Work or Me and tap **Send now**.
3. Wait until the card says "All sent".

Patient accounts do not have the outbox card. Look for the "waiting to send" pill instead, and open the app with internet on.

## 6. Troubleshooting

| Problem | What to do |
|---|---|
| The camera does not see me | Whole body in the picture, 2–2.5 m away, phone upright and still, room light on, side view for leg exercises. Allow the camera when Android asks (or Settings > Apps > Euphoria Health > Permissions > Camera). |
| Frozen picture after "Start the exercise" | Install version 1.0.1 or newer (this was a bug, now fixed). Close the session with X and start again from Today's exercises. Check the **Live camera** sign shows. If it stays on amber "Camera starting…", close and reopen the session. |
| Nothing shows on the portal | 1. Check the app account: patient work must be done as **Mitali Das, 9100000001**, not admin. 2. Check the screen says Live, with no "Practice routine" notice. 3. Check the phone has internet. 4. Look for "waiting to send" and tap Send now or reopen the app. 5. Refresh the portal page and open Physio > Patients > Mitali Das. |
| The code does not arrive | On staging, use 123456. No SMS is sent on staging. Check the number has 10 digits. Wait 30 seconds before asking again. |
| Sample data or "Practice routine" shows | You are signed in with an account that has no data for that screen (for example admin on patient screens), or you are in an Offline demo. Sign out, sign in with the right account, with internet on. |
| "Saved copy" is showing | The server could not be reached. Check the internet. Pull down to refresh. |
| Red "not sent" items | Tap Send now. If they fail again, note the error text and send it to the team. |
| The app asks for fingerprint | App lock is on. Turn it off in Me > Settings if needed. |

## 7. Quick demo test script

About 15 minutes. You need an Android phone with app version 1.0.1 or newer and a computer for the portal.

1. On the phone, open Euphoria Health and sign in with **9100000001**, code **123456** (Mitali Das).
2. Open the **Exercise** tab. Check it says **Live**, there is no "Practice routine" notice, and the exercises are Seated knee bend, Straight leg raise and Heel slide.
3. Tap **Start**. Watch the moving figure. Place the phone: upright, side view, 2 m away, light on. Tap **The phone is set up**.
4. Step back until the label says **Whole body in view**. Tap **Start the exercise**.
5. Do the exercise. Check the picture moves, the stick figure follows you, the **Live camera** sign shows, the angle number changes and the ring counts repetitions.
6. Finish the sets (or use **That's all for today** after the first rest to keep the demo short).
7. On **Exercises done**, choose a pain score (try 7 to show the high-pain task) and "Fine". Tap **Send to Debjani Mitra**. Check it says sent, not waiting.
8. On the computer, open the portal and sign in with **9000000014**, code **123456** (Debjani Mitra).
9. Open **Physio > Patients**. Check "Needs a person now" shows a task for Mitali Das if you chose high pain. Click **Mitali Das**.
10. Check today's square in **Sessions by week** shows your pain score, and the best angle is the last point in **Range of motion toward target**. Click today's square to see **Angle each repetition** for each set.

## Notes

- The staging portal address is https://stage.health.demosites.co.in (the app talks to https://stageapi.health.demosites.co.in).
