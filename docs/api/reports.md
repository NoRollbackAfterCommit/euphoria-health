# Lab Reports API — `/api/reports`

All endpoints need `Authorization: Bearer <token>` (sign in: `POST /api/auth/request-code`, then `POST /api/auth/verify` with code `123456` in development).
Everything is scoped to the signed-in user's organisation. Staff-only endpoints return **403** for patient/family users.
Patient and family users only see patients linked to them (`core.patient_app_link`) and only reports whose status is `sent`.

Common shapes:

```jsonc
Patient   = { "id": uuid, "name": str, "age": int, "sex": "female"|"male", "mrn"?: str, "language"?: "bn"|"en"|"hi" }
Flag      = "normal"|"low"|"high"|"critical_low"|"critical_high"|"unknown"   // flag_word: "In range", "Below range", ...
Status    = "reading"|"needs_check"|"on_hold"|"ready"|"sent"|"failed"
```

Demo logins: patient **Mitali Das 9100000001** (self, 6 reports, haemoglobin falling), family **Ritwik Das 9100000002**
(sees Mitali + Gopal Biswas), pathologist **Dr. Mousumi Chatterjee 9000000004**, lab technician **Tanmoy Roy 9000000003**.

---

## Phone app endpoints (Flutter)

### Patient and family (A01–A06, A08) — Bengali first, pass `lang=bn|en|hi`

| Screen | Method | Path | Purpose |
|---|---|---|---|
| A01, A05 | GET | `/reports/app/profiles` | Profiles this user may view (self first, then family) |
| A01, A08 | GET | `/reports/app/reports?patient_id=&lang=bn` | Sent reports for one profile, newest first. `reports: []` → show **A08 No reports yet** |
| A02 | GET | `/reports/app/reports/{report_id}?lang=bn` | Report explained: summary, paragraphs, voice note, flagged first, in-range list, PDF. Marks the app message as read |
| A03 | GET | `/reports/app/reports/{report_id}/tests/{result_id}?lang=bn` | One test: range bar data, trend, meaning, questions |
| A04 | GET | `/reports/app/tests/{lab_test_id}/questions?lang=bn` | Approved questions and answers (no free text) + lab phone |
| A05 | POST | `/reports/app/family` | Start adding a member `{full_name, phone, relation}` → `{code_sent: true, digits: 6, phone}` |
| A05 | POST | `/reports/app/family/confirm` | `{phone, code}` → `{patient_id, name, relation: "family"}` (401 wrong code, 404 unknown phone). Demo: phone `9100000012`, code `123456` |
| A06 | POST | `/reports/app/reports/{report_id}/share` | Create a 24-hour link → `{id, url, qr_text, expires_at, opened_count}` |
| A06 | GET | `/reports/app/reports/{report_id}/share` | Links for this report → `[{id, expires_at, opened_count, last_opened_at, revoked_at, active}]` |
| A06 | DELETE | `/reports/app/share/{link_id}` | Close a link now → `{id, active: false}` |

Response shapes:

