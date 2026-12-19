# Aftercare API

Base `/api/aftercare`. Bearer token from `POST /api/auth/verify`. All responses JSON unless noted.
📱 = used by the phone app (A01–A07). Coordinator = `care_coordinator`/`nursing_head`/`nurse`; patient endpoints accept the
patient or a linked family member (pass `patient_id` when the family member has more than one linked patient).
Official values stay placeholders: `[PHONE]`, `[DOSE]`, `[MEDICINE]`.

## Coordinator queue and red-flag task (web P01–P02, app A01–A03)

| Method | Path | Purpose / body | Returns |
|---|---|---|---|
| GET | `/summary` | Hero numbers | `{red_flags, unclear, routine, calls_today, reached_pct, ...}` |
| GET | `/queue?kind=all\|red_flag\|unclear\|routine&view=open\|done` | Work queue, red flags first | `{counts, items:[{task_id, kind, patient, condition, day, waiting_min, heard, ...}]}` |
| 📱 GET | `/app/callbacks?view=to_call\|done` | A01 callback list | `{view, unread_notifications, counts:{to_call, done}, items:[same as queue]}` |
| 📱 GET | `/tasks/{task_id}` | A02 call detail | `{task, patient, contact, enrolment, consultant, answers:[{question, heard, heard_en, at_s, is_red_flag}], flagged_answer_id, red_flag, medicines, follow_up, consent_line, closing_line, rule}` |
| 📱 POST | `/tasks/{task_id}/call-back` | Log that the nurse is calling now | `{ok, dial, status}` |
| 📱 POST | `/tasks/{task_id}/outcome` | A03 `{spoke_to: patient\|family\|no_answer, advice: emergency_now\|see_consultant_today\|visit_earlier\|keep_plan\|false_alarm, note, send_to_consultant, hand_over}` — 422 without advice when spoken to, 409 if closed. Writes approval + audit | `{ok, outcome, closed_by, closed_at}` |

## Calls, record, enrolment (web P03–P05)

| Method | Path | Purpose | Returns |
|---|---|---|---|
| GET | `/calls/today` | Every call today with state (`to_call, on_call, retry, reached, moved_to_whatsapp, no_answer`) and result | `{line:{status,last_error}, counts, items}` |
| POST | `/calls/{call_id}/call-now` | Place this call now through the telephony provider (any hour); 409 if already on the line | `{ok, attempt_id, state, result}` |
| GET | `/enrolments/{id}` · `/patients/{patient_id}` | Patient record timeline (calls, answers, red flags, follow-ups) | `{patient, enrolment, timeline, ...}` |
| POST | `/enrolments/{id}/pause` `{paused}` | Pause cancels scheduled calls | `{ok, status}` |
| PATCH | `/enrolments/{id}` | Change language / best time / contact | `{ok}` |
| GET | `/protocols` · `/enrol/candidates` | Approved scripts and discharged patients not enrolled | lists |
| POST | `/enrolments` `{patient_id, protocol_id, language, best_time, contact_id, consent:{given, by, method}, draft}` | 422 without consent, 409 duplicate | `{id, calls_scheduled}` |

## Scripts and questions (web P06–P07)

| Method | Path | Purpose |
|---|---|---|
| GET | `/scripts?filter=all\|in_review\|draft` | Script list with versions |
| GET | `/scripts/{id}?version_id=` | Version detail, questions by day, change marks vs previous |
| POST | `/scripts/{id}/versions/{vid}/sign-off` | Nursing head / doctor only (else 403); retires previous version |
| POST | `/scripts/{id}/versions/{vid}/send-back` `{reason}` | Back to draft |
| POST | `/scripts/{id}/versions` · `/scripts` | New draft version / new script |
| GET | `/questions/{qid}` | Question with en/bn/hi text, translation state, allowed answers |
| PUT | `/questions/{qid}` `{text_en, text_bn, text_hi, answers:[{key,label_en,label_bn,label_hi,is_red_flag,then}], reason}` | Needs reason and ≥2 answers; version → in_review |
| POST | `/questions/{qid}/test-reply` `{text}` | Which answer a spoken reply matches |

## Follow-ups, results, settings (web P08–P10)

| Method | Path | Purpose |
|---|---|---|
| GET | `/follow-ups` | Visits to book / booked / missed with source |
| POST | `/follow-ups/{id}/book` `{due_on}` | Book a visit |
| GET | `/results?days=30\|90` · `/results.csv?days=` | Outcome charts / spreadsheet (text/csv) |
| GET · PUT | `/settings` | Calling hours, retries, emergency number, consent wording, phone line |
| POST | `/settings/test-line` | Test the phone line (`{ok, message}`) |

## 📱 Patient and family (Bengali first)

| Method | Path | Purpose | Returns |
|---|---|---|---|
| GET | `/me/checkin?lang=bn\|en\|hi` | A04 today's questions | `{patient, call_id, day, language, total, answered, next_n, done, questions:[{n, id, key, text, text_en, audio_uri, answers:[{id,key,label,label_en}], answered_answer_id}], emergency_number}` (`call_id` null when nothing due) |
| POST | `/me/checkin/{call_id}/answer` `{question_id, answer_id}` | Tap an answer; a red-flag answer opens a coordinator task. 409 if a red-flagged answer is changed | `{ok, is_red_flag, answered, total, done, ...}` |
| GET | `/me/checkin/{call_id}/done` | A05 thank-you | `{all_received, answered, total, nurse_will_call, next_call, what_next[], emergency_number}` |
| GET | `/me/plan?lang=` | A07 medicines, next visit, warning signs | `{patient, condition, medicines:[{key, time, names, status}], appointment, appointment_place, warning_signs, emergency_number}` |
| POST | `/me/plan/medicines/{morning\|afternoon\|night}/taken` | Mark a dose taken | `{ok, key, status}` |
| GET | `/me/missed-call` | A06 the hospital could not reach you | `{patient, missed, call, slots:[{key,label_en,label_bn}], emergency_number}` |
| POST | `/me/missed-call` `{call_id, slot: morning\|afternoon\|evening}` | Ask for a call back | `{ok, call_at}` |

## Automated calls (telephony) — see `docs/TELEPHONY.md`

| Method | Path | Purpose | Returns |
|---|---|---|---|
| POST | `/calls/run-due` `{call_ids?, ignore_hours?}` | Place every due call now (aftercare **approve**); outside calling hours returns `skipped` | `{provider, placed, calls:[{call_id, attempt_id, attempt, result, status}], skipped}` |
| GET | `/telephony/status` | Provider, missing env vars, scheduler, TTS/STT, calls due / on the line | `{provider, configured, missing, due_now, on_call, in_calling_hours, scheduler, webhook_secret_set, speech}` |
| GET · POST | `/telephony/webhook` | Provider callbacks (ARI events, Exotel passthru/status, or `{event, attempt_id, digit\|text\|result}`). No sign-in; header `X-Telephony-Secret` must equal `EH_TELEPHONY_WEBHOOK_SECRET` (401 otherwise) | `{ok, handled, event}` |
