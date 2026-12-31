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

alter table public.kb_edges drop constraint if exists kb_edges_edge_type_check;
alter table public.kb_edges
  add constraint kb_edges_edge_type_check
  check (edge_type in (
    'confusable_with','mimics_deficiency','co_occurs_with','predisposes_to',
    'crop_has_condition','shares_causal_agent','symptom_similar_to','vector_of'
  ));

alter table public.kb_edges
  add column if not exists review_status text not null default 'pending_review'
    check (review_status in ('pending_review','accepted','rejected')),
  add column if not exists relationship_basis text not null default 'legacy_unclassified',
  add column if not exists created_at timestamptz not null default now();

create index if not exists kb_card_sources_card_id_idx on public.kb_card_sources(card_id);
create index if not exists kb_card_sources_review_status_idx on public.kb_card_sources(review_status);
create index if not exists kb_edges_src_type_idx on public.kb_edges(src_card_id, edge_type);
create index if not exists kb_edges_dst_type_idx on public.kb_edges(dst_card_id, edge_type);

-- Crop nodes live in their own typed edge table because kb_edges intentionally
-- references condition cards on both ends. This preserves those foreign keys.
create table if not exists public.kb_crop_edges (
  crop_key text not null references public.kb_crops(crop_key) on delete cascade,
  card_id text not null references public.kb_cards(card_id) on delete cascade,
  edge_type text not null default 'crop_has_condition'
    check (edge_type = 'crop_has_condition'),
  weight real not null default 1.0,
  key_differentiator text not null,
  review_status text not null default 'pending_review'
    check (review_status in ('pending_review','accepted','rejected')),
  relationship_basis text not null default 'canonical_crop_key',
  created_at timestamptz not null default now(),
  primary key(crop_key,card_id,edge_type)
);

insert into public.kb_crop_edges(crop_key,card_id,edge_type,weight,key_differentiator,review_status,relationship_basis)
select c.crop_key, c.card_id, 'crop_has_condition', 1.0,
       'Catalogue association: this condition card is registered under this crop.',
       'pending_review','canonical_crop_key'
from public.kb_cards c
join public.kb_crops crop on crop.crop_key = c.crop_key
where c.crop_key is not null and btrim(c.crop_key) <> ''
on conflict (crop_key,card_id,edge_type) do nothing;

create index if not exists kb_crop_edges_crop_key_idx on public.kb_crop_edges(crop_key);
create index if not exists kb_crop_edges_card_id_idx on public.kb_crop_edges(card_id);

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


-- Exact shared visual-discriminator phrases produce reviewable symptom links.
-- This avoids fuzzy/guessed links; every generated edge remains pending review.
insert into public.kb_edges(src_card_id,dst_card_id,edge_type,weight,key_differentiator,review_status,relationship_basis)
select a.card_id,b.card_id,'symptom_similar_to',0.65,
       'Exact shared visual discriminator: ' || min(shared.trait),
       'pending_review','exact_shared_visual_discriminator'
from public.kb_cards a
join public.kb_cards b on a.card_id <> b.card_id
cross join lateral (
  select lower(btrim(x.value)) as trait
  from jsonb_array_elements_text(coalesce(a.discriminators->'for_traits','[]'::jsonb)) x(value)
  intersect
  select lower(btrim(y.value)) as trait
  from jsonb_array_elements_text(coalesce(b.discriminators->'for_traits','[]'::jsonb)) y(value)
) shared
where length(shared.trait) >= 12
group by a.card_id,b.card_id
having not exists (
    select 1 from public.kb_edges e
    where e.src_card_id=a.card_id and e.dst_card_id=b.card_id
      and e.edge_type='symptom_similar_to'
  );

-- Vector links are only proposed when a disease card explicitly names a pest
-- card in its existing discriminator text. They remain pending review.
insert into public.kb_edges(src_card_id,dst_card_id,edge_type,weight,key_differentiator,review_status,relationship_basis)
select distinct disease.card_id,pest.card_id,'vector_of',0.7,
       'Pest common name is explicitly mentioned in the condition discriminators as a vector.',
       'pending_review','explicit_vector_name_mention'
from public.kb_cards disease
join public.kb_cards pest
  on pest.category in ('insect_pest','nematode','vertebrate_pest')
 and disease.card_id <> pest.card_id
where lower(coalesce(disease.discriminators::text,'')) like '%' || lower(pest.common_name) || '%'
  and lower(coalesce(disease.discriminators::text,'')) like '%vector%'
  and not exists (
    select 1 from public.kb_edges e
    where e.src_card_id=disease.card_id and e.dst_card_id=pest.card_id
      and e.edge_type='vector_of'
  );

-- Diagnostic mimics are proposed only where a disease and universal nutrient/
-- abiotic card share an exact visible discriminator; no inferred edge is trusted.
insert into public.kb_edges(src_card_id,dst_card_id,edge_type,weight,key_differentiator,review_status,relationship_basis)
select disease.card_id,mimic.card_id,'mimics_deficiency',0.6,
       'Exact shared visual discriminator requiring expert differentiation: ' || min(shared.trait),
       'pending_review','exact_shared_discriminator_with_universal_mimic'
from public.kb_cards disease
join public.kb_cards mimic on mimic.crop_key is null
  and mimic.category in ('nutrient_def','abiotic')
cross join lateral (
  select lower(btrim(x.value)) as trait
  from jsonb_array_elements_text(coalesce(disease.discriminators->'for_traits','[]'::jsonb)) x(value)
  intersect
  select lower(btrim(y.value)) as trait
  from jsonb_array_elements_text(coalesce(mimic.discriminators->'for_traits','[]'::jsonb)) y(value)
) shared
where disease.crop_key is not null and disease.category not in ('nutrient_def','abiotic')
  and length(shared.trait) >= 8
group by disease.card_id,mimic.card_id
having not exists (
    select 1 from public.kb_edges e
    where e.src_card_id=disease.card_id and e.dst_card_id=mimic.card_id
      and e.edge_type='mimics_deficiency'
  );

alter table public.kb_crop_edges enable row level security;
revoke all on public.kb_crop_edges from public, anon, authenticated;
grant select, insert, update, delete on public.kb_crop_edges to service_role;

alter table public.kb_card_sources enable row level security;
revoke all on public.kb_card_sources from public, anon, authenticated;
grant select, insert, update, delete on public.kb_card_sources to service_role;