```jsonc
// GET /reports/app/profiles
[{ "id": uuid, "name": "Mitali Das", "relation": "self"|"family"|"caregiver", "language": "bn", "age": 58, "sex": "female",
   "reports": 5, "new_reports": 1 }]

// GET /reports/app/reports
{ "patient": { "id": uuid, "name": str } | null,
  "reports": [{ "id": uuid, "date": iso, "panel": "Complete blood count", "tests": 6, "outside": 1,
                "outside_label": "1 টি সীমার বাইরে" | "সব স্বাভাবিক সীমায়", "is_new": bool, "audio_uri": str|null }] }

// GET /reports/app/reports/{id}
{ "id": uuid, "panel": str, "date": iso, "patient_name": str, "language": "bn", "summary": str,
  "parts": [{ "position": 1, "text": str, "result_id": uuid|null }],          // the explanation paragraphs, in order
  "voice_note": { "uri": "sample://voice/...mp3", "seconds": 84 } | null,
  "flagged":  [Result], "in_range": [Result],                                // show flagged first; in-range list collapsed
  "pdf": { "uri": str, "pages": 1 } }
Result = { "id": uuid, "lab_test_id": uuid, "test": "Haemoglobin", "value": "10.6", "unit": "g/dL", "flag": Flag, "flag_word": str,
           "range_low": 12.0, "range_high": 15.0, "range_text": "12 to 15" }

// GET /reports/app/reports/{id}/tests/{result_id}
{ "id", "lab_test_id", "test", "value", "value_num": 10.6, "unit", "flag", "flag_word",
  "range": { "low": 12.0, "high": 15.0, "text": "12 to 15" },
  "trend": [{ "date": iso, "value": 12.9 }, ...],          // earlier reports up to this one
  "trend_word": "falling"|"rising"|"steady",
  "what_it_means": str|null, "questions": [str], "faq_count": 3 }

// GET /reports/app/tests/{lab_test_id}/questions
{ "test": { "id", "name" }, "language": "bn", "lab_phone": "[PHONE]",
  "items": [{ "id": uuid, "question": str, "answer": str, "audio_uri": str }] }
```

### Pathologist on the phone (A07)

| Screen | Method | Path | Purpose |
|---|---|---|---|
| A07 | GET | `/reports/holds/list?state=held` | Held critical results (also `state=released` = released today) |
| A07 | GET | `/reports/holds/{hold_id}` | One hold with earlier values, repeat run, referring doctor |
| A07 | POST | `/reports/holds/{hold_id}/release` | Release `{note?}` → `{id, status: "released", report_status, released_by}`. **403** unless the user has the pathologist role; **409** if not held. Writes `core.approval` (released) + audit |

```jsonc
// GET /reports/holds/list
[{ "id": uuid, "report_id", "result_id", "status": "held"|"released", "test": "Potassium", "value": "6.4", "unit": "mmol/L",
   "flag": "critical_high", "flag_word", "held_at": iso, "held_minutes": 12, "released_at", "released_by", "panel",
   "patient": Patient }]
// GET /reports/holds/{id}  = the above plus
{ "range_text": "3.5 to 5.1", "range_low", "range_high", "critical_limit": "[LIMIT]"|null,
  "history": [{ "date": iso, "value": 4.8, "current": false }], "previous": { "date", "value" }|null,
  "repeat_value": "6.3 mmol/L"|null, "sample_note": str, "referring_doctor": "Dr. Arindam Bose", "source": "Report, page 1",
  "calls": [{ "at", "by", "note" }] }
```

---

## Staff web endpoints (portal P01–P10)

