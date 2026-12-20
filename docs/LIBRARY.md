# Clinical library: content packs, official sources and live updates

Everything the hospital picks from (lab tests, investigations, clinical examinations, exercises, note templates,
message templates, medicines, organisms, antibiotics, and the medical dictionary) comes from one **library**.
The library is filled from two kinds of source, both versioned, diffed and reviewed before anything changes in a
hospital's own catalogue:

1. **Official terminologies**, pulled from the bodies that publish them (adapters in `backend/app/library/adapters/`):

| Source key | What it gives | Publisher | How it is fetched | Licence / access |
|---|---|---|---|---|
| `loinc` | Lab and clinical observation codes, names, units | Regenstrief Institute | FHIR terminology server `fhir.loinc.org` (`$lookup`, `$validate-code`) or the release zip (`LoincTableCore.csv`) uploaded by an admin | Free; account needed (EH_LOINC_USER / EH_LOINC_PASSWORD) |
| `icd11` | Diagnoses (ICD-11 MMS) | WHO | WHO ICD API `id.who.int` (OAuth client credentials) | Free; register at icd.who.int (EH_WHO_ICD_CLIENT_ID / _SECRET) |
| `icd10` | Diagnoses (ICD-10 2019; Indian claims still use it) | WHO | WHO ICD API, release 10 | As above |
| `snomed_ct` | Clinical findings, procedures, body sites | SNOMED International; India: NRCeS (free in member countries) | RF2 snapshot zip uploaded by an admin | Affiliate licence (free in India) |
| `mesh` | Medical dictionary headings, definitions (scope notes), synonyms | US National Library of Medicine | MeSH lookup + SPARQL API `id.nlm.nih.gov/mesh` (public, no key) or `desc<year>.xml` upload | Public domain-like NLM terms |
| `who_aware` | Antibiotic Access / Watch / Reserve groups | WHO | Spreadsheet upload (yearly list) | CC BY-NC-SA 3.0 IGO |
| `who_eml`, `nlem_india` | Essential medicines | WHO; Govt of India (NLEM) | CSV upload | Public |
| `ucum` | Units | Regenstrief | Built in (unit validation) | Free |

2. **Euphoria content packs** (`backend/library/packs/*.json`), written by clinicians and cross-referenced to the
   official codes above. Packs are published on a **feed** (`GET /api/library/feed`) by the Euphoria central
   server; every hospital server pulls it (`EH_LIBRARY_FEED_URL`), so content updates reach all customers without
   a software release.

## Process (the same for both kinds)

```
check (worker, daily)  ->  fetch  ->  stage + validate  ->  diff against the current release  ->  release
      -> publish (codes: automatic after validation; clinical content: needs a clinician's approval)
      -> each hospital: items it adopted that changed become a "Library update" task; a reviewer accepts per item
```

* Nothing a hospital uses is ever changed silently. Adopted items keep the version they were adopted at until a
  reviewer accepts the update.
* Every pack item that carries an official code (`refs`) is **verified** against the latest official release when it
  is available: code exists, is active, and its name matches. Results: `verified`, `mismatch`, `retired`, `unchecked`.
  Mismatches and retired codes become review tasks.
* Every release records source, version, date, checksum, item counts and the change list (added / changed / retired).

## Database (`db/library.sql`, schema `library`, additive; `db/schema.sql` is not changed)

* `library.source` - one row per source key above (+ `euphoria`): name, publisher, url, licence, adapter, enabled,
  needs_credentials, update_every_days, last_checked_at, last_release_id, last_error.
* `library.release` - source_key, version, released_on, fetched_at, checksum, status
  (`staged`,`published`,`rejected`,`superseded`,`failed`), counts jsonb, notes, approved_by_user_id, approved_at.
* `library.concept` - source_key, kind, code, display, labels jsonb (`{"bn": "...", "hi": "..."}`), definition,
  properties jsonb (kind-specific, below), refs jsonb, synonyms text[], status (`active`,`retired`),
  verification (`verified`,`mismatch`,`retired`,`unchecked`), first/last release ids, search tsvector;
  unique (source_key, kind, code) (a code may be reused by another kind: term ESR and lab test ESR).
