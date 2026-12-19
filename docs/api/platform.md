# Platform shell API

All paths are under `/api/platform`. Bearer token from `/api/auth/verify`. Everything is scoped to the signed-in user's organisation; every change writes `core.audit_log`.
Admin = operations lead, IT administrator or privacy officer (others get 403). Times are ISO-8601 UTC.

## Phone app (A01–A07)
| Method | Path | Purpose | Response |
|---|---|---|---|
| GET | `/staff-home?tab=now\|later\|done` | A01 staff home queue | `{first_name, tab, tasks: Task[], counts: {all,mine,role,urgent}, unread_alerts}` |
| GET | `/family-home?patient_id=` | A04 family home (Bengali-first; linked person defaults to the family link) | `{person:{id,full_name,age,phone,relation}, linked[], care_alert:{id,kind,at,status,title?,body?}\|null, report\|null, exercises:{total,done}, notifications[], runs_on_phone}` |
| POST | `/family-home/all-fine` `{patient_id, alert_id?}` | "সব ঠিক আছে": acknowledges the home alert, marks alerts read | `{ok}` |
| GET | `/alerts?filter=all\|unread\|urgent` | A05 alerts grouped | `{counts:{all,unread,urgent}, today: Alert[], earlier: Alert[]}`; Alert = `{id,title,body,created_at,read_at,unread,urgent,module,subject_table,subject_id}` |
| POST | `/alerts/{id}/read` · `/alerts/read-all` | Mark read | `{id,read}` · `{marked}` |
| GET | `/me/settings?platform=android\|ios` | A06/A07 settings | `{language:'en'\|'bn'\|'hi', text_size:'small'\|'medium'\|'large'\|'extra_large', app_lock, app_lock_label, on_device_ai:{title,items[]}, consents[]}` |
| PUT | `/me/settings` `{language?, text_size?, app_lock?, platform}` | Save settings | same as GET |
| POST | `/devices` `{platform: android\|ios\|web, push_token?, app_version?, app_lock_enabled}` | Register this phone after sign-in, and again when the FCM token or app lock changes. Upserts `core.device` (one row per user + platform + token); a token signed in by another person is taken off the previous user's device. Audited (`device.register` / `device.update`) | `{id}` |
| DELETE | `/devices/{id}` | Sign-out: forget this phone (own devices only, else 404). A device referenced by consultations or physio sessions is kept with its token cleared. Audited (`device.remove`) | `{id, removed: true}` |

A02/A03 use `/api/auth/organisations`, `/api/auth/request-code`, `/api/auth/verify`, `/api/auth/me` (role → home route).
`/api/auth/me` and `/api/health` also return `modules`: the product modules switched on by `EH_MODULES` (hide the others).

## Suite home and tasks (P01, P03)
| Method | Path | Purpose | Response |
|---|---|---|---|
| GET | `/home` | Suite home | `{greeting, first_name, organisation, stats:{waiting,urgent,mine,done_today}, counts, modules:[{key,name,waiting,urgent,oldest_minutes,trend[7]}], queue: Task[8], engines: Engine[], ai:{cloud_calls,busy,down}, unread_alerts}` |
| GET | `/tasks?filter=all\|mine\|role\|urgent&module=&status=open\|closed` | Cross-module queue | `{counts, items: Task[]}` |
| GET | `/tasks/{id}` | Task with AI-read fields + sources | `Task & {fields:[{label,value,confidence,needs_check,source,line,page_no}], document, history[], role_label}` |
| POST | `/tasks` `{module,title,kind?,detail?,priority?,patient_id?,assigned_to_user_id?,role_key?,due_at?}` | Create | detail |
| PATCH | `/tasks/{id}` `{priority?,status?,assigned_to_user_id?,role_key?}` | Update | detail |
| POST | `/tasks/{id}/approve` `{reason?}` · `/send-back` `{reason}` · `/close` | Decide (writes core.approval) | `{id,status,outcome}` |

Task = `{id, module, module_name, kind, title, detail, priority:'urgent'\|'high'\|'normal', status, created_at, waiting_minutes, waiting_label:'12 min', wait_status:'critical'\|'watch'\|'neutral', patient:'Name, 58', place, bed, assigned_to, assigned_role, mine, next_step}`.

## Administration (P04–P09)
| Method | Path | Purpose |
|---|---|---|
| GET | `/users?status=all\|active\|invited\|suspended&search=` | `{counts, items:[{id,full_name,phone,email,status,last_sign_in_at,roles:[{key,name}],needs_role}]}` |
| POST | `/users` `{full_name,phone?,email?,role_keys[],language?}` | Invite (status invited) |
| PATCH | `/users/{id}` `{full_name?,phone?,email?,status?,role_keys?,reason?}` · POST `/users/{id}/suspend` · `/activate` | Edit, roles, pause |
| GET | `/roles` | `{modules:[{key,name}], items:[{id,key,name,members,access:{module:'none'\|'view'\|'approve'}}]}` |
| PUT | `/roles/{id}/permissions` `{access:{module: level}}` | Change role access |
| GET | `/rules?status=all\|draft\|in_review\|approved` | Rule packs + templates `{counts, items:[{kind:'pack'\|'template',id,module,name,status,version,approver,languages}]}` |
| GET | `/rules/pack/{id}` · `/rules/template/{id}?language=bn` | Versions; template has `compare:{before,after,gloss}`, `steps:[clinical, final]` |
| POST | `/rules` `{kind,module,key,name,definition?,bodies?}` · `/rules/{kind}/{id}/versions` · `/submit` · `/approve` · `/send-back {reason}` | Draft → review → approved |
| GET | `/audit?since&until&user_id&module&action&actor=person\|ai\|system&search&before_id&limit` | `{total, items:[{id,occurred_at,user_name,actor,module,action,before,after,ip,failed}], has_more, by_actor}` |
| GET | `/audit/facets` · `/audit.csv?…` | Filter options + 7-day chart · CSV download (audited) |
| GET | `/ai` | Engines (queue, done_today, avg_seconds), by_hour, by_module, cloud_calls=0, storage, backup, connections summary |
| POST | `/ai/engines/{id}/restart` · `/ai/backup` · GET `/ai/activity` | Restart, back up now, today's jobs |
| GET | `/consent?state=all\|active\|asked_to_stop\|withdrawn` · POST `/consent/{id}/withdraw` | Consent records (+ by_purpose) |
| GET | `/data-requests` · POST `/data-requests/{id}` `{decision:'approve'\|'refuse'\|'take', note?}` | Deletion/export queue; `stage: waiting\|with_me\|with_other\|deleted\|done\|refused` |
| GET | `/retention` · PUT `/retention/{id}` `{keep_days:null\|0\|n, basis?, reason?}` | `label`: `[RETENTION PERIOD]`, `Not kept`, or `n days`; `history[]` |
| GET | `/connections?status=all\|ok\|failing` | `{counts, items:[{id,name,system_kind,method,direction,carries,status,last_exchange_at,last_error,recent:[run],fix_steps?,waiting_items?}]}` |
| POST | `/connections` · PATCH `/connections/{id}` · POST `/connections/{id}/test` · GET `/connections/{id}/runs` | Add, edit, try again / test, run history |
