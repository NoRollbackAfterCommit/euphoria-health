# Claims API — `/api/claims`

All endpoints need `Authorization: Bearer <token>` and are **staff only** (patients get 403). Everything is scoped to the
user's organisation. The suite prepares and checks claim files; staff still submit on the payer's own portal.
Package codes, rates and amounts are always placeholders: `"[PACKAGE CODE]"`, `"[RATE]"`, `"[AMOUNT]"`.

Demo logins: ward nurse **Sr. Lipika Mondal 9000000007**, insurance desk **Soma Dutta 9000000005**, billing manager **Arup Sinha 9000000006**.

```jsonc
Readiness = "not_ready"|"needs_fixes"|"ready"        // readiness_word: "Not ready" | "Needs fixes" | "Ready"
DocState  = "missing"|"present"|"unreadable"|"not_needed"
DocMeta   = { "label": "Implant invoice and sticker", "who": "Ward nurse", "when": "Day of surgery" }
```

---

## Phone app endpoints (Flutter, ward nurse A01–A07)

| Screen | Method | Path | Purpose |
|---|---|---|---|
| A01 / A06 | GET | `/claims/app/documents?tab=todo` | Documents to photograph, grouped by patient and bed, urgent first. `groups: []` → **A06 Nothing to photograph** |
| A01 | GET | `/claims/app/documents?tab=sent` | Photos sent today |
| A02 → A03 / A07 | POST | `/claims/app/capture` (multipart) | Upload one photo. Fields: `file` (required), `request_id` **or** `claim_document_id`, optional `doc_type` (changed type), optional `simulate` = `blurred`\|`corner_cut`\|`dark` to force a failed check. Returns the quality result |
| A04 | GET | `/claims/app/claims/{claim_id}/progress` | Documents in vs owed by the ward, readiness, segments, short timeline |
| A05 | GET | `/claims/app/query-tasks/{task_id}` | A payer query that needs one page: what, where to find it, due date |
| A05 | POST | `/claims/app/query-tasks/{task_id}/cannot-find` | `{note?}` say the page cannot be found (task dismissed, desk gets a task) |

The phone does its own on-device edge/blur/light checks (A02/A03); the server repeats a simulated check and stores
metadata only. A file under 1 KB is treated as blurred. A failed photo is **not** filed (`sent: false`) → show **A07**.

```jsonc
// GET /claims/app/documents
{ "tab": "todo", "counts": { "todo": 5, "sent_today": 0 },
  "groups": [{ "claim_id": uuid, "patient": { "id", "name": "Shefali Dey", "age": 77 }, "ward": "Orthopaedics", "ward_code": "ORT", "bed": "20",
               "readiness": "not_ready", "readiness_word": "Not ready", "discharge_on": "2026-12-19", "urgent": true,
               "items": [{ "request_id": uuid, "claim_document_id": uuid, "doc_type": "consent", ...DocMeta,
                           "take_again": true,            // the earlier photo could not be read
                           "from_query": false, "task_id": uuid|null, "where": "In the patient's file ...",
                           "requested_at": iso, "sent_at": iso|null }] }] }

// POST /claims/app/capture  → passed
{ "result": "passed", "sent": true, "document_id": uuid, "detected_type": "consent", "label": "Signed consent form",
  "checks": [{ "key": "sharp", "label": "Sharp, not blurred", "passed": true },
             { "key": "corners", "label": "All four corners in", "passed": true },
             { "key": "light", "label": "Enough light", "passed": true }] }
// → failed (A07)
{ "result": "failed", "sent": false, "failed": "sharp"|"corners"|"light", "tip": "Hold the phone still and tap to focus.",
  "checks": [...], "detected_type", "label" }

// GET /claims/app/claims/{id}/progress
{ "claim_id", "patient": { "name", "age" }, "ward", "bed", "scheme": "PM-JAY", "package": str, "readiness", "readiness_word",
  "discharge_on", "total": 12, "present": 10, "segments": ["present","missing","unreadable",...],
  "owed": [{ "id", "doc_type", "state", "request_id", ...DocMeta }], "documents": [...],
  "timeline": [{ "at": iso, "label": "Photo asked from the ward", "by": "Soma Dutta" }] }

// GET /claims/app/query-tasks/{task_id}
{ "id", "status": "open"|"done"|"dismissed", "priority": "urgent", "title", "due_at", "patient", "ward", "bed", "scheme",
  "requested_by", "doc_type", ...DocMeta, "where": str, "query": { "query_text", "due_on", "received_at" },
  "request_id", "claim_document_id", "claim_id", "done": bool }
```

Task ids for A05 come from the suite task list (`core.task` with `module = "claims"`, `kind = "query_document"`) and from
`items[].task_id` in `/claims/app/documents`. After a passed capture for the same request the task becomes `done`.

---

## Staff web endpoints (portal P01–P10)

