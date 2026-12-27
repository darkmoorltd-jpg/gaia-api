-- GAIA AnimalID Stage 3: controlled species/breed ingestion pipeline.
-- Breed concepts and country-level breed populations are separate entities.
-- Imported FAO records remain staged until reviewed; no automatic expert verification.

create table if not exists public.gaia_animal_breed_import_batches (
  batch_id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.gaia_taxon_sources(source_id) on delete restrict,
  source_release text,
  source_extract_date date,
  ingestion_method text not null default 'manual_export'
    check (ingestion_method in ('manual_export','authorized_api','curated_entry')),
  status text not null default 'created'
    check (status in ('created','staged','validating','validated','partially_accepted','accepted','rejected','failed')),
  source_record_count integer not null default 0 check (source_record_count >= 0),
  staged_record_count integer not null default 0 check (staged_record_count >= 0),
  accepted_record_count integer not null default 0 check (accepted_record_count >= 0),
  rejected_record_count integer not null default 0 check (rejected_record_count >= 0),
  checksum text,
  license_review_status text not null default 'pending'
    check (license_review_status in ('pending','approved','restricted','rejected')),
  license_review_notes text,
  created_by uuid,
  created_at timestamptz not null default now(),
  completed_at timestamptz,
  metadata jsonb not null default '{}'::jsonb
);

create table if not exists public.gaia_animal_breed_staging (
  staging_id uuid primary key default gen_random_uuid(),
  batch_id uuid not null references public.gaia_animal_breed_import_batches(batch_id) on delete cascade,
  source_record_id text,
  source_breed_id text,
  breed_name text not null,
  normalized_breed_name text generated always as (lower(regexp_replace(trim(breed_name), '\s+', ' ', 'g'))) stored,
  species_scientific_name text not null,
  country_code char(2),
  breed_status text,
  adaptedness text,
  production_use text[] not null default '{}',
  origin_description text,
  characteristics jsonb not null default '{}'::jsonb,
  source_record jsonb not null default '{}'::jsonb,
  source_url text,
  review_status text not null default 'pending'
    check (review_status in ('pending','approved','rejected','needs_clarification','duplicate')),
  resolved_species_taxon_id uuid references public.gaia_taxa(taxon_id) on delete restrict,
  accepted_breed_taxon_id uuid references public.gaia_taxa(taxon_id) on delete restrict,
  review_notes text,
  reviewed_by uuid,
  reviewed_at timestamptz,
  created_at timestamptz not null default now(),
  unique (batch_id, source_record_id)
);

create table if not exists public.gaia_animal_breed_populations (
  population_id uuid primary key default gen_random_uuid(),
  breed_taxon_id uuid not null references public.gaia_taxa(taxon_id) on delete restrict,
  country_code char(2) not null,
  source_id uuid not null references public.gaia_taxon_sources(source_id) on delete restrict,
  source_population_id text,
  population_year integer check (population_year between 1800 and 2200),
  population_size bigint check (population_size is null or population_size >= 0),
  adaptedness text,
  risk_status text,
  population_trend text,
  data_quality text,
  source_url text,
  review_status text not null default 'pending'
    check (review_status in ('pending','verified','rejected','superseded')),
  reviewed_by uuid,
  reviewed_at timestamptz,
  notes text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (breed_taxon_id, country_code, source_id, population_year)
);

create index if not exists idx_animal_breed_staging_batch_status
  on public.gaia_animal_breed_staging(batch_id, review_status);
create index if not exists idx_animal_breed_staging_species
  on public.gaia_animal_breed_staging(species_scientific_name);
create index if not exists idx_animal_breed_staging_normalized_name
  on public.gaia_animal_breed_staging(normalized_breed_name);
create index if not exists idx_animal_breed_population_country
  on public.gaia_animal_breed_populations(country_code, risk_status);
create index if not exists idx_animal_breed_population_breed
  on public.gaia_animal_breed_populations(breed_taxon_id);

alter table public.gaia_animal_breed_import_batches enable row level security;
alter table public.gaia_animal_breed_staging enable row level security;
alter table public.gaia_animal_breed_populations enable row level security;

revoke all on public.gaia_animal_breed_import_batches from public, anon, authenticated;
revoke all on public.gaia_animal_breed_staging from public, anon, authenticated;
revoke all on public.gaia_animal_breed_populations from public, anon, authenticated;
grant select, insert, update, delete on public.gaia_animal_breed_import_batches to service_role;
grant select, insert, update, delete on public.gaia_animal_breed_staging to service_role;
grant select, insert, update, delete on public.gaia_animal_breed_populations to service_role;

insert into public.gaia_taxon_sources
(source_key, source_name, publisher, source_type, source_url, citation,
 accessed_at, access_level, verification_status, verification_notes, metadata)
values
('fao_dadis','Domestic Animal Diversity Information System (DAD-IS)',
 'Food and Agriculture Organization of the United Nations','intergovernmental',
 'https://www.fao.org/dad-is/','FAO DAD-IS, breed and national breed population information; accessed 2026-12-27.',
 now(),'metadata_only','verified',
 'Official FAO database identity verified. DAD-IS disclaimer states that records may contain third-party copyrighted/proprietary material; commercial reuse and images require rights review. Data export/API access must follow FAO terms and any required authorization.',
 jsonb_build_object('data_page','https://www.fao.org/dad-is/data/en/','api_access','Contact DAD-IS for data extraction/API access and state purpose','reuse_guardrail','Do not bulk republish or commercially exploit breed descriptions or images without rights clearance','scope','Breed concepts, national breed populations, managed bee resources'))
on conflict (source_key) do update set
 source_name=excluded.source_name, publisher=excluded.publisher,
 source_url=excluded.source_url, citation=excluded.citation,
 accessed_at=excluded.accessed_at, access_level=excluded.access_level,
 verification_status=excluded.verification_status,
 verification_notes=excluded.verification_notes, metadata=excluded.metadata,
 updated_at=now();
