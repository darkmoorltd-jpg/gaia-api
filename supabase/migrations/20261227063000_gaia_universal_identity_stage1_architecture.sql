-- GAIA Universal Identity Registry: Stage 1 structural expansion.
-- Additive migration; preserves existing Crop/Weed records and resolver.
alter table public.gaia_taxa
  add column if not exists entity_type text not null default 'taxon',
  add column if not exists scientific_name_authorship text,
  add column if not exists taxonomic_status text not null default 'accepted',
  add column if not exists nomenclatural_status text,
  add column if not exists description text,
  add column if not exists metadata jsonb not null default '{}'::jsonb,
  add column if not exists valid_from date,
  add column if not exists valid_to date;

do $$
begin
  if not exists (select 1 from pg_constraint where conname='gaia_taxa_entity_type_check' and conrelid='public.gaia_taxa'::regclass) then
    alter table public.gaia_taxa add constraint gaia_taxa_entity_type_check
      check (entity_type in ('taxon','breed','cultivar','strain','hybrid','production_variety','cultivar_group','hybrid_formula','other'));
  end if;
  if not exists (select 1 from pg_constraint where conname='gaia_taxa_taxonomic_status_check' and conrelid='public.gaia_taxa'::regclass) then
    alter table public.gaia_taxa add constraint gaia_taxa_taxonomic_status_check
      check (taxonomic_status in ('accepted','synonym','provisional','unplaced','doubtful','unresolved'));
  end if;
  if not exists (select 1 from pg_constraint where conname='gaia_taxa_valid_dates_check' and conrelid='public.gaia_taxa'::regclass) then
    alter table public.gaia_taxa add constraint gaia_taxa_valid_dates_check
      check (valid_to is null or valid_from is null or valid_to >= valid_from);
  end if;
end $$;

create table if not exists public.gaia_taxon_sources (
  source_id uuid primary key default gen_random_uuid(),
  source_key text not null unique,
  source_name text not null,
  publisher text,
  source_type text not null check (source_type in ('taxonomic_backbone','government_authority','intergovernmental','peer_reviewed','reference_work','institutional_database','field_record','other')),
  source_url text, doi text, citation text, publication_date date, accessed_at timestamptz,
  access_level text not null default 'unknown' check (access_level in ('open_full_text','open_abstract','metadata_only','subscription','unknown')),
  license_name text, license_url text, source_version text, content_checksum text,
  verification_status text not null default 'pending' check (verification_status in ('pending','verified','rejected','superseded')),
  verification_notes text, metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);

create table if not exists public.gaia_taxon_identifiers (
  identifier_id uuid primary key default gen_random_uuid(),
  taxon_id uuid not null references public.gaia_taxa(taxon_id) on delete restrict,
  namespace text not null, identifier text not null, identifier_url text,
  is_primary boolean not null default false,
  verification_status text not null default 'pending' check (verification_status in ('pending','verified','rejected')),
  source_id uuid references public.gaia_taxon_sources(source_id) on delete restrict,
  created_at timestamptz not null default now(),
  unique(namespace, identifier)
);

create table if not exists public.gaia_taxon_relationships (
  relationship_id uuid primary key default gen_random_uuid(),
  subject_taxon_id uuid not null references public.gaia_taxa(taxon_id) on delete restrict,
  predicate text not null check (predicate in ('parent_of','child_of','synonym_of','accepted_name_for','breed_of','strain_of','cultivar_of','production_variety_of','hybrid_parent','hybrid_of','cultivar_group_of','host_of','vector_of','associated_with')),
  object_taxon_id uuid not null references public.gaia_taxa(taxon_id) on delete restrict,
  source_id uuid references public.gaia_taxon_sources(source_id) on delete restrict,
  review_status text not null default 'pending' check (review_status in ('pending','verified','rejected')),
  confidence numeric(5,4) check (confidence is null or (confidence >= 0 and confidence <= 1)),
  notes text, metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(), reviewed_at timestamptz, reviewed_by uuid,
  check (subject_taxon_id <> object_taxon_id),
  unique(subject_taxon_id, predicate, object_taxon_id)
);

create table if not exists public.gaia_taxon_assertions (
  assertion_id uuid primary key default gen_random_uuid(),
  taxon_id uuid not null references public.gaia_taxa(taxon_id) on delete restrict,
  predicate text not null, value jsonb not null,
  source_id uuid not null references public.gaia_taxon_sources(source_id) on delete restrict,
  review_status text not null default 'pending' check (review_status in ('pending','verified','rejected','superseded')),
  confidence numeric(5,4) check (confidence is null or (confidence >= 0 and confidence <= 1)),
  reviewer_notes text, reviewed_by uuid, reviewed_at timestamptz,
  created_at timestamptz not null default now(), metadata jsonb not null default '{}'::jsonb
);

