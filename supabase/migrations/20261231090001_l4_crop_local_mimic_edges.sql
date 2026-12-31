-- Add explicit crop-local disease ↔ nutrient/abiotic mimic links.
-- Only exact shared visual discriminators are proposed; review remains mandatory.
insert into public.kb_edges(src_card_id,dst_card_id,edge_type,weight,key_differentiator,review_status,relationship_basis)
select disease.card_id,mimic.card_id,'mimics_deficiency',0.6,
       'Exact shared crop-local visual discriminator requiring expert differentiation: ' || min(shared.trait),
       'pending_review','exact_shared_crop_local_discriminator'
from public.kb_cards disease
join public.kb_cards mimic
  on mimic.crop_key = disease.crop_key
 and mimic.category in ('nutrient_def','abiotic')
 and disease.card_id <> mimic.card_id
cross join lateral (
  select lower(btrim(x.value)) as trait
  from jsonb_array_elements_text(coalesce(disease.discriminators->'for_traits','[]'::jsonb)) x(value)
  intersect
  select lower(btrim(y.value)) as trait
  from jsonb_array_elements_text(coalesce(mimic.discriminators->'for_traits','[]'::jsonb)) y(value)
) shared
where disease.crop_key is not null
  and disease.category not in ('nutrient_def','abiotic')
  and length(shared.trait) >= 8
group by disease.card_id,mimic.card_id
having not exists (
  select 1 from public.kb_edges e
  where e.src_card_id=disease.card_id and e.dst_card_id=mimic.card_id
    and e.edge_type='mimics_deficiency'
);
