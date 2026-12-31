-- L4 knowledge graph and evidence provenance foundation.
-- Legacy cards are deliberately unreviewed until a human verifies their sources.
alter table public.kb_cards
  add column if not exists evidence_status text not null default 'unreviewed'
    check (evidence_status in ('unreviewed','draft','sourced','expert_reviewed','validated','deprecated')),
  add column if not exists evidence_reviewed_at timestamptz,
  add column if not exists evidence_reviewed_by uuid,
  add column if not exists evidence_review_notes text;

create table if not exists public.kb_card_sources (
  source_id uuid primary key default gen_random_uuid(),
  card_id text not null references public.kb_cards(card_id) on delete cascade,
  source_type text not null check (source_type in ('peer_reviewed_paper','government_guidance','extension_publication','diagnostic_manual','laboratory_record','expert_attestation','other')),
  title text not null,
  publisher text,
  authors text[],
  published_at date,
  url text,
  doi text,
  accession text,
  evidence_level text not null default 'unassessed'
    check (evidence_level in ('unassessed','low','moderate','high')),
  supports text not null default 'supports',
  notes text,
  review_status text not null default 'pending_review'
    check (review_status in ('pending_review','accepted','rejected')),
  reviewed_at timestamptz,
  reviewed_by uuid,
  created_at timestamptz not null default now(),
  constraint kb_card_sources_reference_check
    check (url is not null or doi is not null or accession is not null or notes is not null)
);

alter table public.kb_edges
  add column if not exists review_status text not null default 'pending_review'
    check (review_status in ('pending_review','accepted','rejected')),
  add column if not exists relationship_basis text not null default 'legacy_unclassified',
  add column if not exists created_at timestamptz not null default now();

create index if not exists kb_card_sources_card_id_idx on public.kb_card_sources(card_id);
create index if not exists kb_card_sources_review_status_idx on public.kb_card_sources(review_status);
create index if not exists kb_edges_src_type_idx on public.kb_edges(src_card_id, edge_type);
create index if not exists kb_edges_dst_type_idx on public.kb_edges(dst_card_id, edge_type);

-- Every existing crop-specific card receives a deterministic crop -> condition edge.
-- These are structural catalogue relationships, not claims that the card's science
-- has been independently validated. Their review status remains pending_review.
insert into public.kb_edges(src_card_id,dst_card_id,edge_type,weight,key_differentiator,review_status,relationship_basis)
select 'crop:' || c.crop_key, c.card_id, 'crop_has_condition', 1.0,
       'Catalogue association: this condition card is registered under this crop.',
       'pending_review','canonical_crop_key'
from public.kb_cards c
where c.crop_key is not null and btrim(c.crop_key) <> ''
  and not exists (
    select 1 from public.kb_edges e
    where e.src_card_id = 'crop:' || c.crop_key
      and e.dst_card_id = c.card_id
      and e.edge_type = 'crop_has_condition'
  );

-- Shared causal-agent links are deterministic catalogue relationships.
-- They are not used as diagnostic proof; all remain pending review.
insert into public.kb_edges(src_card_id,dst_card_id,edge_type,weight,key_differentiator,review_status,relationship_basis)
select a.card_id,b.card_id,'shares_causal_agent',0.8,
       'Same normalized causal_agent value: ' || lower(btrim(a.causal_agent)),
       'pending_review','exact_causal_agent_match'
from public.kb_cards a
join public.kb_cards b
  on a.card_id <> b.card_id
 and lower(btrim(a.causal_agent)) = lower(btrim(b.causal_agent))
where a.causal_agent is not null and btrim(a.causal_agent) <> ''
  and not exists (
    select 1 from public.kb_edges e
    where e.src_card_id=a.card_id and e.dst_card_id=b.card_id
      and e.edge_type='shares_causal_agent'
  );

alter table public.kb_card_sources enable row level security;
revoke all on public.kb_card_sources from public, anon, authenticated;
grant select, insert, update, delete on public.kb_card_sources to service_role;