| Screen | Method | Path | Purpose / response |
|---|---|---|---|
| P01 | GET | `/reports/summary` | `{counts: {status: n}, total_today, holds, failed_deliveries, sent_today, intake: [{key, source, label, enabled, last_at, state: connected\|watching\|error, message}]}` |
| P01 | GET | `/reports/queue?status=` | Today's reports: `[{id, patient, panel, status, received_at, source, source_label, note, tests, outside, unsure, language, lab_report_no}]` |
| P01 | POST | `/reports/upload` (multipart `patient_id`, `panel`, `file`) | Add a report → `{id, status: "reading"}` |
| P02 | GET | `/reports/{report_id}` | Report with every value: `results: [{id, code, test, value, unit, range_text, flag, flag_word, needs_check, confidence, page_no, line, reason, corrected}]`, `counts`, `pages` |
| P02 | PATCH | `/reports/results/{result_id}` | Type over a value `{value_text}` → re-flagged `{flag, flag_word}`; correction recorded on `core.extracted_field` + audit |
| P02 | POST | `/reports/{report_id}/confirm` | Confirm values → `on_hold` (critical) or `ready` (explanations drafted from approved wording) |
| P02 | POST | `/reports/{report_id}/wrong-pdf` | `{reason}` → status `failed` |
| P03 | GET | `/reports/holds/list?state=held\|released` | See A07 |
| P03 | GET | `/reports/holds/{hold_id}` | See A07 |
| P03 | POST | `/reports/holds/{hold_id}/release` | See A07 |
| P03 | POST | `/reports/holds/{hold_id}/send-back` | `{reason}` → asks for a repeat (hold `escalated`, approval `sent_back`) |
| P03 | POST | `/reports/holds/{hold_id}/call` | `{note}` record a call to the referring doctor (audit) |
| P04 | GET | `/reports/{report_id}/explanation?lang=bn` | `{report, languages, language, explanation: {id, status, summary, audio_uri, voice_seconds, approved_by, approved_at}, parts: [{position, text, template, template_key, version, approved_by, test, source}]}` |
| P04 | POST | `/reports/{report_id}/explanation/approve` | Approve and send (WhatsApp + app deliveries, `core.approval`) → `{status: "sent"}` |
| P04 | POST | `/reports/{report_id}/explanation/send-back` | `{reason}` → back to `needs_check` |
| P04 | POST | `/reports/{report_id}/explanation/draft-note` | Optional staff-only local-AI note (`app.ai.gateway`) |
| P05 | GET | `/reports/patients?q=` | Find a patient → `[{id, name, mrn, sex, age, reports}]` |
| P05 | GET | `/reports/patients/{patient_id}/history` | `{patient, reports: [{id, status, at, panel, tests, outside, delivery: "whatsapp:read"}], tests: [{lab_test_id, name, unit, band: [low, high], points: [{date, value, report_id}], latest, previous, previous_date, latest_flag, rule}]}` |
| P06 | GET | `/reports/catalogue/tests` | `[{id, code, name, group, unit, range: "[RANGE]", critical: "Below [LIMIT]"\|null, wording: {state: approved\|waiting\|missing\|none, languages, missing, version, draft}}]` |
| P06 | POST | `/reports/catalogue/tests` | Add a test `{code, name, unit, group}` |
| P07 | GET | `/reports/catalogue/tests/{test_id}/wording?case=below` | `{test, case, cases, languages: {en: {result, what, questions, new_questions, version}}, versions, has_draft, status, checks}` |
| P07 | PUT | `/reports/catalogue/tests/{test_id}/wording` | Save a draft `{case, texts: {en: {result, what, questions}}}` |
| P07 | POST | `/reports/catalogue/tests/{test_id}/wording/submit` | `{case}` → in review (task for a second pathologist) |
| P07 | POST | `/reports/catalogue/tests/{test_id}/wording/approve` | `{case}` pathologist approves (`core.approval`) |
| P07 | DELETE | `/reports/catalogue/tests/{test_id}/wording/draft?case=` | Discard draft |
| P08 | GET | `/reports/deliveries/list?day=today\|yesterday` | `{counts, items: [{id, report_id, patient, panel, channel, language, recipient, status, approved_by, approved_at, released, sent_at, delivered_at, read_at, error}]}` (failed first) |
| P08 | POST | `/reports/deliveries/{id}/resend` | `{recipient?}` correct the number and resend (same approved message) |
| P08 | POST | `/reports/deliveries/{id}/handed-over` | Mark as handed over at the counter |
| P09 | GET | `/reports/activity/summary?days=7\|30` | `{per_day: [{day, sent, minutes, minutes_held}], sent, busiest, values_read, values_corrected, median_minutes, median_minutes_held, corrections: [{test, read, corrected, problem, source_label}]}` |
| P10 | GET | `/reports/settings/lab` | `{sender_name, intake_methods, languages, branding: {lab_name, phone, registration_no, default_language, voice_note, watched_folder, email, hold_rules}, tests_total, wording_coverage, intake}` |
| P10 | PUT | `/reports/settings/lab` | Lab manager only. `hold_rules.critical` is always kept on |
