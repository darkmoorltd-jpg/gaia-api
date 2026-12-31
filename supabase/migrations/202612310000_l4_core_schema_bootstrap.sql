-- GAIA L4 core schema bootstrap for fresh/staging projects.
-- Safe on existing projects: CREATE TABLE IF NOT EXISTS does not rewrite live data.
begin;
create extension if not exists vector;

create table if not exists public.kb_crops (
  crop_key text primary key,
  common_name text not null,
  scientific_name text,
  gbif_taxon_id bigint,
  taxon_group text,
  region_priors jsonb not null default '{}'::jsonb,
  required_organs text[] not null default '{}',
  created_at timestamptz not null default now()
);

create table if not exists public.kb_cards (
  card_id text primary key,
  crop_key text,
  category text not null,
  common_name text not null,
  causal_agent text,
  eppo_code text,
  quarantine_flag boolean not null default false,
  mycotoxin_risk boolean not null default false,
  growth_stages text[] not null default '{}',
  required_views text[] not null default '{}',
  discriminators jsonb not null default '{}'::jsonb,
  clamp_cap_single integer,
  embedding vector(768),
  updated_at timestamptz not null default now()
);

create table if not exists public.kb_edges (
  src_card_id text not null,
  dst_card_id text not null,
  edge_type text not null,
  weight real not null default 1.0,
  key_differentiator text,
  primary key (src_card_id, dst_card_id, edge_type)
);

create index if not exists idx_kb_cards_crop_key on public.kb_cards (crop_key);
create index if not exists idx_kb_cards_category on public.kb_cards (category);
create index if not exists idx_kb_edges_src on public.kb_edges (src_card_id);
create index if not exists idx_kb_edges_dst on public.kb_edges (dst_card_id);
commit;
