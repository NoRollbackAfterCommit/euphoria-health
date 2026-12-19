-- Euphoria Health suite: PostgreSQL database structure
-- Generated 2026-12-18. Tested by loading into PostgreSQL 19 (PGlite build). Uses only features available since PostgreSQL 13; not tested on older versions.
-- Eight schemas: core (shared platform) and one per module. Run once on an empty database.
-- Conventions: one schema per module; uuid keys; every business row carries org_id (tenant);
-- states are text with CHECK lists; AI-read values keep a link to their source page; approvals and audit are central.
-- gen_random_uuid() is built in from PostgreSQL 13, so no extension is needed.


-- ============================================================================
-- Shared platform  (schema core)
-- ============================================================================
create schema core;

create table core.organisation (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  kind text not null check (kind in ('hospital','lab','clinic','care_agency')),
  city text,
  state text,
  default_language text not null default 'en' check (default_language in ('en','bn','hi')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table core.organisation is 'A customer: one hospital group, lab, clinic or care agency. The tenant key for every other table.';

create table core.facility (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  name text not null,
  kind text not null check (kind in ('hospital','lab','clinic','branch')),
  code text,
  address_line text,
  city text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, code)
);
comment on table core.facility is 'A site of an organisation where work happens.';

create table core.ward (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  facility_id uuid not null references core.facility(id),
  name text not null,
  code text,
  beds integer,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (facility_id, code)
);
comment on table core.ward is 'A ward or unit inside a facility. Used by Claims, Aftercare and Infection Watch.';

create table core.app_user (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  full_name text not null,
  phone text,
  email text,
  preferred_language text not null default 'en' check (preferred_language in ('en','bn','hi')),
  kind text not null default 'staff' check (kind in ('staff','patient','family')),
  status text not null default 'active' check (status in ('invited','active','suspended')),
  last_sign_in_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, phone),
  unique (org_id, email)
);
comment on table core.app_user is 'Anyone who signs in: staff on the portal and app, patients and family in the app. [app-sync]';

create table core.role (
  id uuid primary key default gen_random_uuid(),
  org_id uuid references core.organisation(id),
  key text not null,
  name text not null,
  description text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, key)
);
comment on table core.role is 'A named set of permissions, such as pathologist or insurance desk. org_id is null for built-in roles.';

create table core.role_permission (
  role_id uuid not null references core.role(id) on delete cascade,
  module text not null,
  action text not null,
  primary key (role_id, module, action)
);
comment on table core.role_permission is 'What a role may do in each module (view, edit, approve, administer).';

create table core.user_role (
  user_id uuid not null references core.app_user(id) on delete cascade,
  role_id uuid not null references core.role(id),
  facility_id uuid references core.facility(id),
  granted_at timestamptz not null default now(),
  primary key (user_id, role_id)
);
comment on table core.user_role is 'Roles held by a user, optionally limited to one facility.';

create table core.device (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  user_id uuid references core.app_user(id),
  platform text not null check (platform in ('android','ios','web','desktop','edge_box')),
  push_token text,
  app_version text,
  app_lock_enabled boolean not null default false,
  last_seen_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table core.device is 'A phone, browser or home box registered to a user. [app-sync]';

create table core.patient (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  mrn text,
  full_name text not null,
  date_of_birth date,
  sex text check (sex in ('female','male','other')),
  phone text,
  preferred_language text not null default 'bn' check (preferred_language in ('en','bn','hi')),
  abha_number text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, mrn)
);
comment on table core.patient is 'A person receiving care. Shared by every module. [app-sync]';

