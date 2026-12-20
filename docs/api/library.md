# Clinical library API (`/api/library`)

Spec and process: `docs/LIBRARY.md`. Always mounted (platform feature, not switched by `EH_MODULES`).
Permissions on module `platform`: **view** to read, **edit** to adopt / accept updates / queue checks, **approve** to
publish, reject and upload releases. `/feed` is public (hospital servers pull it). Every change is audited (`library.*`).

| Method | Path | Purpose | Response |
|---|---|---|---|
| GET | `/sources` | Sources with status | `{items:[{key,name,publisher,url,licence,adapter,kind:'codes'\|'clinical',enabled,needs_credentials,update_every_days,last_checked_at,check_requested_at,last_release_id,last_error,version,published_at,items,staged,configured,can_check,can_upload,online_verify}]}` |
| POST | `/sources/{key}/check?run_now=false` | Queue an update check for the worker (`run_now=true`: check now, in the request) | `{source,status:'queued'}` or `{source,status:'current'\|'staged'\|'published'\|'unchanged'\|'failed'\|'needs_upload'\|'error',version?,release_id?,message?}` |
| POST | `/sources/{key}/upload` multipart `file`, `version?`, `publish?` | Release file: LOINC zip / `Loinc.csv` / `LoincTableCore.csv`; SNOMED RF2 zip; MeSH `desc<year>.xml` (.gz/.zip); ICD tabulation txt/csv; AWaRe / EML / NLEM csv (columns in `app/library/adapters/csv_table.py`) | `{release, errors[], warnings[], unchanged}` |
| GET | `/releases?source=&status=&limit=` | Releases, newest first | `{items:[{id,source_key,source_name,version,released_on,fetched_at,status,counts,notes,approved_at,published_at,approved_by}]}` |
| GET | `/releases/{id}?change=added\|changed\|retired&limit=` | Release with change list | release + `errors[]` (validation errors / warnings), `scope[]`, `changes:[{code,change,before,after}]` |
| POST | `/releases/{id}/publish` | Publish a staged release (approve) | release; 409 when not staged |
| POST | `/releases/{id}/reject` `{reason?}` | Reject a staged release (approve) | release |
| GET | `/search?q=&kind=&source=&status=active\|retired\|all&verification=&limit=` | Dictionary + catalogue search: English prefix full text, synonyms, definitions, Bengali/Hindi labels (ILIKE). `kind` may be a comma list. Empty `q` lists items | `{q, items:[{id,source_key,pack,kind,code,display,labels,definition,synonyms,properties,refs,status,verification,version,adopted,adoptable}]}` |
| GET | `/concepts/{id}` | Item with refs resolved, verification detail, history, this hospital's adoption | concept + `refs:[{system,code,concept_id,official_display,official_status}]`, `verification_detail[]`, `source`, `history[]`, `adoption`, `adoptable` |
| GET | `/kinds` | Counts by kind and source | `{items:[{kind,source_key,active,verified,to_review}]}` |
| POST | `/adopt` `{concept_ids:[uuid]}` | Copy items into the hospital catalogue (edit) | `{adopted, items:[{concept_id,code,kind,status:'adopted'\|'already'\|'not_adoptable'\|'retired'\|'not_found',target_table?,target_id?,adoption_id?,message?}]}` |
| POST | `/adopt-all` `{kinds?:[kind]}` | Starter catalogue: adopt every active Euphoria item of the adoptable kinds not yet adopted (edit). Idempotent; rows the hospital already has under the same key are kept (linked when clearly the same, docs/LIBRARY.md) | `{adopted, linked, kinds:{kind:{adopted,linked,kept,already,skipped}}}` |
| GET | `/updates` | Adopted items with a newer published version | `{count, items:[{id,concept_id,code,kind,display,target_table,target_id,status,adopted_version,pending_version,changed_fields[],before,after}]}` |
| POST | `/updates/{adoption_id}/accept` | Apply the newer version to the hospital's rows (edit); closes the "Library update" task when none are left | `{id,concept_id,target_table,target_id,version,concept_status}`; 409 when nothing waits |
| GET | `/feed` | **Public** pack manifest | `{publisher, format:1, packs:[{pack,kind,version,title,items,review,sha256,bytes,url}]}` |
| GET | `/feed/{pack}.json` | **Public** pack file (exact bytes; header `X-Content-SHA256`) | pack JSON |

Tasks created (module `platform`, role operations lead): `library_release` (staged clinical release to approve),
`library_update` (adopted items changed), `library_review` (pack items whose official code is mismatched or retired).