* `library.change` - release_id, concept code, change (`added`,`changed`,`retired`), before / after jsonb.
* `library.adoption` - org_id, concept_id, target_table, target_id, adopted_version, pending_version, status.

### Implementation notes (columns beyond the list above)

* `source`: also `kind` (`codes` publish after validation, `clinical` need approval), `check_requested_at` (a check
  queued from the API for the worker), `state` jsonb (published pack versions + sha256, used by the feed).
* `release`: also `errors` jsonb (validation errors of a `failed` release, warnings otherwise), `scope` text[] (packs the
  release covers; retirement only happens inside that scope, so one pack's release never retires another's items),
  `published_at`. Staged items live in the `change` rows (`after` = the full item) until publish applies them.
* `concept`: also `pack`, `version` (release version that last changed it; what adoptions compare), `verification_detail`
  (per ref result), `verified_at`. Search = generated tsvector (English + simple config) with GIN index, plus plain ILIKE
  over English / Bengali / Hindi names and synonyms.
* `change`: also `kind` (diff, publish and retirement are keyed by kind + code).
* Items whose `properties.verify` lists open points stay `unchecked`, with the points in `verification_detail`.
* Adopting an antibiotic writes `ddd_grams` only when `ddd_unit` is grams (colistin's DDD is in MU).
* `adoption`: also `snapshot` (the item as adopted, shown next to an update), `adopted_by_user_id`; status `current`,
  `update_available`, `retired` (retirement waiting for review).
* Official sources store their items as kinds `observation` (LOINC), `diagnosis` (ICD), `clinical_term` (SNOMED), `term`
  (MeSH, so dictionary search finds them), `antibiotic` (AWaRe), `drug` (EML / NLEM). Required properties per kind are
  only enforced for clinical packs; official sources need code + display. Units are a warning-only UCUM sanity check.
* A pack that fails validation is left out of the release and reported; the other packs still load. A first load of a
  source (seeding, `load-packs` on an empty library) publishes without approval.
* Checks: the worker job `library` runs queued checks always, and with `EH_LIBRARY_SYNC=on` every source whose
  `update_every_days` (or `EH_LIBRARY_CHECK_HOURS`, default 24, for the pack feed) has passed. LOINC, SNOMED, AWaRe /
  EML / NLEM ship files: their check reports "upload the release" (`last_error`). The WHO ICD crawl walks the API (one
  request per entity) only when the release id changes; uploading the tabulation file is faster.
* Online verification (LOINC `$lookup`, WHO ICD codeinfo, MeSH lookup) is used for refs whose source is not loaded
  locally, when credentials are set, from `python -m app.library verify --online` or after the worker publishes packs
  with sync on. At most 300 lookups per run. With `EH_LIBRARY_SYNC=on` the worker's `verify` job also re-checks pack
  items continuously, oldest-checked first, 150 per tick (one worker at a time, advisory lock), so every item is
  re-verified about every `EH_LIBRARY_CHECK_HOURS`.
* CLI: `python -m app.library sync [--source KEY]`, `load-packs [--if-empty] [--dir] [--publish|--stage]`,
  `verify [--online]`, `adopt-all [--org ID|--all] [--kinds a,b] [--if-auto]`. Seeding (`python -m seeds.run`) loads all
  packs as the first published release, then adopts the starter catalogue into the demo hospital (below).

## Pack file format (`backend/library/packs/<pack>.json`)

```json
{
  "pack": "lab_tests",
  "kind": "lab_test",
  "version": "2026.12.1",
  "title": "Laboratory tests",
  "publisher": "Euphoria Health clinical content",
  "sources": [{"key": "loinc", "citation": "LOINC (Regenstrief Institute)", "url": "https://loinc.org"}],
  "review": {"status": "draft", "note": "Reference ranges are typical adult ranges; each lab must confirm its own."},
  "items": [ { "code": "HB", "display": "Haemoglobin", "labels": {"bn": "হিমোগ্লোবিন", "hi": "हीमोग्लोबिन"},
               "refs": [{"system": "loinc", "code": "718-7"}], "properties": { } } ]
}
```

Common item fields: `code` (stable, unique in the pack, UPPER_SNAKE or short lab code), `display` (English),
`labels` (bn, hi), optional `definition` (plain English), `synonyms`, `refs` (official codes: `system` is a
source key, `code` the official code; include only codes you are sure of; the importer verifies them),
`properties` (by kind):

| kind | properties |
|---|---|
| `lab_test` | `unit` (UCUM), `specimen`, `group` (panel/department), `ranges` [{`sex` null/female/male, `age_min`, `age_max`, `low`, `high`}], `critical` {`low`,`high`}, `fasting` bool, `explain` {en,bn,hi} one plain sentence |
| `investigation` | `modality` (xray, ultrasound, ct, mri, nuclear, ecg, echo, endoscopy, function, pathology, other), `body_site`, `contrast` bool, `preparation` {en,bn,hi}, `duration_minutes` |
| `exam` | `system` (general, cvs, rs, abdomen, cns, msk, ent, eye, skin, obstetric, ...), `steps` [text], `normal` text, `findings` [text] |
| `note_template` | `specialty`, `sections` [{`key`,`title`,`guidance`}] |
| `message_template` | `module`, `body` {en,bn,hi} with `{placeholders}` |
| `exercise` | `body_region`, `category` (rom, strength, stretch, balance, breathing, functional, neuro), `position` (supine, prone, side_lying, sitting, standing), `equipment`, `joints_measured` [knee, hip, shoulder, elbow, ankle, wrist, spine, neck], `drawing_key`, `limits` {`angle_min`,`angle_max`,`target`,`hold`} or null, `camera_position`, `dose` {`sets`,`reps`}, `steps` {en,bn,hi: [text]}, `cues` [{`key`,`en`,`bn`,`hi`}], `indications` [text], `precautions` [text], `evidence` [citation] |
| `term` (dictionary) | `category` (anatomy, condition, symptom, test, procedure, drug_class, general), `definition_bn`, `definition_hi` (plain language) |
| `drug` | `generic_name`, `forms` [{`form`,`strengths`[]}], `atc` (in refs as system `atc`), `nlem` bool, `who_eml` bool, `aliases` [brand-neutral common names] |
| `organism` | `gram` (positive/negative/other), `watchlist` bool (WHO priority pathogens) |
| `antibiotic` | `drug_class`, `aware` (access/watch/reserve), `ddd_grams` (WHO ATC/DDD, oral or parenteral as noted) |

## Adopting into a hospital's catalogue

`POST /api/library/adopt {concept_ids}` copies items into the module tables and records `library.adoption`:
lab_test -> `reports.lab_test` + `reports.reference_range`; exercise -> `physio.exercise` + `exercise_setting` +
`exercise_cue`; note_template -> `scribe.note_template` + sections; drug -> `scribe.formulary_item` + aliases;
organism / antibiotic -> `infection.organism` / `infection.antibiotic`; message_template -> `core.template` +
`template_version`. `term`, `investigation`, `exam` are used straight from the library (dictionary search, Scribe
suggestions).

### Starter catalogue (adopt everything)

A hospital should not start with an empty catalogue, so by default every active `euphoria` item of the adoptable kinds
is adopted into each organisation (`adopt_all` in `backend/app/library/adopt.py`; about 1,700 items in well under a
second, set-based). It runs:

* when seeding (`python -m seeds.run`, demo hospital);
* on every API start of a deployment (`python -m app.library adopt-all --all --if-auto` in `deploy/staging/docker-compose.yml`,
  after `load-packs`; a failure is logged and the API still starts);
* after every publish of a `euphoria` release (items new in that release reach every hospital; worker sync, approval
  on the Library page, `load-packs`);
* by hand: `python -m app.library adopt-all [--org ID] [--kinds lab_test,exercise]`, or `POST /api/library/adopt-all`
  (platform edit) from the Library page.

The automatic runs follow `EH_LIBRARY_AUTO_ADOPT` (on/off, default on); the command without `--if-auto`, the API call and
seeding always run. Organisations are only created by seeding / SQL today; a new organisation gets its catalogue at the
next API start (or by running the command).

It is idempotent (items already adopted are skipped; running twice adds nothing), and **a row the hospital already
has under the same key is never changed**. Such rows are linked (a `library.adoption` with the library item's snapshot,
so later library versions arrive as Library updates for review) only when it is clearly the same thing:

| kind | same key | linked when | otherwise |
|---|---|---|---|
| lab_test | code | units match (case, spaces and µ/u ignored) | kept unlinked (e.g. the demo's WBC in /µL vs the library's 10*3/uL) |
| exercise | key (`lower(code)`) | always | - |
| note_template | specialty | name matches too | kept unlinked (the hospital's own template for that specialty stays the only one) |
| drug | generic name (case-insensitive) | exactly one formulary row has it | kept unlinked (e.g. separate tablet and syrup rows) |
| organism, antibiotic | code | always | - |
| message_template | module + key | always | - |

Unlinked rows never change; explicitly adopting that item later (Library page) does update the row, as before.
New rows: lab tests (with reference ranges), exercises (with camera settings and voice cues), medicines (with aliases),
organisms and antibiotics are active; their clinical review state stays visible on the Library pages (pack review status,
verification). Note templates are created as `draft` (doctors approve them in Scribe > Templates); message templates as
`in_review` (approved per organisation).

## API (all under `/api/library`, platform permissions: view to read, edit to adopt, approve to publish)

* `GET /sources` - sources with status, version, item count, last check, last error.
* `POST /sources/{key}/check` - run the source's update check now (queues a job).
* `POST /sources/{key}/upload` - upload a release file (LOINC zip, SNOMED RF2, AWaRe sheet...).
* `GET /releases?source=` , `GET /releases/{id}` (with change list), `POST /releases/{id}/publish`, `POST /releases/{id}/reject`.
* `GET /search?q=&kind=&source=&limit=` - dictionary and catalogue search (Bengali and Hindi labels too).
* `GET /concepts/{id}` - item with refs and verification.
* `POST /adopt`, `POST /adopt-all {kinds?}` (starter catalogue, idempotent), `GET /updates` (adopted items with a newer version), `POST /updates/{adoption_id}/accept`.
* `GET /feed` (public: manifest of packs with version + sha256), `GET /feed/{pack}.json`.
* Also `GET /kinds` (counts by kind and source); `POST /sources/{key}/check?run_now=true` runs the check in the request.

## Settings

`EH_LIBRARY_SYNC` (on/off, worker), `EH_LIBRARY_FEED_URL` (central feed to pull; empty = this server publishes its
own packs), `EH_LIBRARY_CHECK_HOURS` (24), `EH_LIBRARY_PACKS_DIR` (default `backend/library/packs`),
`EH_LIBRARY_TIMEOUT_SECONDS` (30), `EH_LIBRARY_AUTO_ADOPT` (on/off, default on: starter catalogue above), `EH_LOINC_USER`, `EH_LOINC_PASSWORD`, `EH_WHO_ICD_CLIENT_ID`, `EH_WHO_ICD_CLIENT_SECRET`
(endpoints overridable: `EH_LOINC_FHIR_URL`, `EH_WHO_ICD_TOKEN_URL`, `EH_WHO_ICD_API_URL`, `EH_MESH_API_URL`,
`EH_MESH_FILES_URL`). Full endpoint list: `docs/api/library.md`.

## Clinical safety

Pack content is reviewed by clinicians before `review.status` becomes `approved`. Reference ranges are typical adult
ranges for orientation only: each lab must set its own. Bengali and Hindi wording needs a native-speaker review.
