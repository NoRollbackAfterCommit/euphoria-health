-- Clinical library (docs/LIBRARY.md): official terminologies + Euphoria content packs, versioned and reviewed.
-- Additive to db/schema.sql (which is never changed). Every statement is idempotent, so this file is applied on every
-- deploy (`python -m seeds.run --indexes-only`) as well as on a reset.

create schema if not exists library;

-- Immutable helper so the generated search column can index text[] synonyms (array_to_string is only STABLE).
create or replace function library.join_words(text[]) returns text
  language sql immutable parallel safe as $$ select coalesce(array_to_string($1, ' '), '') $$;

-- One row per source: official terminologies (loinc, icd11, ...) and `euphoria` (our content packs).
create table if not exists library.source (
  key text primary key,
  name text not null,
  publisher text,
  url text,
  licence text,
  adapter text not null,                       -- app/library/adapters/<adapter>.py
  kind text not null default 'codes' check (kind in ('codes','clinical')),  -- codes publish after validation; clinical needs approval
  enabled boolean not null default true,
  needs_credentials boolean not null default false,
  update_every_days integer,                   -- null: every EH_LIBRARY_CHECK_HOURS
  check_requested_at timestamptz,              -- POST /sources/{key}/check queues a check for the worker
  last_checked_at timestamptz,
  last_release_id uuid,
  last_error text,
  state jsonb not null default '{}',           -- adapter state, e.g. {"packs": {"lab_tests": {"version", "sha256"}}}
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists library.release (
  id uuid primary key default gen_random_uuid(),
  source_key text not null references library.source(key),
  version text not null,
  released_on date,
  fetched_at timestamptz not null default now(),
  checksum text,
  status text not null default 'staged' check (status in ('staged','published','rejected','superseded','failed')),
  counts jsonb not null default '{}',          -- {items, added, changed, retired, unchanged, errors, warnings, packs: {...}}
  notes text,
  errors jsonb not null default '[]',          -- validation errors (status failed) and warnings
  scope text[] not null default '{}',          -- packs this release covers (retirement is scoped to them)
  approved_by_user_id uuid references core.app_user(id),
  approved_at timestamptz,
  published_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists release_source_idx on library.release (source_key, fetched_at desc);

create table if not exists library.concept (
  id uuid primary key default gen_random_uuid(),
  source_key text not null references library.source(key),
  pack text,                                   -- content pack (euphoria) or the source key
  kind text not null,
  code text not null,
  display text not null,
  labels jsonb not null default '{}',          -- {"bn": "...", "hi": "..."}
  definition text,
  properties jsonb not null default '{}',
  refs jsonb not null default '[]',            -- [{"system": "loinc", "code": "718-7"}]
  synonyms text[] not null default '{}',
  status text not null default 'active' check (status in ('active','retired')),
  verification text not null default 'unchecked' check (verification in ('verified','mismatch','retired','unchecked')),
  verification_detail jsonb not null default '[]',
  verified_at timestamptz,
  version text,                                -- release version that last changed this concept
  first_release_id uuid references library.release(id),
  last_release_id uuid references library.release(id),
  search tsvector generated always as (
    setweight(to_tsvector('english'::regconfig, coalesce(display, '')), 'A') ||
    setweight(to_tsvector('simple'::regconfig, coalesce(display, '') || ' ' || coalesce(code, '')), 'A') ||
    setweight(to_tsvector('simple'::regconfig, library.join_words(synonyms)), 'B') ||
    setweight(to_tsvector('simple'::regconfig, coalesce(labels, '{}'::jsonb)), 'B') ||
    setweight(to_tsvector('english'::regconfig, coalesce(definition, '')), 'D')
  ) stored,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint concept_source_kind_code_key unique (source_key, kind, code)  -- a code may be reused by another kind (term ESR, lab test ESR)
);
-- Upgrade from the first version (unique per source + code only).
alter table library.concept drop constraint if exists concept_source_key_code_key;
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'concept_source_kind_code_key') then
    alter table library.concept add constraint concept_source_kind_code_key unique (source_key, kind, code);
  end if;
end $$;
create index if not exists concept_search_idx on library.concept using gin (search);
create index if not exists concept_kind_idx on library.concept (kind, status);
create index if not exists concept_code_idx on library.concept (lower(code));
create index if not exists concept_pack_idx on library.concept (source_key, pack);

create table if not exists library.change (
  id bigserial primary key,
  release_id uuid not null references library.release(id) on delete cascade,
  kind text,
  code text not null,
  change text not null check (change in ('added','changed','retired')),
  before jsonb,
  after jsonb
);
alter table library.change add column if not exists kind text;
create index if not exists change_release_idx on library.change (release_id);

create table if not exists library.adoption (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references core.organisation(id),
  concept_id uuid not null references library.concept(id),
  target_table text not null,
  target_id uuid not null,
  adopted_version text,
  pending_version text,
  status text not null default 'current' check (status in ('current','update_available','retired')),
  snapshot jsonb not null default '{}',        -- the concept as adopted (shown next to the update)
  adopted_by_user_id uuid references core.app_user(id),
  adopted_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, concept_id)
);
create index if not exists adoption_pending_idx on library.adoption (org_id) where status <> 'current';

-- Source catalogue. New sources are added here; existing rows keep their local settings (on conflict do nothing).
insert into library.source (key, name, publisher, url, licence, adapter, kind, needs_credentials, update_every_days) values
  ('euphoria', 'Euphoria clinical content packs', 'Euphoria Health clinical content', null, 'Euphoria Health', 'feed', 'clinical', false, null),
  ('loinc', 'LOINC', 'Regenstrief Institute', 'https://loinc.org', 'Free; LOINC account needed', 'loinc', 'codes', true, 30),
  ('icd11', 'ICD-11 MMS', 'World Health Organization', 'https://icd.who.int', 'CC BY-ND 3.0 IGO; API registration needed', 'who_icd', 'codes', true, 30),
  ('icd10', 'ICD-10 (2019)', 'World Health Organization', 'https://icd.who.int/browse10', 'WHO; API registration needed', 'who_icd', 'codes', true, 90),
  ('snomed_ct', 'SNOMED CT', 'SNOMED International (India: NRCeS)', 'https://www.snomed.org', 'Affiliate licence (free in India)', 'snomed', 'codes', false, 180),
  ('mesh', 'Medical Subject Headings (MeSH)', 'US National Library of Medicine', 'https://www.nlm.nih.gov/mesh', 'NLM terms and conditions', 'mesh', 'codes', false, 30),
  ('who_aware', 'WHO AWaRe antibiotic classification', 'World Health Organization', 'https://www.who.int/publications/i/item/2021-aware-classification', 'CC BY-NC-SA 3.0 IGO', 'csv', 'codes', false, 365),
  ('who_eml', 'WHO Model List of Essential Medicines', 'World Health Organization', 'https://list.essentialmeds.org', 'CC BY-NC-SA 3.0 IGO', 'csv', 'codes', false, 365),
  ('nlem_india', 'National List of Essential Medicines (India)', 'Ministry of Health and Family Welfare, Govt of India', 'https://cdsco.gov.in', 'Public', 'csv', 'codes', false, 365),
  ('ucum', 'UCUM units', 'Regenstrief Institute', 'https://ucum.org', 'Free', 'builtin', 'codes', false, null)
on conflict (key) do nothing;