| Screen | Method | Path | Purpose / response |
|---|---|---|---|
| P01 | GET | `/claims/summary` | `{open, not_ready, needs_fixes, ready, discharge_today, open_queries, next: Header + {fix_count, by_kind}}` |
| P01 | GET | `/claims/queue?readiness=&scheme=government\|private&discharge_today=true` | Open claims, Not ready first: `[Header + {next_step, documents: {total, present}}]` |
| P02 | GET | `/claims/schemes` | `{schemes: [{id, key, name, payer_kind, kind, packages: [{id, name, specialty, code, rate}]}], owners}` |
| P02 | GET | `/claims/patients?q=` | Admitted patients with their stay: `[{id, name, mrn, age, sex, encounter_id, bed, ward, admitted_at, doctor, has_claim}]` |
| P02 | POST | `/claims/checklist-preview` | `{package_id}` → `{rule_pack, version, items: [{doc_type, stage, mandatory, ...DocMeta}]}` (nothing saved) |
| P02 | POST | `/claims` | Start a claim `{patient_id, encounter_id, scheme_id, package_id, card_or_policy_no?, owner_user_id?, expected_discharge_on?}` → `{id, documents}` |
| P03 | GET | `/claims/{claim_id}` | Claim file: `Header + {documents: [{id, doc_type, ...DocMeta, state, document_id, pages, added_by, added_at, note, with_ward}], counts, with_ward}` |
| P03 | POST | `/claims/{claim_id}/documents/{cd_id}/upload` (multipart `file`) | Add a scan → present |
| P03 | POST | `/claims/{claim_id}/documents/{cd_id}/request` | Ask the ward to photograph it `{note?}` (capture request + ward task) |
| P03 | GET | `/claims/documents/{document_id}` | View a document: pages and values read |
| P04 | POST | `/claims/{claim_id}/check` | Run the readiness rules (fixed rules, same input same verdict) |
| P04 | GET | `/claims/{claim_id}/check` | `Header + {check: {verdict, verdict_word, at, rule_version, documents, pages}, findings: [{id, n, kind: missing_document\|unreadable\|mismatch\|bill_outside_package, severity, title, detail, how_to_fix, who, status, sources: [{label, document_id}], claim_document_id}], fixed, total}` |
| P04 | PATCH | `/claims/findings/{finding_id}` | `{status: open\|fixed\|accepted}` |
| P05 | GET | `/claims/findings/{finding_id}/compare` | `{finding, claim, sides: [{label, page_no, value, agrees_with, check_this, line, source}], others, choices: [{value, fix}], position, total, prev_id, next_id}` |
| P05 | POST | `/claims/findings/{finding_id}/decide` | `{value, send_to: "Billing"\|"Treating doctor"}` or `{later: true}` |
| P06 | GET | `/claims/{claim_id}/bill` | `Header + {lines: [{id, line_no, description, amount: "[AMOUNT]", covered: in_package\|outside_package\|unclear, covered_word, note, source}], counts, totals}` |
| P06 | POST | `/claims/{claim_id}/bill/remove-request` | `{line_ids?}` ask Billing to remove lines (default: all outside the package) |
| P06 | POST | `/claims/bill-lines/{line_id}/payer-approval` | `{note?}` record a payer approval for a line |
| P07 | GET | `/claims/approvals/list` | Files ready for approval or approved without a portal reference |
| P07 | GET | `/claims/{claim_id}/pack` | `Header + {documents: [{n, label, pages, changed}], pages, changed, fixed: [{title, kind, resolved_at, by}], found, last_decision, can_approve}` |
| P07 | POST | `/claims/{claim_id}/approve` | Billing manager only; 409 unless Ready. Writes `core.approval` + audit |
| P07 | POST | `/claims/{claim_id}/send-back` | `{reason}` |
| P07 | POST | `/claims/{claim_id}/reference` | `{reference}` only after approval → status `submitted` |
| P08 | GET | `/claims/queries/list` | `[{id, claim_id, patient_name, age, scheme, package_name, query_text, received_at, due_on, days_left, due_soon, status, reply_status}]` |
| P08 | GET | `/claims/queries/{query_id}` | `{query, claim, reply: {id, status, body, segments: [{type: text\|source, text?, label?, check?}], checks, approved_by, approved_at}, attachments, available_pages (pages of this claim's documents only), templates}` |
| P08 | POST | `/claims/queries/{query_id}/draft` | `{template_key}` redraft from an approved template through the local AI gateway |
| P08 | PUT | `/claims/replies/{reply_id}` | `{body?, add_page_ids?, remove_page_ids?}` |
| P08 | POST | `/claims/replies/{reply_id}/approve` / `send-back` | Approve (query → replied) / send back `{reason}` |
| P08 | POST | `/claims/queries` | Add a query copied from the portal `{claim_id, query_text, due_on}` |
| P09 | GET | `/claims/outcomes/summary?period=90\|30&payer=all\|government\|private` | `{sent, came_back, reasons: [{code, label, count}], departments: [{department, sent, came_back, rate, main_reason, amount_at_risk}], focus, amount_at_risk, open_to_appeal, split}` |
| P10 | GET | `/claims/rules/list?scheme=government\|private\|draft` | `[{id, name, scheme, payer_kind, documents, version, state: in_use\|draft\|waiting, changed_by, changed_at}]` |
| P10 | GET | `/claims/rules/{pack_id}` | `{id, name, state, version, in_use_version, items: [{doc_type, ...DocMeta, ask_at, trigger, if_missing, readable, changed: {field: old}, new}], versions}` |
| P10 | PUT | `/claims/rules/{pack_id}/draft` | `{items, change_note}` save the draft version |
| P10 | POST | `/claims/rules/{pack_id}/submit` / `approve` | Send for approval / billing manager approves (`core.approval`) |
| P10 | DELETE | `/claims/rules/{pack_id}/draft` | Discard the draft |
| P10 | POST | `/claims/rules` | New rule pack `{package_id}` |

`Header` (on most claim responses): `{id, status, readiness, readiness_word, patient: {id, name, age, sex, mrn}, ward, ward_code, bed, doctor,
scheme: {id, name, kind, payer_kind}, package: {id, name, code: "[PACKAGE CODE]", rate: "[RATE]", specialty}, card_or_policy_no,
expected_discharge_on, discharge_today, owner, approved_by, approved_at, payer_reference, submitted_at, admitted_at,
step: 0..5, steps: ["Claim file","Readiness check","Bill check","Approve","Submitted","Settled"]}`.
