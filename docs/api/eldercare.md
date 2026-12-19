# Elder Care API (`/api/eldercare`)

Staff: Subhas Kar `9000000015` (care agency coordinator), Bikash Hazra `9000000016` (installer). Family: Ritwik Das `9100000002` (Bengali first). Code `123456`.
An aid to caregivers, not an emergency service. Home states: `alert`, `check_in`, `all_well`, `paused`, `learning`, `offline`.

## 📱 Mobile app endpoints (family app, A01–A09) — family token

| Screen | Method & path | Notes |
|---|---|---|
| Home picker | `GET /eldercare/family/homes` | homes linked to the family member `[{id, resident, state}]` |
| A01 Home today / A07 Paused / A09 Offline | `GET /eldercare/family/home?home_id=` | `{home, state, resident, last_activity:{at, room}, sleep_hours, reminders_today:[...], open_alert:{id,kind}\|null, pause:{until, by, still_on:[...]}\|null, offline:{since, sms_fallback, last_sync}\|null}` |
| A02 Possible fall | `GET /eldercare/family/alerts/{id}` ; `POST /eldercare/family/alerts/{id}/respond {response:"acknowledged"\|"going"\|"passed_on"}` |
| A03 Alert timeline | `GET /eldercare/family/alerts/{id}/timeline` ; recent alerts list `GET /eldercare/family/alerts?home_id=` |
| A04 Yesterday's summary | `GET /eldercare/family/summary/yesterday?home_id=` — includes `hourly_activity[24]` |
| A05 Medicine reminders | `GET /eldercare/family/medicines?home_id=` — today + 7-day history |
| A06 People to alert | `GET /eldercare/family/contacts?home_id=` ; `PUT /eldercare/family/contacts/order {home_id, contact_ids:[...]}` (care desk stays last) |
| A08 Sensors | `GET /eldercare/family/sensors?home_id=` |

## 🖥️ Web portal endpoints (P01–P10) — staff token

| Screen | Method & path |
|---|---|
| P01 Homes | `GET /eldercare/homes?state=` |
| P02 One home today | `GET /eldercare/homes/{id}` (rooms + sensors, timeline, reminders, open alert, box) |
| P03 Alert in progress | `GET /eldercare/alerts/{id}` ; `POST /eldercare/alerts/{id}/escalate` ; `POST /eldercare/alerts/{id}/close {outcome:"real"\|"false"\|"unknown", note?}` |
| P04 Install a home | `GET /eldercare/homes/{id}/install` ; `POST /eldercare/homes/{id}/install/{step_key}` ; `POST /eldercare/sensors/{id}/test {passed, note?}` |
| P05 Sensors and box | `GET /eldercare/homes/{id}/sensors` ; `POST /eldercare/homes/{id}/sensors/check` ; `POST /eldercare/homes/{id}/installer-visit` (opens a core.task) |
| P06 Routine and limits | `GET /eldercare/homes/{id}/routine` ; `PUT /eldercare/homes/{id}/routine` |
| P07 People to alert | `GET /eldercare/homes/{id}/contacts` ; `POST /eldercare/homes/{id}/contacts` ; `PUT /eldercare/homes/{id}/contacts/order {contact_ids}` |
| P08 Review past alerts | `GET /eldercare/alerts?verdict=all\|unmarked\|real\|false\|unknown&days=60` → `{items, counts, pattern:{kind, count, homes, resident?, home_id}}` ; `POST /eldercare/alerts/{id}/verdict {outcome}` |
| P09 Monthly summary | `GET /eldercare/homes/{id}/monthly?month=YYYY-MM` ; `POST /eldercare/homes/{id}/monthly/approve {month?, text?}` (core.approval `released`, push to linked family) |
| P10 Consent and pauses | `GET /eldercare/homes/{id}/consent` ; `POST /eldercare/homes/{id}/consent/withdraw {reason}` |

Home `state` values: `alert`, `check_in`, `offline`, `paused`, `learning`, `all_well`, `installing` (worst first). Closing an alert writes core.approval `signed`; marking a verdict writes `approved`. Every write calls `audit()`.
