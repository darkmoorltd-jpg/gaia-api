-- GAIA AnimalID Stage 5: source-backed veterinary disease knowledge schema
create table if not exists public.gaia_vet_diseases (
 disease_id uuid primary key default gen_random_uuid(),
 disease_key text not null unique,
 canonical_name text not null,
 pathogen_name text,
 pathogen_type text check (pathogen_type in ('virus','bacterium','fungus','parasite','prion','toxin','multifactorial','unknown')),
 disease_category text not null default 'infectious',
 woah_listed boolean,
 zoonotic_status text not null default 'unknown' check (zoonotic_status in ('yes','no','potential','unknown')),
 description text,
 review_status text not null default 'pending' check (review_status in ('pending','in_review','approved','rejected','superseded')),
 evidence_status text not null default 'source_linked' check (evidence_status in ('source_linked','abstract_only','full_text_reviewed','official_manual_reviewed','expert_validated')),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 metadata jsonb not null default '{}'::jsonb
);
create table if not exists public.gaia_vet_disease_hosts (
 disease_host_id uuid primary key default gen_random_uuid(),
 disease_id uuid not null references public.gaia_vet_diseases(disease_id) on delete cascade,
 host_taxon_id uuid not null references public.gaia_taxa(taxon_id),
 host_role text not null default 'susceptible' check (host_role in ('susceptible','reservoir','dead_end','vector','intermediate_host','carrier')),
 source_id uuid not null references public.gaia_taxon_sources(source_id),
 review_status text not null default 'pending' check (review_status in ('pending','approved','rejected')),
 notes text,
 created_at timestamptz not null default now(),
 unique(disease_id,host_taxon_id,host_role,source_id)
);
create table if not exists public.gaia_vet_disease_signs (
 sign_id uuid primary key default gen_random_uuid(),
 disease_id uuid not null references public.gaia_vet_diseases(disease_id) on delete cascade,
 sign_key text not null,
 sign_name text not null,
 sign_category text not null default 'clinical',
 species_taxon_id uuid references public.gaia_taxa(taxon_id),
 specificity text not null default 'non_specific' check (specificity in ('pathognomonic','high','moderate','non_specific','unknown')),
 source_id uuid not null references public.gaia_taxon_sources(source_id),
 review_status text not null default 'pending' check (review_status in ('pending','approved','rejected')),
 evidence_excerpt text,
 notes text,
 created_at timestamptz not null default now(),
 metadata jsonb not null default '{}'::jsonb,
 unique(disease_id,sign_key,species_taxon_id,source_id)
);
create table if not exists public.gaia_vet_diagnostic_tests (
 test_id uuid primary key default gen_random_uuid(),
 disease_id uuid not null references public.gaia_vet_diseases(disease_id) on delete cascade,
 test_key text not null,
 test_name text not null,
 specimen_type text,
 method text,
 interpretation jsonb not null default '{}'::jsonb,
 sensitivity numeric check (sensitivity between 0 and 1),
 specificity numeric check (specificity between 0 and 1),
 source_id uuid not null references public.gaia_taxon_sources(source_id),
 review_status text not null default 'pending' check (review_status in ('pending','approved','rejected')),
 notes text,
 created_at timestamptz not null default now(),
 metadata jsonb not null default '{}'::jsonb,
 unique(disease_id,test_key,source_id)
);
create table if not exists public.gaia_vet_management_guidance (
 guidance_id uuid primary key default gen_random_uuid(),
 disease_id uuid not null references public.gaia_vet_diseases(disease_id) on delete cascade,
 guidance_type text not null check (guidance_type in ('treatment','supportive_care','biosecurity','vaccination','prevention','reporting','withdrawal_period','public_health')),
 title text not null,
 guidance jsonb not null,
 applicable_species_taxon_id uuid references public.gaia_taxa(taxon_id),
 jurisdiction_code text,
 source_id uuid not null references public.gaia_taxon_sources(source_id),
 review_status text not null default 'pending' check (review_status in ('pending','approved','rejected')),
 requires_veterinarian boolean not null default true,
 created_at timestamptz not null default now(),
 metadata jsonb not null default '{}'::jsonb
);
create table if not exists public.gaia_vet_review_events (
 event_id uuid primary key default gen_random_uuid(),
 entity_table text not null check (entity_table in ('disease','host','sign','diagnostic_test','management_guidance')),
 entity_id uuid not null,
 action text not null check (action in ('submitted','approved','rejected','corrected','reopened','superseded')),
 reviewer_id uuid,
 reviewer_role text,
 rationale text not null,
 source_ids uuid[] not null default '{}',
 created_at timestamptz not null default now(),
 metadata jsonb not null default '{}'::jsonb
);
create index if not exists idx_gaia_vet_diseases_review on public.gaia_vet_diseases(review_status,disease_category);
create index if not exists idx_gaia_vet_hosts_taxon on public.gaia_vet_disease_hosts(host_taxon_id,review_status);
create index if not exists idx_gaia_vet_signs_disease on public.gaia_vet_disease_signs(disease_id,review_status);
create index if not exists idx_gaia_vet_tests_disease on public.gaia_vet_diagnostic_tests(disease_id,review_status);
create index if not exists idx_gaia_vet_guidance_disease on public.gaia_vet_management_guidance(disease_id,review_status);
create index if not exists idx_gaia_vet_review_entity on public.gaia_vet_review_events(entity_table,entity_id,created_at desc);
do $$
declare t text;
begin
 foreach t in array array['gaia_vet_diseases','gaia_vet_disease_hosts','gaia_vet_disease_signs','gaia_vet_diagnostic_tests','gaia_vet_management_guidance','gaia_vet_review_events'] loop
  execute format('alter table public.%I enable row level security',t);
  execute format('revoke all on table public.%I from public, anon, authenticated',t);
  execute format('grant select, insert, update, delete on table public.%I to service_role',t);
 end loop;
end $$;