create table core.patient_contact (
  id uuid primary key default gen_random_uuid(),
  patient_id uuid not null references core.patient(id) on delete cascade,
  full_name text not null,
  relation text,
  phone text,
  is_primary boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table core.patient_contact is 'Family or other contacts of a patient.';

create table core.patient_app_link (
  patient_id uuid not null references core.patient(id) on delete cascade,
  user_id uuid not null references core.app_user(id) on delete cascade,
  relation text not null check (relation in ('self','family','caregiver')),
  linked_at timestamptz not null default now(),
  primary key (patient_id, user_id)
);
comment on table core.patient_app_link is 'Which app users may see which patient (self or family). [app-sync]';

create table core.encounter (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  facility_id uuid references core.facility(id),
  ward_id uuid references core.ward(id),
  kind text not null check (kind in ('inpatient','outpatient','home')),
  bed text,
  admitted_at timestamptz,
  discharged_at timestamptz,
  attending_user_id uuid references core.app_user(id),
  external_ref text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table core.encounter is 'One stay, visit or home-care episode of a patient.';

create table core.document (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid references core.patient(id),
  encounter_id uuid references core.encounter(id),
  source text not null check (source in ('upload','camera','api','watched_folder','email')),
  doc_type text,
  file_uri text not null,
  sha256 text,
  mime_type text,
  page_count integer,
  quality text not null default 'ok' check (quality in ('ok','partial','unreadable')),
  uploaded_by_user_id uuid references core.app_user(id),
  received_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table core.document is 'Any file the suite reads: lab report, discharge summary, bill, photo of a paper. The file itself stays on the customer''s storage.';

create table core.document_page (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references core.document(id) on delete cascade,
  page_no integer not null,
  image_uri text,
  text_uri text,
  width integer,
  height integer,
  unique (document_id, page_no)
);
comment on table core.document_page is 'One page of a document. Source links point here.';

create table core.consent (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  purpose text not null check (purpose in ('report_delivery','aftercare_calls','scribe_recording','physio_tracking','eldercare_monitoring','data_sharing')),
  given_by text not null check (given_by in ('patient','guardian')),
  method text not null check (method in ('spoken','tap','signed')),
  language text check (language in ('en','bn','hi')),
  wording_shown text,
  given_at timestamptz not null default now(),
  withdrawn_at timestamptz,
  recorded_by_user_id uuid references core.app_user(id),
  evidence_document_id uuid references core.document(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table core.consent is 'A recorded consent for one purpose, with how and when it was given and withdrawn. [app-sync]';

create table core.ai_engine (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  key text not null check (key in ('document_reader','speech_to_text','text_to_speech','note_model','pose_tracker','rules')),
  name text not null,
  model_name text,
  model_version text,
  runs_on text not null check (runs_on in ('phone','desktop','server','edge_box')),
  tier smallint not null check (tier between 0 and 2),
  status text not null default 'ready' check (status in ('ready','busy','down')),
  last_restart_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, key, runs_on)
);
comment on table core.ai_engine is 'A local engine or open model installed for this customer. No cloud AI is recorded here because none is called.';

create table core.ai_job (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  engine_id uuid not null references core.ai_engine(id),
  module text not null,
  subject_table text,
  subject_id uuid,
  status text not null default 'queued' check (status in ('queued','running','done','failed')),
  queued_at timestamptz not null default now(),
  started_at timestamptz,
  finished_at timestamptz,
  duration_ms integer,
  error text
);
comment on table core.ai_job is 'One run of a local engine on one item, for queue length and timing.';

create table core.extraction (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  document_id uuid not null references core.document(id) on delete cascade,
  ai_job_id uuid references core.ai_job(id),
  engine text not null,
  model_version text,
  status text not null default 'queued' check (status in ('queued','running','done','failed')),
  started_at timestamptz,
  finished_at timestamptz,
  error text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table core.extraction is 'One reading of a document by the document reader.';

create table core.extracted_field (
  id uuid primary key default gen_random_uuid(),
  extraction_id uuid not null references core.extraction(id) on delete cascade,
  page_id uuid references core.document_page(id),
  field_key text not null,
  value_text text,
  value_num numeric,
  unit text,
  confidence numeric(4,3),
  bbox jsonb,
  needs_check boolean not null default false,
  corrected_value_text text,
  corrected_by_user_id uuid references core.app_user(id),
  corrected_at timestamptz
);
comment on table core.extracted_field is 'One value read from a page, with its position, confidence and any correction by staff. The source of every source chip.';

create table core.rule_pack (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  module text not null,
  key text not null,
  name text not null,
  status text not null default 'draft' check (status in ('draft','in_review','approved','retired')),
  current_version_id uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, module, key)
);
comment on table core.rule_pack is 'A named set of fixed rules: a claim checklist, range flags, cluster thresholds, escalation protocol.';

create table core.rule_pack_version (
  id uuid primary key default gen_random_uuid(),
  rule_pack_id uuid not null references core.rule_pack(id) on delete cascade,
  version_no integer not null,
  definition jsonb not null,
  change_note text,
  changed_by_user_id uuid references core.app_user(id),
  approved_by_user_id uuid references core.app_user(id),
  approved_at timestamptz,
  created_at timestamptz not null default now(),
  unique (rule_pack_id, version_no)
);
comment on table core.rule_pack_version is 'One version of a rule pack. Results record which version produced them.';
alter table core.rule_pack add constraint rule_pack_current_version_fk foreign key (current_version_id) references core.rule_pack_version(id);

create table core.template (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  module text not null,
  key text not null,
  name text not null,
  status text not null default 'draft' check (status in ('draft','in_review','approved','retired')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, module, key)
);
comment on table core.template is 'Approved wording: a lab explanation paragraph, a query reply, a message.';

create table core.template_version (
  id uuid primary key default gen_random_uuid(),
  template_id uuid not null references core.template(id) on delete cascade,
  version_no integer not null,
  language text not null check (language in ('en','bn','hi')),
  body text not null,
  approved_by_user_id uuid references core.app_user(id),
  approved_at timestamptz,
  created_at timestamptz not null default now(),
  unique (template_id, version_no, language)
);
comment on table core.template_version is 'The wording of a template in one language at one version.';

create table core.task (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  module text not null,
  kind text not null,
  title text not null,
  detail text,
  priority text not null default 'normal' check (priority in ('urgent','high','normal')),
  status text not null default 'open' check (status in ('open','in_progress','done','dismissed')),
  patient_id uuid references core.patient(id),
  encounter_id uuid references core.encounter(id),
  subject_table text,
  subject_id uuid,
  assigned_to_user_id uuid references core.app_user(id),
  assigned_role_id uuid references core.role(id),
  due_at timestamptz,
  closed_at timestamptz,
  closed_by_user_id uuid references core.app_user(id),
  outcome text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table core.task is 'Anything waiting for a person, from any module. Feeds the suite home, My tasks and the staff app. [app-sync]';

create table core.approval (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  module text not null,
  subject_table text not null,
  subject_id uuid not null,
  decision text not null check (decision in ('approved','sent_back','dismissed','released','signed')),
  reason text,
  decided_by_user_id uuid not null references core.app_user(id),
  decided_as_role text,
  decided_at timestamptz not null default now()
);
comment on table core.approval is 'A named person''s decision on an AI-prepared item. Nothing leaves the suite without a row here.';

create table core.notification (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  user_id uuid references core.app_user(id),
  patient_id uuid references core.patient(id),
  channel text not null check (channel in ('in_app','push','sms','whatsapp','call')),
  title text,
  body text,
  subject_table text,
  subject_id uuid,
  status text not null default 'queued' check (status in ('queued','sent','delivered','read','failed')),
  sent_at timestamptz,
  delivered_at timestamptz,
  read_at timestamptz,
  error text,
  created_at timestamptz not null default now()
);
comment on table core.notification is 'A message to a user or patient on any channel, with delivery state. [app-sync]';

create table core.audit_log (
  id bigint generated always as identity primary key,
  org_id uuid not null references core.organisation(id),
  occurred_at timestamptz not null default now(),
  user_id uuid references core.app_user(id),
  module text not null,
  action text not null,
  subject_table text,
  subject_id uuid,
  before jsonb,
  after jsonb,
  ip inet
);
comment on table core.audit_log is 'Append-only record of who changed what and when. Never updated or deleted by the application.';

create table core.connection (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  facility_id uuid references core.facility(id),
  name text not null,
  system_kind text not null check (system_kind in ('his','lab_system','pharmacy','clinic_software','whatsapp','telephony','fhir_server')),
  method text not null check (method in ('api','watched_folder','hl7','fhir','email','sip','file_export')),
  config jsonb not null default '{}',
  status text not null default 'ok' check (status in ('ok','failing','off')),
  last_exchange_at timestamptz,
  last_error text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table core.connection is 'A link to one of the customer''s own systems. The suite plugs in beside them.';

create table core.connection_run (
  id uuid primary key default gen_random_uuid(),
  connection_id uuid not null references core.connection(id) on delete cascade,
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  rows_read integer,
  rows_failed integer,
  status text not null default 'running' check (status in ('running','ok','failed')),
  error text
);
comment on table core.connection_run is 'One import or export through a connection.';

create table core.retention_policy (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  data_kind text not null,
  keep_days integer,
  basis text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, data_kind)
);
comment on table core.retention_policy is 'How long each kind of data is kept.';

create table core.data_request (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid references core.patient(id),
  kind text not null check (kind in ('delete','export','correct')),
  requested_at timestamptz not null default now(),
  requested_by text,
  status text not null default 'open' check (status in ('open','in_progress','done','refused')),
  handled_by_user_id uuid references core.app_user(id),
  completed_at timestamptz,
  note text
);
comment on table core.data_request is 'A patient''s request to delete, export or correct their data.';


-- ============================================================================
-- Lab Reports  (schema reports)
-- ============================================================================
create schema reports;

create table reports.lab_test (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  code text not null,
  name text not null,
  loinc_code text,
  unit text,
  specimen text,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, code)
);
comment on table reports.lab_test is 'The lab''s catalogue of tests.';

create table reports.reference_range (
  id uuid primary key default gen_random_uuid(),
  lab_test_id uuid not null references reports.lab_test(id) on delete cascade,
  sex text check (sex in ('female','male')),
  age_min_years numeric,
  age_max_years numeric,
  low numeric,
  high numeric,
  critical_low numeric,
  critical_high numeric,
  unit text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table reports.reference_range is 'The lab''s own normal and critical limits for a test, by sex and age.';

create table reports.report (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  encounter_id uuid references core.encounter(id),
  document_id uuid not null references core.document(id),
  lab_report_no text,
  collected_at timestamptz,
  reported_at timestamptz,
  received_at timestamptz not null default now(),
  status text not null default 'reading' check (status in ('reading','needs_check','on_hold','ready','sent','failed')),
  checked_by_user_id uuid references core.app_user(id),
  checked_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table reports.report is 'One finalised lab report as it moves from arrival to sent. [app-sync]';

create table reports.result (
  id uuid primary key default gen_random_uuid(),
  report_id uuid not null references reports.report(id) on delete cascade,
  lab_test_id uuid references reports.lab_test(id),
  test_name_as_printed text not null,
  value_text text,
  value_num numeric,
  unit text,
  range_low numeric,
  range_high numeric,
  range_text text,
  flag text not null default 'unknown' check (flag in ('normal','low','high','critical_low','critical_high','unknown')),
  needs_check boolean not null default false,
  extracted_field_id uuid references core.extracted_field(id),
  previous_result_id uuid references reports.result(id),
  position integer
);
comment on table reports.result is 'One test value on a report, flagged by fixed rules against the report''s own range. [app-sync]';

create table reports.critical_hold (
  id uuid primary key default gen_random_uuid(),
  report_id uuid not null references reports.report(id) on delete cascade,
  result_id uuid not null references reports.result(id),
  held_at timestamptz not null default now(),
  status text not null default 'held' check (status in ('held','released','escalated')),
  released_by_user_id uuid references core.app_user(id),
  released_at timestamptz,
  note text
);
comment on table reports.critical_hold is 'A critical value waiting for a pathologist before the patient sees it.';

create table reports.explanation (
  id uuid primary key default gen_random_uuid(),
  report_id uuid not null references reports.report(id) on delete cascade,
  language text not null check (language in ('en','bn','hi')),
  summary text,
  body text,
  audio_uri text,
  status text not null default 'draft' check (status in ('draft','approved','sent')),
  approved_by_user_id uuid references core.app_user(id),
  approved_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (report_id, language)
);
comment on table reports.explanation is 'The plain-language explanation of a report in one language, with its voice note. [app-sync]';

create table reports.explanation_part (
  id uuid primary key default gen_random_uuid(),
  explanation_id uuid not null references reports.explanation(id) on delete cascade,
  result_id uuid references reports.result(id),
  template_version_id uuid references core.template_version(id),
  position integer not null,
  rendered_text text not null
);
comment on table reports.explanation_part is 'One paragraph of an explanation and the approved template it came from.';

create table reports.faq (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  lab_test_id uuid not null references reports.lab_test(id),
  language text not null check (language in ('en','bn','hi')),
  question text not null,
  answer text not null,
  status text not null default 'draft' check (status in ('draft','approved','retired')),
  approved_by_user_id uuid references core.app_user(id),
  approved_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table reports.faq is 'Approved questions and answers per test. The only source of follow-up answers. [app-sync]';

create table reports.delivery (
  id uuid primary key default gen_random_uuid(),
  report_id uuid not null references reports.report(id) on delete cascade,
  explanation_id uuid references reports.explanation(id),
  channel text not null check (channel in ('whatsapp','app','sms','email')),
  recipient text,
  status text not null default 'queued' check (status in ('queued','sent','delivered','read','failed')),
  sent_at timestamptz,
  delivered_at timestamptz,
  read_at timestamptz,
  error text,
  created_at timestamptz not null default now()
);
comment on table reports.delivery is 'Each attempt to send a report and its explanation to the patient.';

create table reports.share_link (
  id uuid primary key default gen_random_uuid(),
  report_id uuid not null references reports.report(id) on delete cascade,
  created_by_user_id uuid references core.app_user(id),
  token_hash text not null unique,
  expires_at timestamptz not null,
  opened_count integer not null default 0,
  last_opened_at timestamptz,
  revoked_at timestamptz,
  created_at timestamptz not null default now()
);
comment on table reports.share_link is 'A time-limited link a patient creates to show a report to their doctor. [app-sync]';

create table reports.lab_setting (
  org_id uuid primary key references core.organisation(id),
  sender_name text,
  intake_methods text[] not null default '{}',
  languages text[] not null default '{en,bn}',
  hold_rule_pack_id uuid references core.rule_pack(id),
  branding jsonb not null default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table reports.lab_setting is 'Per-lab settings: sender name, how reports arrive, languages, hold rules.';


-- ============================================================================
-- Claims  (schema claims)
-- ============================================================================
create schema claims;

create table claims.scheme (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  key text not null,
  name text not null,
  payer_kind text not null check (payer_kind in ('government','tpa','insurer')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, key)
);
comment on table claims.scheme is 'An insurance scheme or payer the hospital claims from, such as PM-JAY or a private administrator.';

create table claims.package (
  id uuid primary key default gen_random_uuid(),
  scheme_id uuid not null references claims.scheme(id) on delete cascade,
  code text not null,
  name text not null,
  specialty text,
  rate numeric(12,2),
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (scheme_id, code)
);
comment on table claims.package is 'A treatment package of a scheme with its code and rate, as published by the payer.';

create table claims.checklist_item (
  id uuid primary key default gen_random_uuid(),
  rule_pack_version_id uuid not null references core.rule_pack_version(id) on delete cascade,
  package_id uuid references claims.package(id),
  doc_type text not null,
  stage text not null check (stage in ('preauth','claim')),
  is_mandatory boolean not null default true,
  note text
);
comment on table claims.checklist_item is 'A document a package requires, at one version of the checklist rules.';

create table claims.claim (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  encounter_id uuid references core.encounter(id),
  scheme_id uuid not null references claims.scheme(id),
  package_id uuid references claims.package(id),
  card_or_policy_no text,
  status text not null default 'open' check (status in ('open','checking','needs_fixes','ready','approved','submitted','queried','settled','rejected')),
  readiness text not null default 'not_ready' check (readiness in ('not_ready','needs_fixes','ready')),
  owner_user_id uuid references core.app_user(id),
  expected_discharge_on date,
  approved_by_user_id uuid references core.app_user(id),
  approved_at timestamptz,
  payer_reference text,
  submitted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table claims.claim is 'One claim file from admission to settlement. The suite prepares and checks; staff submit on the payer''s portal. [app-sync]';

create table claims.claim_document (
  id uuid primary key default gen_random_uuid(),
  claim_id uuid not null references claims.claim(id) on delete cascade,
  checklist_item_id uuid references claims.checklist_item(id),
  document_id uuid references core.document(id),
  doc_type text not null,
  state text not null default 'missing' check (state in ('missing','present','unreadable','not_needed')),
  provided_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table claims.claim_document is 'One line of a claim''s checklist and the document that satisfies it. [app-sync]';

create table claims.capture_request (
  id uuid primary key default gen_random_uuid(),
  claim_document_id uuid not null references claims.claim_document(id) on delete cascade,
  ward_id uuid references core.ward(id),
  requested_by_user_id uuid references core.app_user(id),
  assigned_to_user_id uuid references core.app_user(id),
  status text not null default 'open' check (status in ('open','captured','rejected','cancelled')),
  captured_document_id uuid references core.document(id),
  reject_reason text,
  created_at timestamptz not null default now(),
  done_at timestamptz
);
comment on table claims.capture_request is 'A request to ward staff to photograph a missing document with the app. [app-sync]';

create table claims.readiness_check (
  id uuid primary key default gen_random_uuid(),
  claim_id uuid not null references claims.claim(id) on delete cascade,
  rule_pack_version_id uuid references core.rule_pack_version(id),
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  verdict text check (verdict in ('not_ready','needs_fixes','ready')),
  run_by_user_id uuid references core.app_user(id)
);
comment on table claims.readiness_check is 'One run of the readiness rules over a claim file.';

create table claims.finding (
  id uuid primary key default gen_random_uuid(),
  readiness_check_id uuid not null references claims.readiness_check(id) on delete cascade,
  kind text not null check (kind in ('missing_document','mismatch','bill_outside_package','unreadable','other')),
  severity text not null check (severity in ('blocker','fix','note')),
  title text not null,
  detail text,
  field_key text,
  how_to_fix text,
  status text not null default 'open' check (status in ('open','fixed','accepted')),
  resolved_by_user_id uuid references core.app_user(id),
  resolved_at timestamptz
);
comment on table claims.finding is 'One problem the check found, with how to fix it.';

create table claims.finding_source (
  id uuid primary key default gen_random_uuid(),
  finding_id uuid not null references claims.finding(id) on delete cascade,
  document_id uuid references core.document(id),
  page_id uuid references core.document_page(id),
  extracted_field_id uuid references core.extracted_field(id),
  quote text
);
comment on table claims.finding_source is 'The page and value a finding points to. A mismatch has two or more rows.';

create table claims.bill_line (
  id uuid primary key default gen_random_uuid(),
  claim_id uuid not null references claims.claim(id) on delete cascade,
  document_id uuid references core.document(id),
  line_no integer,
  description text not null,
  amount numeric(12,2),
  covered text not null default 'unclear' check (covered in ('in_package','outside_package','unclear')),
  note text
);
comment on table claims.bill_line is 'One line of the hospital bill compared with the package.';

create table claims.payer_query (
  id uuid primary key default gen_random_uuid(),
  claim_id uuid not null references claims.claim(id) on delete cascade,
  received_at timestamptz not null default now(),
  query_text text not null,
  due_on date,
  status text not null default 'open' check (status in ('open','replied','closed')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table claims.payer_query is 'A question or objection raised by the payer on a submitted claim.';

create table claims.query_reply (
  id uuid primary key default gen_random_uuid(),
  payer_query_id uuid not null references claims.payer_query(id) on delete cascade,
  template_version_id uuid references core.template_version(id),
  body text not null,
  status text not null default 'draft' check (status in ('draft','approved','sent')),
  approved_by_user_id uuid references core.app_user(id),
  approved_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table claims.query_reply is 'The reply prepared from a template for a payer query.';

create table claims.query_reply_attachment (
  query_reply_id uuid not null references claims.query_reply(id) on delete cascade,
  page_id uuid not null references core.document_page(id),
  primary key (query_reply_id, page_id)
);
comment on table claims.query_reply_attachment is 'Supporting pages attached to a query reply.';

create table claims.claim_outcome (
  id uuid primary key default gen_random_uuid(),
  claim_id uuid not null references claims.claim(id) on delete cascade,
  outcome text not null check (outcome in ('settled','deducted','rejected')),
  claimed_amount numeric(12,2),
  settled_amount numeric(12,2),
  reason_code text,
  reason_text text,
  department text,
  decided_on date,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table claims.claim_outcome is 'What the payer finally decided. Reasons feed the monthly rule update.';


-- ============================================================================
-- Aftercare  (schema aftercare)
-- ============================================================================
create schema aftercare;

create table aftercare.protocol (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  condition_key text not null,
  name text not null,
  call_days smallint[] not null default '{1,3,7}',
  status text not null default 'draft' check (status in ('draft','approved','retired')),
  escalation_rule_pack_id uuid references core.rule_pack(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, condition_key)
);
comment on table aftercare.protocol is 'The follow-up plan for one condition: which days to call and how to escalate.';

create table aftercare.script (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  protocol_id uuid not null references aftercare.protocol(id) on delete cascade,
  name text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table aftercare.script is 'A fixed call script for a protocol.';

create table aftercare.script_version (
  id uuid primary key default gen_random_uuid(),
  script_id uuid not null references aftercare.script(id) on delete cascade,
  version_no integer not null,
  status text not null default 'draft' check (status in ('draft','in_review','approved','retired')),
  signed_off_by_user_id uuid references core.app_user(id),
  signed_off_at timestamptz,
  created_at timestamptz not null default now(),
  unique (script_id, version_no)
);
comment on table aftercare.script_version is 'One version of a script, signed off by a clinician before use.';

create table aftercare.script_question (
  id uuid primary key default gen_random_uuid(),
  script_version_id uuid not null references aftercare.script_version(id) on delete cascade,
  position integer not null,
  key text not null,
  kind text not null default 'choice' check (kind in ('yes_no','choice','number')),
  text_en text not null,
  text_bn text,
  text_hi text,
  audio_uri_bn text,
  audio_uri_hi text,
  audio_uri_en text,
  unique (script_version_id, key)
);
comment on table aftercare.script_question is 'One question of a script in three languages.';

create table aftercare.allowed_answer (
  id uuid primary key default gen_random_uuid(),
  script_question_id uuid not null references aftercare.script_question(id) on delete cascade,
  key text not null,
  label_en text not null,
  label_bn text,
  label_hi text,
  is_red_flag boolean not null default false,
  then_action text not null default 'continue' check (then_action in ('continue','raise_task','end')),
  next_question_id uuid references aftercare.script_question(id)
);
comment on table aftercare.allowed_answer is 'The fixed answers a spoken reply can be matched to, and what happens next.';

create table aftercare.enrolment (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  encounter_id uuid references core.encounter(id),
  protocol_id uuid not null references aftercare.protocol(id),
  script_version_id uuid references aftercare.script_version(id),
  consent_id uuid references core.consent(id),
  language text not null check (language in ('en','bn','hi')),
  phone text not null,
  enrolled_by_user_id uuid references core.app_user(id),
  enrolled_at timestamptz not null default now(),
  status text not null default 'active' check (status in ('active','completed','withdrawn')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table aftercare.enrolment is 'A discharged patient enrolled for follow-up calls. [app-sync]';

create table aftercare.scheduled_call (
  id uuid primary key default gen_random_uuid(),
  enrolment_id uuid not null references aftercare.enrolment(id) on delete cascade,
  day_offset smallint not null,
  due_at timestamptz not null,
  channel text not null default 'call' check (channel in ('call','whatsapp','app')),
  status text not null default 'scheduled' check (status in ('scheduled','reached','no_answer','retry','moved_to_whatsapp','failed','cancelled')),
  attempts smallint not null default 0,
  last_attempt_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table aftercare.scheduled_call is 'One planned contact with a patient (day 1, 3, 7). [app-sync]';

create table aftercare.call_attempt (
  id uuid primary key default gen_random_uuid(),
  scheduled_call_id uuid not null references aftercare.scheduled_call(id) on delete cascade,
  started_at timestamptz not null default now(),
  ended_at timestamptz,
  result text check (result in ('answered','no_answer','busy','failed')),
  recording_uri text,
  duration_s integer
);
comment on table aftercare.call_attempt is 'One telephone attempt with its recording.';

create table aftercare.answer (
  id uuid primary key default gen_random_uuid(),
  call_attempt_id uuid references aftercare.call_attempt(id) on delete cascade,
  scheduled_call_id uuid not null references aftercare.scheduled_call(id) on delete cascade,
  script_question_id uuid not null references aftercare.script_question(id),
  transcript text,
  matched_answer_id uuid references aftercare.allowed_answer(id),
  match_confidence numeric(4,3),
  is_unclear boolean not null default false,
  is_red_flag boolean not null default false,
  answered_at timestamptz not null default now()
);
comment on table aftercare.answer is 'A patient''s reply: what was heard and which allowed answer it matched. [app-sync]';

create table aftercare.red_flag (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  answer_id uuid not null references aftercare.answer(id),
  enrolment_id uuid not null references aftercare.enrolment(id),
  task_id uuid references core.task(id),
  raised_at timestamptz not null default now(),
  called_back_at timestamptz,
  outcome text check (outcome in ('advised','appointment_booked','admitted','no_contact','false_alarm')),
  outcome_note text,
  closed_by_user_id uuid references core.app_user(id),
  closed_at timestamptz
);
comment on table aftercare.red_flag is 'A worrying reply passed to the care coordinator, and what came of the callback. [app-sync]';

create table aftercare.follow_up_appointment (
  id uuid primary key default gen_random_uuid(),
  enrolment_id uuid not null references aftercare.enrolment(id) on delete cascade,
  due_on date not null,
  status text not null default 'to_book' check (status in ('to_book','confirmed','attended','missed')),
  confirmed_at timestamptz,
  note text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table aftercare.follow_up_appointment is 'The follow-up visit the hospital asked for. [app-sync]';

create table aftercare.satisfaction (
  id uuid primary key default gen_random_uuid(),
  enrolment_id uuid not null references aftercare.enrolment(id) on delete cascade,
  score smallint check (score between 1 and 5),
  comment text,
  recorded_at timestamptz not null default now()
);
comment on table aftercare.satisfaction is 'The patient''s rating at the end of follow-up.';

create table aftercare.calling_setting (
  org_id uuid primary key references core.organisation(id),
  calling_hours jsonb not null default '{}',
  max_retries smallint not null default 2,
  whatsapp_fallback boolean not null default true,
  caller_number text,
  consent_wording jsonb not null default '{}',
  telephony_connection_id uuid references core.connection(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table aftercare.calling_setting is 'Calling hours, retries, fallback channel and consent wording.';


-- ============================================================================
-- Scribe  (schema scribe)
-- ============================================================================
create schema scribe;

create table scribe.note_template (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  specialty text not null,
  name text not null,
  status text not null default 'approved' check (status in ('draft','approved','retired')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table scribe.note_template is 'The shape of a clinical note for one specialty.';

create table scribe.note_template_section (
  id uuid primary key default gen_random_uuid(),
  note_template_id uuid not null references scribe.note_template(id) on delete cascade,
  position integer not null,
  key text not null,
  title text not null,
  guidance text,
  unique (note_template_id, key)
);
comment on table scribe.note_template_section is 'One section of a note template: complaints, history, examination, assessment, plan.';

create table scribe.consultation (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  encounter_id uuid references core.encounter(id),
  doctor_user_id uuid not null references core.app_user(id),
  facility_id uuid references core.facility(id),
  device_id uuid references core.device(id),
  consent_id uuid references core.consent(id),
  started_at timestamptz not null default now(),
  ended_at timestamptz,
  status text not null default 'recording' check (status in ('recording','transcribing','draft_ready','needs_check','signed','cancelled')),
  languages text[] not null default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table scribe.consultation is 'One recorded consultation from consent to signed note. [app-sync]';

create table scribe.recording (
  id uuid primary key default gen_random_uuid(),
  consultation_id uuid not null references scribe.consultation(id) on delete cascade,
  audio_uri text not null,
  duration_s integer,
  stored_on text not null check (stored_on in ('phone','server')),
  sha256 text,
  delete_after timestamptz,
  deleted_at timestamptz,
  created_at timestamptz not null default now()
);
comment on table scribe.recording is 'The audio of a consultation. Deleted after signing unless clinic policy keeps it. [app-sync]';

create table scribe.transcript_segment (
  id uuid primary key default gen_random_uuid(),
  consultation_id uuid not null references scribe.consultation(id) on delete cascade,
  seq integer not null,
  speaker text not null check (speaker in ('doctor','patient','other')),
  language text check (language in ('en','bn','hi')),
  start_ms integer,
  end_ms integer,
  text text not null,
  unique (consultation_id, seq)
);
comment on table scribe.transcript_segment is 'One stretch of speech with speaker, language and timing. Note lines trace back here.';

create table scribe.note (
  id uuid primary key default gen_random_uuid(),
  consultation_id uuid not null references scribe.consultation(id) on delete cascade,
  note_template_id uuid references scribe.note_template(id),
  status text not null default 'draft' check (status in ('draft','signed')),
  signed_by_user_id uuid references core.app_user(id),
  signed_at timestamptz,
  export_status text not null default 'pending' check (export_status in ('pending','sent','failed','not_needed')),
  exported_at timestamptz,
  export_error text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table scribe.note is 'The structured clinical note. Issued only after the doctor signs. [app-sync]';

create table scribe.note_line (
  id uuid primary key default gen_random_uuid(),
  note_id uuid not null references scribe.note(id) on delete cascade,
  section_key text not null,
  position integer not null,
  text text not null,
  origin text not null default 'model' check (origin in ('model','doctor')),
  edited boolean not null default false
);
comment on table scribe.note_line is 'One line of a note, drafted by the local model or typed by the doctor. [app-sync]';

create table scribe.note_line_source (
  note_line_id uuid not null references scribe.note_line(id) on delete cascade,
  transcript_segment_id uuid not null references scribe.transcript_segment(id) on delete cascade,
  primary key (note_line_id, transcript_segment_id)
);
comment on table scribe.note_line_source is 'Which spoken words a note line came from.';

create table scribe.formulary_item (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  generic_name text not null,
  form text,
  strengths text[] not null default '{}',
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table scribe.formulary_item is 'A medicine on the clinic''s own list. Drafts are matched only against this list. [app-sync]';

create table scribe.formulary_alias (
  id uuid primary key default gen_random_uuid(),
  formulary_item_id uuid not null references scribe.formulary_item(id) on delete cascade,
  alias text not null
);
comment on table scribe.formulary_alias is 'Brand names and spoken forms a formulary item answers to.';

create table scribe.prescription (
  id uuid primary key default gen_random_uuid(),
  consultation_id uuid not null references scribe.consultation(id) on delete cascade,
  note_id uuid references scribe.note(id),
  status text not null default 'draft' check (status in ('draft','signed')),
  follow_up_on date,
  signed_by_user_id uuid references core.app_user(id),
  signed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table scribe.prescription is 'The prescription draft and its signed form. [app-sync]';

create table scribe.prescription_item (
  id uuid primary key default gen_random_uuid(),
  prescription_id uuid not null references scribe.prescription(id) on delete cascade,
  position integer not null,
  medicine_as_spoken text not null,
  formulary_item_id uuid references scribe.formulary_item(id),
  match_state text not null default 'unmatched' check (match_state in ('matched','unmatched','chosen_by_doctor')),
  strength text,
  frequency text,
  duration text,
  instructions text,
  source_segment_id uuid references scribe.transcript_segment(id)
);
comment on table scribe.prescription_item is 'One medicine as the doctor said it, matched to the formulary or marked for checking. [app-sync]';

create table scribe.investigation_request (
  id uuid primary key default gen_random_uuid(),
  prescription_id uuid not null references scribe.prescription(id) on delete cascade,
  test_name text not null,
  note text,
  source_segment_id uuid references scribe.transcript_segment(id)
);
comment on table scribe.investigation_request is 'A test the doctor asked for during the consultation.';

create table scribe.patient_summary (
  id uuid primary key default gen_random_uuid(),
  note_id uuid not null references scribe.note(id) on delete cascade,
  language text not null check (language in ('en','bn','hi')),
  body text not null,
  sent_at timestamptz,
  unique (note_id, language)
);
comment on table scribe.patient_summary is 'The plain-language summary given to the patient after signing.';

create table scribe.clinic_setting (
  org_id uuid primary key references core.organisation(id),
  audio_keep_days integer not null default 0,
  consent_wording jsonb not null default '{}',
  export_connection_id uuid references core.connection(id),
  default_template_id uuid references scribe.note_template(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table scribe.clinic_setting is 'Audio retention, consent wording and where signed notes are sent.';


-- ============================================================================
-- Infection Watch  (schema infection)
-- ============================================================================
create schema infection;

create table infection.organism (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  code text not null,
  name text not null,
  gram text check (gram in ('positive','negative','other')),
  is_watchlisted boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, code)
);
comment on table infection.organism is 'Organisms the lab reports, with the committee''s watch list.';

create table infection.antibiotic (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  code text not null,
  name text not null,
  drug_class text,
  ddd_grams numeric,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, code)
);
comment on table infection.antibiotic is 'Antibiotics tested and issued, with the defined daily dose used for consumption figures.';

create table infection.culture (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  encounter_id uuid references core.encounter(id),
  ward_id uuid references core.ward(id),
  lab_no text,
  sample_type text,
  collected_at timestamptz,
  reported_at timestamptz,
  outcome text not null check (outcome in ('positive','negative','contaminated')),
  document_id uuid references core.document(id),
  connection_run_id uuid references core.connection_run(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table infection.culture is 'One culture result imported from the lab system or read from a report.';

create table infection.isolate (
  id uuid primary key default gen_random_uuid(),
  culture_id uuid not null references infection.culture(id) on delete cascade,
  organism_id uuid not null references infection.organism(id),
  isolate_no smallint not null default 1,
  resistance_pattern text,
  unique (culture_id, isolate_no)
);
comment on table infection.isolate is 'An organism grown from a culture, with its resistance pattern.';

create table infection.susceptibility (
  id uuid primary key default gen_random_uuid(),
  isolate_id uuid not null references infection.isolate(id) on delete cascade,
  antibiotic_id uuid not null references infection.antibiotic(id),
  result text not null check (result in ('S','I','R')),
  mic numeric,
  unique (isolate_id, antibiotic_id)
);
comment on table infection.susceptibility is 'Susceptible, intermediate or resistant for one isolate and antibiotic. The antibiogram is computed from this.';

create table infection.patient_movement (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  encounter_id uuid references core.encounter(id),
  ward_id uuid not null references core.ward(id),
  bed text,
  moved_in_at timestamptz not null,
  moved_out_at timestamptz
);
comment on table infection.patient_movement is 'Admissions and transfers from the hospital system: who was in which ward and when.';

create table infection.patient_days (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  ward_id uuid not null references core.ward(id),
  month date not null,
  days integer not null,
  unique (ward_id, month)
);
comment on table infection.patient_days is 'Patient-days per ward per month, the denominator for rates.';

create table infection.ward_baseline (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  ward_id uuid not null references core.ward(id),
  organism_id uuid not null references infection.organism(id),
  window_days integer not null,
  baseline_rate numeric,
  computed_at timestamptz not null default now()
);
comment on table infection.ward_baseline is 'Each ward''s usual rate for an organism, against which today is compared.';

create table infection.cluster (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  ward_id uuid not null references core.ward(id),
  organism_id uuid not null references infection.organism(id),
  resistance_pattern text,
  first_isolate_at timestamptz,
  last_isolate_at timestamptz,
  isolate_count integer not null default 0,
  status text not null default 'possible' check (status in ('possible','confirmed','dismissed')),
  detected_at timestamptz not null default now(),
  rule_pack_version_id uuid references core.rule_pack_version(id),
  task_id uuid references core.task(id),
  reviewed_by_user_id uuid references core.app_user(id),
  reviewed_at timestamptz,
  review_reason text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table infection.cluster is 'A possible cluster flagged by rules and confirmed or dismissed by the infection control nurse. [app-sync]';

create table infection.cluster_isolate (
  cluster_id uuid not null references infection.cluster(id) on delete cascade,
  isolate_id uuid not null references infection.isolate(id),
  primary key (cluster_id, isolate_id)
);
comment on table infection.cluster_isolate is 'The isolates that make up a cluster.';

create table infection.ward_state (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  ward_id uuid not null references core.ward(id),
  as_of date not null,
  state text not null check (state in ('review_required','watch','routine')),
  note text,
  unique (ward_id, as_of)
);
comment on table infection.ward_state is 'The daily state of each ward shown on the ward map. [app-sync]';

create table infection.round_checklist (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  cluster_id uuid references infection.cluster(id),
  ward_id uuid not null references core.ward(id),
  done_by_user_id uuid references core.app_user(id),
  done_at timestamptz,
  items jsonb not null default '[]',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table infection.round_checklist is 'A ward-round checklist completed on the nurse''s phone. [app-sync]';

create table infection.definition (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  key text not null,
  title text not null,
  body text not null,
  version_no integer not null default 1,
  signed_off_by_user_id uuid references core.app_user(id),
  signed_off_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, key, version_no)
);
comment on table infection.definition is 'A surveillance definition the committee adopted, by version.';

create table infection.device_use (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  encounter_id uuid references core.encounter(id),
  ward_id uuid references core.ward(id),
  device_kind text not null check (device_kind in ('central_line','urinary_catheter','ventilator','other')),
  inserted_at timestamptz not null,
  removed_at timestamptz
);
comment on table infection.device_use is 'A device in place on a patient, for device-associated infection review.';

create table infection.dai_candidate (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  device_use_id uuid not null references infection.device_use(id),
  culture_id uuid references infection.culture(id),
  definition_id uuid references infection.definition(id),
  status text not null default 'candidate' check (status in ('candidate','meets_definition','does_not_meet')),
  evidence jsonb not null default '{}',
  decided_by_user_id uuid references core.app_user(id),
  decided_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table infection.dai_candidate is 'A possible device-associated infection for the nurse to judge against the adopted definition.';

create table infection.antibiotic_issue (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  ward_id uuid not null references core.ward(id),
  antibiotic_id uuid not null references infection.antibiotic(id),
  issued_on date not null,
  quantity_grams numeric not null,
  connection_run_id uuid references core.connection_run(id)
);
comment on table infection.antibiotic_issue is 'Antibiotics issued by the pharmacy to a ward, for consumption per 1,000 patient-days.';

create table infection.committee_report (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  month date not null,
  status text not null default 'draft' check (status in ('draft','final')),
  body jsonb not null default '{}',
  prepared_by_user_id uuid references core.app_user(id),
  finalised_at timestamptz,
  export_uri text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, month)
);
comment on table infection.committee_report is 'The monthly infection control committee report.';


-- ============================================================================
-- Physio  (schema physio)
-- ============================================================================
create schema physio;

create table physio.exercise (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  key text not null,
  name text not null,
  name_bn text,
  body_region text,
  joints_measured text[] not null default '{}',
  drawing_key text,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, key)
);
comment on table physio.exercise is 'An exercise in the clinic''s library. [app-sync]';

create table physio.exercise_setting (
  id uuid primary key default gen_random_uuid(),
  exercise_id uuid not null references physio.exercise(id) on delete cascade,
  angle_min numeric(5,1),
  angle_max numeric(5,1),
  default_target_angle numeric(5,1),
  default_hold_seconds integer,
  camera_position text,
  updated_by_user_id uuid references core.app_user(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table physio.exercise_setting is 'Angle limits and camera position the physiotherapist set for an exercise. [app-sync]';

create table physio.exercise_cue (
  id uuid primary key default gen_random_uuid(),
  exercise_id uuid not null references physio.exercise(id) on delete cascade,
  cue_key text not null,
  text_en text not null,
  text_bn text,
  text_hi text,
  audio_uri_en text,
  audio_uri_bn text,
  audio_uri_hi text,
  unique (exercise_id, cue_key)
);
comment on table physio.exercise_cue is 'The spoken and on-screen cues for an exercise in three languages. [app-sync]';

create table physio.programme (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  patient_id uuid not null references core.patient(id),
  prescribed_by_user_id uuid not null references core.app_user(id),
  condition text,
  starts_on date not null,
  ends_on date,
  status text not null default 'active' check (status in ('active','paused','completed')),
  consent_id uuid references core.consent(id),
  note text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table physio.programme is 'A home exercise programme prescribed after an in-person assessment. [app-sync]';

create table physio.programme_exercise (
  id uuid primary key default gen_random_uuid(),
  programme_id uuid not null references physio.programme(id) on delete cascade,
  exercise_id uuid not null references physio.exercise(id),
  position integer not null,
  sets smallint not null,
  repetitions smallint not null,
  hold_seconds smallint,
  target_angle numeric(5,1),
  side text not null default 'both' check (side in ('left','right','both')),
  days_of_week smallint[] not null default '{1,2,3,4,5,6,7}'
);
comment on table physio.programme_exercise is 'One exercise in a programme with its sets, repetitions and target. [app-sync]';

create table physio.session (
  id uuid primary key default gen_random_uuid(),
  programme_id uuid not null references physio.programme(id) on delete cascade,
  device_id uuid references core.device(id),
  started_at timestamptz not null,
  ended_at timestamptz,
  status text not null default 'completed' check (status in ('completed','partial','abandoned')),
  pain_score smallint check (pain_score between 0 and 10),
  difficulty text check (difficulty in ('easy','ok','hard')),
  synced_at timestamptz
);
comment on table physio.session is 'One exercise session done at home. Only numbers are stored; video never leaves the phone. [app-sync]';

create table physio.session_set (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references physio.session(id) on delete cascade,
  programme_exercise_id uuid not null references physio.programme_exercise(id),
  set_no smallint not null,
  repetitions_done smallint not null default 0,
  rest_seconds integer
);
comment on table physio.session_set is 'One set within a session. [app-sync]';

create table physio.repetition (
  id uuid primary key default gen_random_uuid(),
  session_set_id uuid not null references physio.session_set(id) on delete cascade,
  rep_no smallint not null,
  side text check (side in ('left','right')),
  peak_angle numeric(5,1),
  hold_ms integer,
  within_limits boolean,
  cue_key text
);
comment on table physio.repetition is 'One repetition: the angle reached, the hold and the cue given. [app-sync]';

create table physio.weekly_progress (
  id uuid primary key default gen_random_uuid(),
  programme_id uuid not null references physio.programme(id) on delete cascade,
  week_start date not null,
  sessions_planned smallint,
  sessions_done smallint,
  best_angle numeric(5,1),
  average_pain numeric(3,1),
  unique (programme_id, week_start)
);
comment on table physio.weekly_progress is 'A weekly roll-up for the progress charts. [app-sync]';

create table physio.therapist_note (
  id uuid primary key default gen_random_uuid(),
  programme_id uuid not null references physio.programme(id) on delete cascade,
  author_user_id uuid not null references core.app_user(id),
  body text not null,
  created_at timestamptz not null default now()
);
comment on table physio.therapist_note is 'The physiotherapist''s review notes.';

create table physio.patient_message (
  id uuid primary key default gen_random_uuid(),
  programme_id uuid not null references physio.programme(id) on delete cascade,
  from_user_id uuid references core.app_user(id),
  body text not null,
  body_bn text,
  sent_at timestamptz not null default now(),
  read_at timestamptz
);
comment on table physio.patient_message is 'A short message from the physiotherapist to the patient. [app-sync]';

create table physio.reminder (
  id uuid primary key default gen_random_uuid(),
  programme_id uuid not null references physio.programme(id) on delete cascade,
  time_of_day time not null,
  days_of_week smallint[] not null default '{1,2,3,4,5,6,7}',
  enabled boolean not null default true
);
comment on table physio.reminder is 'Exercise reminders on the patient''s phone. [app-sync]';

create table physio.clinic_setting (
  org_id uuid primary key references core.organisation(id),
  languages text[] not null default '{bn,en}',
  default_reminder_time time,
  on_phone_statement text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table physio.clinic_setting is 'Clinic-wide settings for the physiotherapy module.';


-- ============================================================================
-- Elder Care  (schema eldercare)
-- ============================================================================
create schema eldercare;

create table eldercare.home (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  resident_patient_id uuid not null references core.patient(id),
  address_line text,
  city text,
  status text not null default 'learning' check (status in ('learning','active','paused','alert','offline')),
  installed_at timestamptz,
  installed_by_user_id uuid references core.app_user(id),
  baseline_ready_at timestamptz,
  consent_id uuid references core.consent(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table eldercare.home is 'One monitored home and the older person who lives there. [app-sync]';

create table eldercare.room (
  id uuid primary key default gen_random_uuid(),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  name text not null,
  kind text not null check (kind in ('bedroom','bathroom','kitchen','living','entrance','other'))
);
comment on table eldercare.room is 'A room of the home. [app-sync]';

create table eldercare.edge_box (
  id uuid primary key default gen_random_uuid(),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  serial_no text not null unique,
  firmware text,
  sim_number text,
  status text not null default 'online' check (status in ('online','offline')),
  last_seen_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table eldercare.edge_box is 'The box in the home that processes sensor events locally and sends alerts.';

create table eldercare.sensor (
  id uuid primary key default gen_random_uuid(),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  room_id uuid references eldercare.room(id),
  edge_box_id uuid references eldercare.edge_box(id),
  kind text not null check (kind in ('radar_fall','motion','door','help_button','speaker')),
  serial_no text,
  battery_pct smallint,
  signal_pct smallint,
  status text not null default 'ok' check (status in ('ok','low_battery','offline')),
  last_seen_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table eldercare.sensor is 'A sensor in a room. No cameras are used in private rooms. [app-sync]';

create table eldercare.sensor_test (
  id uuid primary key default gen_random_uuid(),
  sensor_id uuid not null references eldercare.sensor(id) on delete cascade,
  tested_at timestamptz not null default now(),
  passed boolean not null,
  tested_by_user_id uuid references core.app_user(id),
  note text
);
comment on table eldercare.sensor_test is 'An installer''s test of a sensor.';

create table eldercare.install_step (
  id uuid primary key default gen_random_uuid(),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  step_key text not null check (step_key in ('rooms','pair_sensors','test_sensors','consent','contacts')),
  status text not null default 'todo' check (status in ('todo','done')),
  done_by_user_id uuid references core.app_user(id),
  done_at timestamptz,
  note text,
  unique (home_id, step_key)
);
comment on table eldercare.install_step is 'Progress of the installation checklist for a home.';

create table eldercare.sensor_event (
  id bigint generated always as identity primary key,
  home_id uuid not null references eldercare.home(id) on delete cascade,
  sensor_id uuid references eldercare.sensor(id),
  occurred_at timestamptz not null,
  kind text not null check (kind in ('motion','presence','no_presence','door_open','door_close','fall_suspected','help_pressed')),
  value jsonb
);
comment on table eldercare.sensor_event is 'Raw events summarised by the home box. High volume: partition by month in production.';

create table eldercare.routine_baseline (
  id uuid primary key default gen_random_uuid(),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  computed_at timestamptz not null default now(),
  usual_wake time,
  usual_sleep time,
  quiet_periods jsonb not null default '[]',
  inactivity_limit_min integer,
  sensitivity text not null default 'normal' check (sensitivity in ('low','normal','high')),
  set_by_user_id uuid references core.app_user(id)
);
comment on table eldercare.routine_baseline is 'The person''s learned normal day and the limits that trigger an alert.';

create table eldercare.contact (
  id uuid primary key default gen_random_uuid(),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  user_id uuid references core.app_user(id),
  full_name text not null,
  relation text,
  phone text,
  position smallint not null,
  reach_by text[] not null default '{app,call}',
  available_hours jsonb not null default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (home_id, position)
);
comment on table eldercare.contact is 'People to alert, in order. [app-sync]';

create table eldercare.alert (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  kind text not null check (kind in ('possible_fall','inactivity','missed_routine','help_request','device_offline')),
  raised_at timestamptz not null default now(),
  trigger_event_id bigint references eldercare.sensor_event(id),
  voice_check text not null default 'not_done' check (voice_check in ('not_done','replied_ok','no_reply','asked_for_help')),
  status text not null default 'open' check (status in ('open','acknowledged','closed')),
  outcome text check (outcome in ('real','false','unknown')),
  outcome_note text,
  closed_by_user_id uuid references core.app_user(id),
  closed_at timestamptz
);
comment on table eldercare.alert is 'A possible fall or break in routine and how it ended. An aid to caregivers, not an emergency service. [app-sync]';

create table eldercare.alert_step (
  id uuid primary key default gen_random_uuid(),
  alert_id uuid not null references eldercare.alert(id) on delete cascade,
  step_no smallint not null,
  contact_id uuid references eldercare.contact(id),
  channel text not null check (channel in ('app','call','sms')),
  sent_at timestamptz not null default now(),
  responded_at timestamptz,
  response text check (response in ('acknowledged','going','passed_on','no_response')),
  unique (alert_id, step_no)
);
comment on table eldercare.alert_step is 'Each step of the escalation chain: who was told, how, and what they did. [app-sync]';

create table eldercare.medicine_reminder (
  id uuid primary key default gen_random_uuid(),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  label text not null,
  time_of_day time not null,
  days_of_week smallint[] not null default '{1,2,3,4,5,6,7}',
  enabled boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table eldercare.medicine_reminder is 'A spoken medicine reminder set by the family. [app-sync]';

create table eldercare.reminder_event (
  id uuid primary key default gen_random_uuid(),
  medicine_reminder_id uuid not null references eldercare.medicine_reminder(id) on delete cascade,
  due_at timestamptz not null,
  confirmed_at timestamptz,
  confirmed_by text check (confirmed_by in ('voice','button')),
  status text not null default 'pending' check (status in ('pending','taken','missed'))
);
comment on table eldercare.reminder_event is 'Whether each reminder was confirmed. [app-sync]';

create table eldercare.pause (
  id uuid primary key default gen_random_uuid(),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  paused_by text not null check (paused_by in ('resident','caregiver','agency')),
  started_at timestamptz not null default now(),
  ends_at timestamptz,
  reason text
);
comment on table eldercare.pause is 'A period when monitoring is paused, usually by the resident. [app-sync]';

create table eldercare.daily_summary (
  id uuid primary key default gen_random_uuid(),
  home_id uuid not null references eldercare.home(id) on delete cascade,
  day date not null,
  active_minutes integer,
  sleep_hours numeric(3,1),
  reminders_taken smallint,
  reminders_missed smallint,
  alerts_count smallint,
  summary_bn text,
  summary_en text,
  unique (home_id, day)
);
comment on table eldercare.daily_summary is 'The daily summary caregivers see. [app-sync]';

-- ============================================================================
-- Indexes on foreign keys and common filters
-- ============================================================================
create index ix_allowed_answer_next_question_id on aftercare.allowed_answer (next_question_id);
create index ix_allowed_answer_script_question_id on aftercare.allowed_answer (script_question_id);
create index ix_answer_call_attempt_id on aftercare.answer (call_attempt_id);
create index ix_answer_matched_answer_id on aftercare.answer (matched_answer_id);
create index ix_answer_scheduled_call_id on aftercare.answer (scheduled_call_id);
create index ix_answer_script_question_id on aftercare.answer (script_question_id);
create index ix_call_attempt_scheduled_call_id on aftercare.call_attempt (scheduled_call_id);
create index ix_calling_setting_telephony_connection_id on aftercare.calling_setting (telephony_connection_id);
create index ix_enrolment_consent_id on aftercare.enrolment (consent_id);
create index ix_enrolment_encounter_id on aftercare.enrolment (encounter_id);
create index ix_enrolment_enrolled_by_user_id on aftercare.enrolment (enrolled_by_user_id);
create index ix_enrolment_org_id on aftercare.enrolment (org_id);
create index ix_enrolment_patient_id on aftercare.enrolment (patient_id);
create index ix_enrolment_protocol_id on aftercare.enrolment (protocol_id);
create index ix_enrolment_script_version_id on aftercare.enrolment (script_version_id);
create index ix_follow_up_appointment_enrolment_id on aftercare.follow_up_appointment (enrolment_id);
create index ix_protocol_escalation_rule_pack_id on aftercare.protocol (escalation_rule_pack_id);
create index ix_red_flag_answer_id on aftercare.red_flag (answer_id);
create index ix_red_flag_closed_by_user_id on aftercare.red_flag (closed_by_user_id);
create index ix_red_flag_enrolment_id on aftercare.red_flag (enrolment_id);
create index ix_red_flag_org_id on aftercare.red_flag (org_id);
create index ix_red_flag_task_id on aftercare.red_flag (task_id);
create index ix_satisfaction_enrolment_id on aftercare.satisfaction (enrolment_id);
create index ix_scheduled_call_enrolment_id on aftercare.scheduled_call (enrolment_id);
create index ix_script_org_id on aftercare.script (org_id);
create index ix_script_protocol_id on aftercare.script (protocol_id);
create index ix_script_version_signed_off_by_user_id on aftercare.script_version (signed_off_by_user_id);
create index ix_bill_line_claim_id on claims.bill_line (claim_id);
create index ix_bill_line_document_id on claims.bill_line (document_id);
create index ix_capture_request_assigned_to_user_id on claims.capture_request (assigned_to_user_id);
create index ix_capture_request_captured_document_id on claims.capture_request (captured_document_id);
create index ix_capture_request_claim_document_id on claims.capture_request (claim_document_id);
create index ix_capture_request_requested_by_user_id on claims.capture_request (requested_by_user_id);
create index ix_capture_request_ward_id on claims.capture_request (ward_id);
create index ix_checklist_item_package_id on claims.checklist_item (package_id);
create index ix_checklist_item_rule_pack_version_id on claims.checklist_item (rule_pack_version_id);
create index ix_claim_approved_by_user_id on claims.claim (approved_by_user_id);
create index ix_claim_encounter_id on claims.claim (encounter_id);
create index ix_claim_org_id on claims.claim (org_id);
create index ix_claim_owner_user_id on claims.claim (owner_user_id);
create index ix_claim_package_id on claims.claim (package_id);
create index ix_claim_patient_id on claims.claim (patient_id);
create index ix_claim_scheme_id on claims.claim (scheme_id);
create index ix_claim_document_checklist_item_id on claims.claim_document (checklist_item_id);
create index ix_claim_document_claim_id on claims.claim_document (claim_id);
create index ix_claim_document_document_id on claims.claim_document (document_id);
create index ix_claim_outcome_claim_id on claims.claim_outcome (claim_id);
create index ix_finding_readiness_check_id on claims.finding (readiness_check_id);
create index ix_finding_resolved_by_user_id on claims.finding (resolved_by_user_id);
create index ix_finding_source_document_id on claims.finding_source (document_id);
create index ix_finding_source_extracted_field_id on claims.finding_source (extracted_field_id);
create index ix_finding_source_finding_id on claims.finding_source (finding_id);
create index ix_finding_source_page_id on claims.finding_source (page_id);
create index ix_payer_query_claim_id on claims.payer_query (claim_id);
create index ix_query_reply_approved_by_user_id on claims.query_reply (approved_by_user_id);
create index ix_query_reply_payer_query_id on claims.query_reply (payer_query_id);
create index ix_query_reply_template_version_id on claims.query_reply (template_version_id);
create index ix_query_reply_attachment_page_id on claims.query_reply_attachment (page_id);
create index ix_readiness_check_claim_id on claims.readiness_check (claim_id);
create index ix_readiness_check_rule_pack_version_id on claims.readiness_check (rule_pack_version_id);
create index ix_readiness_check_run_by_user_id on claims.readiness_check (run_by_user_id);
create index ix_ai_job_engine_id on core.ai_job (engine_id);
create index ix_ai_job_org_id on core.ai_job (org_id);
create index ix_approval_decided_by_user_id on core.approval (decided_by_user_id);
create index ix_approval_org_id on core.approval (org_id);
create index ix_audit_log_org_id on core.audit_log (org_id);
create index ix_audit_log_user_id on core.audit_log (user_id);
create index ix_connection_facility_id on core.connection (facility_id);
create index ix_connection_org_id on core.connection (org_id);
create index ix_connection_run_connection_id on core.connection_run (connection_id);
create index ix_consent_evidence_document_id on core.consent (evidence_document_id);
create index ix_consent_org_id on core.consent (org_id);
create index ix_consent_patient_id on core.consent (patient_id);
create index ix_consent_recorded_by_user_id on core.consent (recorded_by_user_id);
create index ix_data_request_handled_by_user_id on core.data_request (handled_by_user_id);
create index ix_data_request_org_id on core.data_request (org_id);
create index ix_data_request_patient_id on core.data_request (patient_id);
create index ix_device_org_id on core.device (org_id);
create index ix_device_user_id on core.device (user_id);
create index ix_document_encounter_id on core.document (encounter_id);
create index ix_document_org_id on core.document (org_id);
create index ix_document_patient_id on core.document (patient_id);
create index ix_document_uploaded_by_user_id on core.document (uploaded_by_user_id);
create index ix_encounter_attending_user_id on core.encounter (attending_user_id);
create index ix_encounter_facility_id on core.encounter (facility_id);
create index ix_encounter_org_id on core.encounter (org_id);
create index ix_encounter_patient_id on core.encounter (patient_id);
create index ix_encounter_ward_id on core.encounter (ward_id);
create index ix_extracted_field_corrected_by_user_id on core.extracted_field (corrected_by_user_id);
create index ix_extracted_field_extraction_id on core.extracted_field (extraction_id);
create index ix_extracted_field_page_id on core.extracted_field (page_id);
create index ix_extraction_ai_job_id on core.extraction (ai_job_id);
create index ix_extraction_document_id on core.extraction (document_id);
create index ix_extraction_org_id on core.extraction (org_id);
create index ix_notification_org_id on core.notification (org_id);
create index ix_notification_patient_id on core.notification (patient_id);
create index ix_notification_user_id on core.notification (user_id);
create index ix_patient_app_link_user_id on core.patient_app_link (user_id);
create index ix_patient_contact_patient_id on core.patient_contact (patient_id);
create index ix_rule_pack_current_version_id on core.rule_pack (current_version_id);
create index ix_rule_pack_version_approved_by_user_id on core.rule_pack_version (approved_by_user_id);
create index ix_rule_pack_version_changed_by_user_id on core.rule_pack_version (changed_by_user_id);
create index ix_task_assigned_role_id on core.task (assigned_role_id);
create index ix_task_assigned_to_user_id on core.task (assigned_to_user_id);
create index ix_task_closed_by_user_id on core.task (closed_by_user_id);
create index ix_task_encounter_id on core.task (encounter_id);
create index ix_task_org_id on core.task (org_id);
create index ix_task_patient_id on core.task (patient_id);
create index ix_template_version_approved_by_user_id on core.template_version (approved_by_user_id);
create index ix_user_role_facility_id on core.user_role (facility_id);
create index ix_user_role_role_id on core.user_role (role_id);
create index ix_ward_org_id on core.ward (org_id);
create index ix_alert_closed_by_user_id on eldercare.alert (closed_by_user_id);
create index ix_alert_home_id on eldercare.alert (home_id);
create index ix_alert_org_id on eldercare.alert (org_id);
create index ix_alert_trigger_event_id on eldercare.alert (trigger_event_id);
create index ix_alert_step_contact_id on eldercare.alert_step (contact_id);
create index ix_contact_user_id on eldercare.contact (user_id);
create index ix_edge_box_home_id on eldercare.edge_box (home_id);
create index ix_home_consent_id on eldercare.home (consent_id);
create index ix_home_installed_by_user_id on eldercare.home (installed_by_user_id);
create index ix_home_org_id on eldercare.home (org_id);
create index ix_home_resident_patient_id on eldercare.home (resident_patient_id);
create index ix_install_step_done_by_user_id on eldercare.install_step (done_by_user_id);
create index ix_medicine_reminder_home_id on eldercare.medicine_reminder (home_id);
create index ix_pause_home_id on eldercare.pause (home_id);
create index ix_reminder_event_medicine_reminder_id on eldercare.reminder_event (medicine_reminder_id);
create index ix_room_home_id on eldercare.room (home_id);
create index ix_routine_baseline_home_id on eldercare.routine_baseline (home_id);
create index ix_routine_baseline_set_by_user_id on eldercare.routine_baseline (set_by_user_id);
create index ix_sensor_edge_box_id on eldercare.sensor (edge_box_id);
create index ix_sensor_home_id on eldercare.sensor (home_id);
create index ix_sensor_room_id on eldercare.sensor (room_id);
create index ix_sensor_event_home_id on eldercare.sensor_event (home_id);
create index ix_sensor_event_sensor_id on eldercare.sensor_event (sensor_id);
create index ix_sensor_test_sensor_id on eldercare.sensor_test (sensor_id);
create index ix_sensor_test_tested_by_user_id on eldercare.sensor_test (tested_by_user_id);
create index ix_antibiotic_issue_antibiotic_id on infection.antibiotic_issue (antibiotic_id);
create index ix_antibiotic_issue_connection_run_id on infection.antibiotic_issue (connection_run_id);
create index ix_antibiotic_issue_org_id on infection.antibiotic_issue (org_id);
create index ix_antibiotic_issue_ward_id on infection.antibiotic_issue (ward_id);
create index ix_cluster_org_id on infection.cluster (org_id);
create index ix_cluster_organism_id on infection.cluster (organism_id);
create index ix_cluster_reviewed_by_user_id on infection.cluster (reviewed_by_user_id);
create index ix_cluster_rule_pack_version_id on infection.cluster (rule_pack_version_id);
create index ix_cluster_task_id on infection.cluster (task_id);
create index ix_cluster_ward_id on infection.cluster (ward_id);
create index ix_cluster_isolate_isolate_id on infection.cluster_isolate (isolate_id);
create index ix_committee_report_prepared_by_user_id on infection.committee_report (prepared_by_user_id);
create index ix_culture_connection_run_id on infection.culture (connection_run_id);
create index ix_culture_document_id on infection.culture (document_id);
create index ix_culture_encounter_id on infection.culture (encounter_id);
create index ix_culture_org_id on infection.culture (org_id);
create index ix_culture_patient_id on infection.culture (patient_id);
create index ix_culture_ward_id on infection.culture (ward_id);
create index ix_dai_candidate_culture_id on infection.dai_candidate (culture_id);
create index ix_dai_candidate_decided_by_user_id on infection.dai_candidate (decided_by_user_id);
create index ix_dai_candidate_definition_id on infection.dai_candidate (definition_id);
create index ix_dai_candidate_device_use_id on infection.dai_candidate (device_use_id);
create index ix_dai_candidate_org_id on infection.dai_candidate (org_id);
create index ix_definition_signed_off_by_user_id on infection.definition (signed_off_by_user_id);
create index ix_device_use_encounter_id on infection.device_use (encounter_id);
create index ix_device_use_org_id on infection.device_use (org_id);
create index ix_device_use_patient_id on infection.device_use (patient_id);
create index ix_device_use_ward_id on infection.device_use (ward_id);
create index ix_isolate_organism_id on infection.isolate (organism_id);
create index ix_patient_days_org_id on infection.patient_days (org_id);
create index ix_patient_movement_encounter_id on infection.patient_movement (encounter_id);
create index ix_patient_movement_org_id on infection.patient_movement (org_id);
create index ix_patient_movement_patient_id on infection.patient_movement (patient_id);
create index ix_patient_movement_ward_id on infection.patient_movement (ward_id);
create index ix_round_checklist_cluster_id on infection.round_checklist (cluster_id);
create index ix_round_checklist_done_by_user_id on infection.round_checklist (done_by_user_id);
create index ix_round_checklist_org_id on infection.round_checklist (org_id);
create index ix_round_checklist_ward_id on infection.round_checklist (ward_id);
create index ix_susceptibility_antibiotic_id on infection.susceptibility (antibiotic_id);
create index ix_ward_baseline_org_id on infection.ward_baseline (org_id);
create index ix_ward_baseline_organism_id on infection.ward_baseline (organism_id);
create index ix_ward_baseline_ward_id on infection.ward_baseline (ward_id);
create index ix_ward_state_org_id on infection.ward_state (org_id);
create index ix_exercise_setting_exercise_id on physio.exercise_setting (exercise_id);
create index ix_exercise_setting_updated_by_user_id on physio.exercise_setting (updated_by_user_id);
create index ix_patient_message_from_user_id on physio.patient_message (from_user_id);
create index ix_patient_message_programme_id on physio.patient_message (programme_id);
create index ix_programme_consent_id on physio.programme (consent_id);
create index ix_programme_org_id on physio.programme (org_id);
create index ix_programme_patient_id on physio.programme (patient_id);
create index ix_programme_prescribed_by_user_id on physio.programme (prescribed_by_user_id);
create index ix_programme_exercise_exercise_id on physio.programme_exercise (exercise_id);
create index ix_programme_exercise_programme_id on physio.programme_exercise (programme_id);
create index ix_reminder_programme_id on physio.reminder (programme_id);
create index ix_repetition_session_set_id on physio.repetition (session_set_id);
create index ix_session_device_id on physio.session (device_id);
create index ix_session_programme_id on physio.session (programme_id);
create index ix_session_set_programme_exercise_id on physio.session_set (programme_exercise_id);
create index ix_session_set_session_id on physio.session_set (session_id);
create index ix_therapist_note_author_user_id on physio.therapist_note (author_user_id);
create index ix_therapist_note_programme_id on physio.therapist_note (programme_id);
create index ix_critical_hold_released_by_user_id on reports.critical_hold (released_by_user_id);
create index ix_critical_hold_report_id on reports.critical_hold (report_id);
create index ix_critical_hold_result_id on reports.critical_hold (result_id);
create index ix_delivery_explanation_id on reports.delivery (explanation_id);
create index ix_delivery_report_id on reports.delivery (report_id);
create index ix_explanation_approved_by_user_id on reports.explanation (approved_by_user_id);
create index ix_explanation_part_explanation_id on reports.explanation_part (explanation_id);
create index ix_explanation_part_result_id on reports.explanation_part (result_id);
create index ix_explanation_part_template_version_id on reports.explanation_part (template_version_id);
create index ix_faq_approved_by_user_id on reports.faq (approved_by_user_id);
create index ix_faq_lab_test_id on reports.faq (lab_test_id);
create index ix_faq_org_id on reports.faq (org_id);
create index ix_lab_setting_hold_rule_pack_id on reports.lab_setting (hold_rule_pack_id);
create index ix_reference_range_lab_test_id on reports.reference_range (lab_test_id);
create index ix_report_checked_by_user_id on reports.report (checked_by_user_id);
create index ix_report_document_id on reports.report (document_id);
create index ix_report_encounter_id on reports.report (encounter_id);
create index ix_report_org_id on reports.report (org_id);
create index ix_report_patient_id on reports.report (patient_id);
create index ix_result_extracted_field_id on reports.result (extracted_field_id);
create index ix_result_lab_test_id on reports.result (lab_test_id);
create index ix_result_previous_result_id on reports.result (previous_result_id);
create index ix_result_report_id on reports.result (report_id);
create index ix_share_link_created_by_user_id on reports.share_link (created_by_user_id);
create index ix_share_link_report_id on reports.share_link (report_id);
create index ix_clinic_setting_default_template_id on scribe.clinic_setting (default_template_id);
create index ix_clinic_setting_export_connection_id on scribe.clinic_setting (export_connection_id);
create index ix_consultation_consent_id on scribe.consultation (consent_id);
create index ix_consultation_device_id on scribe.consultation (device_id);
create index ix_consultation_doctor_user_id on scribe.consultation (doctor_user_id);
create index ix_consultation_encounter_id on scribe.consultation (encounter_id);
create index ix_consultation_facility_id on scribe.consultation (facility_id);
create index ix_consultation_org_id on scribe.consultation (org_id);
create index ix_consultation_patient_id on scribe.consultation (patient_id);
create index ix_formulary_alias_formulary_item_id on scribe.formulary_alias (formulary_item_id);
create index ix_formulary_item_org_id on scribe.formulary_item (org_id);
create index ix_investigation_request_prescription_id on scribe.investigation_request (prescription_id);
create index ix_investigation_request_source_segment_id on scribe.investigation_request (source_segment_id);
create index ix_note_consultation_id on scribe.note (consultation_id);
create index ix_note_note_template_id on scribe.note (note_template_id);
create index ix_note_signed_by_user_id on scribe.note (signed_by_user_id);
create index ix_note_line_note_id on scribe.note_line (note_id);
create index ix_note_line_source_transcript_segment_id on scribe.note_line_source (transcript_segment_id);
create index ix_note_template_org_id on scribe.note_template (org_id);
create index ix_prescription_consultation_id on scribe.prescription (consultation_id);
create index ix_prescription_note_id on scribe.prescription (note_id);
create index ix_prescription_signed_by_user_id on scribe.prescription (signed_by_user_id);
create index ix_prescription_item_formulary_item_id on scribe.prescription_item (formulary_item_id);
create index ix_prescription_item_prescription_id on scribe.prescription_item (prescription_id);
create index ix_prescription_item_source_segment_id on scribe.prescription_item (source_segment_id);
create index ix_recording_consultation_id on scribe.recording (consultation_id);
create index ix_task_queue on core.task (org_id, status, priority, due_at);
create index ix_task_subject on core.task (subject_table, subject_id);
create index ix_approval_subject on core.approval (subject_table, subject_id);
create index ix_audit_log_time on core.audit_log (org_id, occurred_at desc);
create index ix_audit_log_subject on core.audit_log (subject_table, subject_id);
create index ix_notification_unread on core.notification (user_id, read_at);
create index ix_document_received on core.document (org_id, received_at desc);
create index ix_report_status on reports.report (org_id, status, received_at desc);
create index ix_claim_status on claims.claim (org_id, status, readiness);
create index ix_scheduled_call_due on aftercare.scheduled_call (status, due_at);
create index ix_consultation_doctor_day on scribe.consultation (doctor_user_id, started_at desc);
create index ix_culture_ward_time on infection.culture (org_id, ward_id, collected_at desc);
create index ix_cluster_status on infection.cluster (org_id, status, detected_at desc);
create index ix_session_programme_time on physio.session (programme_id, started_at desc);
create index ix_sensor_event_home_time on eldercare.sensor_event (home_id, occurred_at desc);
create index ix_alert_open on eldercare.alert (org_id, status, raised_at desc);

-- ============================================================================
-- Keep updated_at current
-- ============================================================================
create function core.touch_updated_at() returns trigger language plpgsql as $$
begin
  new.updated_at := now();
  return new;
end $$;
create trigger trg_touch_updated_at before update on aftercare.calling_setting for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on aftercare.enrolment for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on aftercare.follow_up_appointment for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on aftercare.protocol for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on aftercare.scheduled_call for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on aftercare.script for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on claims.claim for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on claims.claim_document for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on claims.claim_outcome for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on claims.package for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on claims.payer_query for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on claims.query_reply for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on claims.scheme for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.ai_engine for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.app_user for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.connection for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.consent for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.device for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.document for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.encounter for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.extraction for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.facility for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.organisation for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.patient for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.patient_contact for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.retention_policy for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.role for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.rule_pack for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.task for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.template for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on core.ward for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on eldercare.contact for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on eldercare.edge_box for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on eldercare.home for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on eldercare.medicine_reminder for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on eldercare.sensor for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on infection.antibiotic for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on infection.cluster for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on infection.committee_report for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on infection.culture for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on infection.dai_candidate for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on infection.definition for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on infection.organism for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on infection.round_checklist for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on physio.clinic_setting for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on physio.exercise for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on physio.exercise_setting for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on physio.programme for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on reports.explanation for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on reports.faq for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on reports.lab_setting for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on reports.lab_test for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on reports.reference_range for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on reports.report for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on scribe.clinic_setting for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on scribe.consultation for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on scribe.formulary_item for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on scribe.note for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on scribe.note_template for each row execute function core.touch_updated_at();
create trigger trg_touch_updated_at before update on scribe.prescription for each row execute function core.touch_updated_at();
