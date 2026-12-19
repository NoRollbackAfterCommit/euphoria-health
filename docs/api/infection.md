# Infection Watch API (`/api/infection`)

All endpoints need a staff bearer token (`Authorization: Bearer <token>`), scoped to the user's organisation.
Sample login: Sr. Rupa Saha `9000000012` (infection control nurse), Dr. Kaushik Pal `9000000013` (microbiologist), code `123456`.
Status values are always returned as words (`review_required`, `watch`, `routine`, `possible`, `confirmed`, `dismissed`).

## 📱 Mobile app endpoints (nurse app, A01–A06)

| Screen | Method & path | Notes |
|---|---|---|
| A01 Alerts / A06 No alerts | `GET /infection/alerts?tab=to_review\|decided` | `{last_import:{status, finished_at}, items:[{id, kind:"cluster"\|"device", state:"review_required"\|"watch", title, ward, waiting_minutes, organism, count}]}`. Empty `items` = A06. |
| A02 Cluster summary | `GET /infection/clusters/{id}` | ward, organism, pattern, patients (name, bed, sample, collected_at, day_of_stay, lab_no), timeline days, rule checks, weekly baseline, status, waiting_minutes, decided_by. |
| A03 Ward round checklist | `GET /infection/clusters/{id}/checklist` | `{id, items:[{key,label,done}], note, done_at, done_count, total}` |
|  | `PUT /infection/clusters/{id}/checklist` | body `{items:[{key,label,done}], note?, finished?:bool}`; works as a later sync of an offline save. |
| A04 Confirm or dismiss | `GET /infection/decision-reasons` | `{confirm:[{key,label}], dismiss:[{key,label}]}` |
|  | `POST /infection/clusters/{id}/decision` | body `{decision:"confirm"\|"dismiss", reasons:[key,...] (≥1), note?}` → writes `core.approval` + audit, closes the task. 400 if no reason. |
| A05 Tell the team | `GET /infection/clusters/{id}/message` | pre-written template (no patient names) + recipients. |
|  | `POST /infection/clusters/{id}/notify` | body `{body?}` → in-app notifications to microbiologist and ward in-charge. Only after confirm. |

## 🖥️ Web portal endpoints (P01–P10)

| Screen | Method & path |
|---|---|
| P01 Ward map | `GET /infection/overview` — stats, wards by floor with bed tiles (`beds:[{bed, state:"cluster"\|"positive"\|"device"\|"occupied"\|"empty"}]`), urgent cluster, waiting items |
|  | `GET /infection/wards/{ward_id}` — ward cultures and devices |
| P02 Review a cluster | `GET /infection/clusters` ; `GET /infection/clusters/{id}` ; `GET /infection/decision-reasons` ; `POST /infection/clusters/{id}/decision {decision:"confirm"\|"dismiss", reasons:[...], note?}` (core.approval + audit; 409 unless possible) ; `GET\|PUT /infection/clusters/{id}/checklist` ; `GET /infection/clusters/{id}/message` |
| P03 Line list | `GET /infection/line-list?ward=&organism=&sample=&flag=&search=&days=30&page=&size=12` → `{rows,total,page,pages,flag_counts,filters}` ; `POST /infection/line-list/export` (audited) |
| P04 Antibiogram | `GET /infection/antibiogram?ward=&sample=&first_isolate=true` → organisms × antibiotics `{pct, n, state:"ok"\|"too_few"\|"not_tested"}` + approval ; `POST /infection/antibiogram/decision {decision:"approved"\|"sent_back", reason?}` |
| P05 Resistance trends | `GET /infection/trends?organism=&antibiotic=` → 12 months `{month, tested, resistant, pct, too_few}` ; `POST /infection/trends/add-to-report` |
| P06 Antibiotic use | `GET /infection/antibiotic-use?antibiotic=` → per ward `{ddd_per_1000, baseline, state:"above"\|"within"}` + `pharmacy_late` |
| P07 Device candidates | `GET /infection/devices?status=waiting\|decided` ; `POST /infection/devices/{id}/decision {status:"meets_definition"\|"does_not_meet", note?}` |
| P08 Committee report | `GET /infection/report?month=YYYY-MM` ; `POST /infection/report/sections/{key}/approve` ; `POST /infection/report/finalise` ; `POST /infection/report/export {format:"pdf"\|"whonet"}` |
| P09 Data connections | `GET /infection/connections` ; `POST /infection/connections/{id}/rerun` |
| P10 Thresholds | `GET /infection/settings` ; `PUT /infection/settings/limits {limits:{key:value}}` ; `POST /infection/settings/watchlist {organism_id, watch}` ; `POST /infection/settings/send-for-signoff` |