create table if not exists public.gaia_taxon_review_events (
  event_id uuid primary key default gen_random_uuid(),
  taxon_id uuid references public.gaia_taxa(taxon_id) on delete restrict,
  alias_id bigint references public.gaia_taxon_aliases(alias_id) on delete restrict,
  identifier_id uuid references public.gaia_taxon_identifiers(identifier_id) on delete restrict,
  relationship_id uuid references public.gaia_taxon_relationships(relationship_id) on delete restrict,
  assertion_id uuid references public.gaia_taxon_assertions(assertion_id) on delete restrict,
  source_id uuid references public.gaia_taxon_sources(source_id) on delete restrict,
  action text not null check (action in ('submitted','approved','rejected','corrected','superseded','reopened','source_verified','source_rejected')),
  previous_status text, new_status text, reviewer_id uuid, rationale text,
  change_set jsonb not null default '{}'::jsonb, occurred_at timestamptz not null default now(),
  check (num_nonnulls(taxon_id, alias_id, identifier_id, relationship_id, assertion_id, source_id) = 1)
);

create or replace function public.gaia_validate_taxon_relationship_domain()
returns trigger language plpgsql set search_path = ''
as $$
declare subject_domain text; object_domain text;
begin
  select domain into subject_domain from public.gaia_taxa where taxon_id = new.subject_taxon_id;
  select domain into object_domain from public.gaia_taxa where taxon_id = new.object_taxon_id;
  if subject_domain is null or object_domain is null or subject_domain <> object_domain then
    raise exception 'Taxon relationships must connect records within the same GAIA domain';
  end if;
  return new;
end;
$$;

drop trigger if exists gaia_taxon_relationship_domain_guard on public.gaia_taxon_relationships;
create trigger gaia_taxon_relationship_domain_guard
before insert or update of subject_taxon_id, object_taxon_id
on public.gaia_taxon_relationships
for each row execute function public.gaia_validate_taxon_relationship_domain();

create index if not exists gaia_taxa_parent_idx on public.gaia_taxa(parent_taxon_id);
create index if not exists gaia_taxa_entity_type_idx on public.gaia_taxa(domain, entity_type);
create index if not exists gaia_taxa_taxonomic_status_idx on public.gaia_taxa(domain, taxonomic_status);
create index if not exists gaia_taxon_identifiers_taxon_idx on public.gaia_taxon_identifiers(taxon_id);
create index if not exists gaia_taxon_identifiers_namespace_idx on public.gaia_taxon_identifiers(namespace, identifier);
create index if not exists gaia_taxon_relationships_subject_idx on public.gaia_taxon_relationships(subject_taxon_id, predicate);
create index if not exists gaia_taxon_relationships_object_idx on public.gaia_taxon_relationships(object_taxon_id, predicate);
create index if not exists gaia_taxon_relationships_review_idx on public.gaia_taxon_relationships(review_status);
create index if not exists gaia_taxon_assertions_taxon_idx on public.gaia_taxon_assertions(taxon_id, predicate);
create index if not exists gaia_taxon_assertions_source_idx on public.gaia_taxon_assertions(source_id);
create index if not exists gaia_taxon_assertions_review_idx on public.gaia_taxon_assertions(review_status);
create index if not exists gaia_taxon_sources_status_idx on public.gaia_taxon_sources(verification_status, source_type);
create index if not exists gaia_taxon_review_events_taxon_idx on public.gaia_taxon_review_events(taxon_id, occurred_at desc);

alter table public.gaia_taxon_sources enable row level security;
alter table public.gaia_taxon_identifiers enable row level security;
alter table public.gaia_taxon_relationships enable row level security;
alter table public.gaia_taxon_assertions enable row level security;
alter table public.gaia_taxon_review_events enable row level security;

revoke all on public.gaia_taxon_sources, public.gaia_taxon_identifiers, public.gaia_taxon_relationships, public.gaia_taxon_assertions, public.gaia_taxon_review_events from public, anon, authenticated;
grant select, insert, update, delete on public.gaia_taxon_sources, public.gaia_taxon_identifiers, public.gaia_taxon_relationships, public.gaia_taxon_assertions, public.gaia_taxon_review_events to service_role;
revoke all on function public.gaia_validate_taxon_relationship_domain() from public, anon, authenticated;
