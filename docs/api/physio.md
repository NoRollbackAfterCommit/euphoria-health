# Physio API (`/api/physio`)

Staff: Debjani Mitra `9000000014` (physiotherapist). Patient: Mitali Das `9100000001` (Bengali first). Code `123456`.
Angle limits stay placeholders in copy (`[ANGLE]`); numeric sample values are sample data only.

## 📱 Mobile app endpoints (patient app, A01–A09) — patient token

| Screen | Method & path | Notes |
|---|---|---|
| A01 Today's exercises | `GET /physio/me/today` | `{state:"due"\|"done"\|"rest_day"\|"no_programme", programme, exercises:[{programme_exercise_id, exercise_id, key, name, name_bn, drawing_key, sets, repetitions, hold_seconds, target_angle, side, done_today}], new_message:{id, body, body_bn}\|null, on_phone_statement}` |
| A02/A03/A04 Set-up, in view, in progress | `GET /physio/me/exercises/{programme_exercise_id}` | limits, camera position, cues `[{cue_key, text_en, text_bn, text_hi}]` |
| Start session | `POST /physio/me/sessions` | body `{started_at?, device_id?}` → `{id}` |
| A04/A05 Upload a set | `POST /physio/me/sessions/{id}/sets` | body `{programme_exercise_id, set_no, rest_seconds?, repetitions:[{rep_no, side?, peak_angle, hold_ms, within_limits, cue_key?}]}` (numbers only, never video) |
| A06 Session done | `POST /physio/me/sessions/{id}/done` | body `{pain_score:0-10, difficulty:"easy"\|"ok"\|"hard", status?:"completed"\|"partial"\|"abandoned"}`; high pain opens a task for the physiotherapist |
| A07 My progress | `GET /physio/me/progress` | `{weeks:[{week_start, sessions_planned, sessions_done, best_angle, average_pain}], target_angle, enough_data, review_day}` |
| A08 Messages | `GET /physio/me/messages` ; `POST /physio/me/messages/{id}/read` | messages with `body_bn`, plus `changes` list |
| A09 Camera problem | (client only) — partial work is kept by uploading the sets already done, then `done` with `status:"partial"` |

## 🖥️ Web portal endpoints (P01–P09) — staff token

| Screen | Method & path |
|---|---|
| P01 Patients | `GET /physio/overview` — stats, open tasks, patients `{patient_id, name, condition, programme_status, sessions_planned, sessions_done, rom_trend:[..], last_pain, flag}` |
| P02 Patient progress | `GET /physio/patients/{patient_id}?exercise_id=` ; `POST /physio/patients/{patient_id}/notes {body}` |
| P03 Prescribe | `GET /physio/patients/{patient_id}/programme` ; `POST /physio/programmes {patient_id, condition, ...}` ; `PUT /physio/programmes/{id} {exercises:[{exercise_id, sets, repetitions, hold_seconds, target_angle, side, days_of_week, enabled}], note?, reminder_time?}` ; `POST /physio/programmes/{id}/send {message?, message_bn?}` |
| P04 Exercise library | `GET /physio/exercises?joint=&q=` ; `POST /physio/exercises` |
| P05 Exercise set-up | `GET /physio/exercises/{id}` ; `PUT /physio/exercises/{id} {angle_min, angle_max, default_target_angle, default_hold_seconds, camera_position, cues:[...]}` |
| P06 Session detail | `GET /physio/sessions/{id}` |
| P07 Tasks | `GET /physio/tasks?status=open\|closed&reason=` ; `POST /physio/tasks/{id}/seen {note?}` |
| P08 Clinic results | `GET /physio/results?weeks=8` → `{weekly:[{week, planned, done, in_progress?}], by_programme, adherence, avg_change, open_tasks}` |
| P09 Clinic settings | `GET /physio/settings` ; `PUT /physio/settings` |
