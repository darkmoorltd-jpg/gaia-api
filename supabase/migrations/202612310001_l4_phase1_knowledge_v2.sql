-- GAIA L4 Phase 1: evidence-aware crop knowledge schema.
-- Additive only: preserves existing cards, edges, crops, and the independent L4 service.
begin;

alter table public.kb_cards
  add column if not exists knowledge jsonb not null default '{}'::jsonb,
  add column if not exists evidence_status text not null default 'unreviewed',
  add column if not exists reviewed_at timestamptz,
  add column if not exists reviewed_by text,
  add column if not exists content_hash text,
  add column if not exists embedding_model text,
  add column if not exists embedding_updated_at timestamptz,
  add column if not exists region_codes text[] not null default '{}',
  add column if not exists variety_keys text[] not null default '{}',
  add column if not exists affected_organs text[] not null default '{}',
  add column if not exists source_count integer not null default 0;

-- The deployed legacy column is vector(768), while the configured
-- Cohere embed-multilingual-v3.0 model returns 1024 dimensions.
-- Existing production inventory was verified to contain zero embeddings.
-- Refuse to truncate/re-embed any non-null vectors silently.
do $
begin
  if exists (select 1 from public.kb_cards where embedding is not null) then
    raise exception 'L4 embedding migration blocked: non-null vectors exist; perform an explicit re-embedding migration first';
  end if;
  alter table public.kb_cards
    alter column embedding type vector(1024)
    using embedding::vector(1024);
end $;

create index if not exists idx_kb_cards_embedding_hnsw
  on public.kb_cards using hnsw (embedding vector_cosine_ops)
  where embedding is not null;

alter table public.kb_cards
  drop constraint if exists kb_cards_evidence_status_check;
alter table public.kb_cards
  add constraint kb_cards_evidence_status_check
  check (evidence_status in ('unreviewed','draft','sourced','expert_reviewed','validated','deprecated'));

create index if not exists idx_kb_cards_knowledge_gin
  on public.kb_cards using gin (knowledge);
create index if not exists idx_kb_cards_region_codes_gin
  on public.kb_cards using gin (region_codes);
create index if not exists idx_kb_cards_variety_keys_gin
  on public.kb_cards using gin (variety_keys);
create index if not exists idx_kb_cards_evidence_status
  on public.kb_cards (evidence_status);

create table if not exists public.kb_card_sources (
  source_id uuid primary key default gen_random_uuid(),
  card_id text not null,
  source_type text not null,
  title text not null,
  publisher text,
  authors text,
  published_at date,
  url text,
  doi text,
  accession text,
  evidence_level text not null default 'secondary',
  supports text[] not null default '{}',
  notes text,
  retrieved_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  constraint kb_card_sources_evidence_level_check
    check (evidence_level in ('primary_research','extension_or_government','reference_database','secondary','field_observation'))
);

create index if not exists idx_kb_card_sources_card_id
  on public.kb_card_sources (card_id);
create index if not exists idx_kb_card_sources_doi
  on public.kb_card_sources (doi) where doi is not null;

create table if not exists public.kb_retrieval_eval_cases (
  case_id uuid primary key default gen_random_uuid(),
  benchmark_name text not null,
  benchmark_version text not null,
  crop_key text not null,
  region_code text,
  growth_stage text,
  view_tag text,
  query_text text not null,
  expected_card_ids text[] not null,
  excluded_card_ids text[] not null default '{}',
  case_type text not null,
  evidence_reference text,
  split text not null default 'holdout',
  adjudication_status text not null default 'pending',
  created_at timestamptz not null default now(),
  constraint kb_retrieval_eval_case_type_check
    check (case_type in ('disease','pest','nutrient','abiotic','lookalike','mixed','insufficient_evidence')),
  constraint kb_retrieval_eval_split_check
    check (split in ('train','validation','holdout')),
  constraint kb_retrieval_eval_adjudication_check
    check (adjudication_status in ('pending','expert_adjudicated','rejected'))
);

create index if not exists idx_kb_retrieval_eval_crop
  on public.kb_retrieval_eval_cases (benchmark_name, benchmark_version, crop_key, split);

-- Keep curation/evaluation records inaccessible to client roles by default.
-- Backend service-role operations bypass RLS; grant no client policies here.
alter table public.kb_card_sources enable row level security;
alter table public.kb_retrieval_eval_cases enable row level security;

commit;
