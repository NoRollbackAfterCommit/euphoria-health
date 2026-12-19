# Scribe API

Base `/api/scribe`. Bearer token from `POST /api/auth/verify`. Staff only. 📱 = used by the doctor's phone app (A01–A07).
Nothing is printed, sent or exported until `POST /notes/{id}/sign`. Strengths stay `[DOSE]`. Unclear words come back as
`parts: [{text, unclear}]` so the app can underline them.

## Today and recording (web P01–P02, app A01–A03)

| Method | Path | Purpose / body | Returns |
|---|---|---|---|
| GET | `/summary` | Hero numbers | counts by state |
| GET | `/today?state=&doctor=me\|all` | Today's consultations incl. not-started encounters | `{doctor, counts, items:[{id, note_id, patient, state, time, reason, hint}], next, live, held_recordings, room}` |
| 📱 GET | `/app/today` | A01 phone list (same items, compact) | `{doctor, counts, items}` |
| 📱 POST | `/consultations` `{encounter_id\|patient_id, agreed, language, method: spoken\|tap\|signed, given_by, device_id}` | A02 consent + start. `agreed:false` → `{status:'declined', id:null}` and an audit row | `{id, status:"recording", consent_id}` |
| 📱 GET | `/consultations/{cid}` | Live view: transcript segments + draft sections | `{id, status, patient, elapsed_s, segments:[Segment], sections:[Section]}` |
| 📱 POST | `/consultations/{cid}/segments` `{segments:[{seq, speaker, language, start_ms, end_ms, text}]}` | Stream transcript lines (idempotent by `seq`; body `{segments:[...]}`). The phone sets `speaker` from its Doctor / Patient toggle; `other` is labelled doctor/patient by local AI when the note is drafted | `{added}` |
| 📱 POST | `/consultations/{cid}/recording` `{action: pause\|resume\|stop, duration_s, stored_on}` | Stop drafts the note + prescription on local AI | `{status, note_id}` (pause/resume → `{status}`) |
| 📱 POST | `/consultations/{cid}/upload` `{segments[], duration_s, sha256, stop}` | A07 offline replay after a dead zone | `{added, status, note_id}` |
| 📱 GET | `/app/sync-status` | A07 ping while offline | `{server, time, retry_every_s, open_recordings}` |

## Check, prescribe, sign (web P03–P05, app A04–A06)

| Method | Path | Purpose |
|---|---|---|
| 📱 GET | `/notes/{id}` | Note sections, lines with source (`Doctor, 02:50`) and `check` flags, transcript |
| 📱 PATCH · DELETE | `/notes/{id}/lines/{line_id}` `{text}` | Edit / remove a line |
| 📱 POST | `/notes/{id}/lines` `{section_key, text}` | Add a line |
| 📱 POST | `/notes/{id}/confirm-note` | Step 1 done → prescription |
| 📱 GET | `/notes/{id}/prescription` | `{id, status, items:[{id, medicine_as_spoken, match_state, formulary, strength, frequency, duration, source, suggestions}], investigations, follow_up_on, follow_up_source, advice, interactions:[{between, severity, message}], counts}` |
| 📱 PATCH | `/prescription-items/{id}` `{formulary_item_id \| keep_as_spoken, strength, frequency, duration}` | Use a formulary name or keep as spoken (409 once signed) |
| POST · DELETE | `/prescriptions/{rx}/items` · `/prescription-items/{id}` | Add / remove a medicine |
| POST · DELETE | `/prescriptions/{rx}/investigations` `{test_name}` · `/investigations/{id}` | Tests |
| 📱 PATCH | `/prescriptions/{rx}` `{follow_up_on, advice[]}` | Follow-up date, advice |
| 📱 POST | `/notes/{id}/confirm-prescription` | Step 2 done → sign |
| 📱 GET | `/notes/{id}/sign-preview` | Paper preview, `summaries:{bn,en}`, `recording_deleted_on_sign`, `signed` |
| 📱 POST | `/notes/{id}/sign` `{send_to_patient, print}` | Doctor only (403), 409 if signed. Approval + audit; deletes recording when keep = 0 → `{signed_by, signed_at, export_status, printed, sent_to_patient, recording_deleted}` |
| 📱 POST | `/notes/{id}/send-back` `{reason}` | Back to "needs check" |

## Signed notes, templates, formulary, quality, settings (web P06–P10)

| Method | Path | Purpose |
|---|---|---|
| GET | `/signed?search&period=today\|week\|month\|all&export=all\|failed\|sent&limit&offset` | `{total, failed, items:[{..., attempts[]}], has_more}` |
| POST | `/notes/{id}/resend` | Retry export → `{ok, export_status}` |
| GET | `/notes/{id}/download` | Plain-text note (attachment) |
| GET · POST | `/templates` · `/templates` `{name, specialty}` | List / new draft |
| GET · PUT | `/templates/{id}` `{name, status, sections:[{key,title,guidance,required}]}` | Edit sections |
| GET | `/formulary?search&form&limit&offset` | 📱 also used by A05 "pick another" → `{total, forms, items:[{id, generic_name, form, strengths, aliases, uses}]}` |
| POST · PATCH | `/formulary` · `/formulary/{id}` | Add / change medicine |
| POST | `/formulary/{id}/aliases` `{alias}` | Add brand name heard |
| GET | `/formulary/unmatched` | Spoken names not matched `{spoken, times, last_heard, doctors, suggestions}` |
| POST | `/formulary/unmatched/resolve` `{spoken, action: alias\|new\|not_medicine, formulary_item_id, generic_name, form}` | Decide; unsigned drafts re-match |
| POST | `/formulary/import` `{csv}` | Columns `generic_name,form,aliases` (aliases `;`-separated) → `{added}` |
| GET | `/quality?doctor_id` · `/quality.csv` | Weekly % kept, by section, use counts |
| GET · PUT | `/settings` `{audio_keep_days: 0\|7\|30\|90, consent_wording:{bn,en}, address, printer}` | Doctors + devices, retention, consent, export |
| POST | `/settings/test-note` | `{ok, message}` |
| POST | `/settings/doctors` `{full_name, phone}` · `/settings/doctors/{id}/remind` | Invite / remind |
| DELETE | `/settings/doctors/{id}/devices` | Remove a paired phone |
