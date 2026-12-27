-- GAIA AnimalID Stage 2: initial cross-class Animalia seed.
-- Catalogue-level records only. Specialist review is required before expert verification.
with src as (
 insert into public.gaia_taxon_sources
 (source_key,source_name,publisher,source_type,source_url,citation,accessed_at,access_level,license_name,license_url,source_version,verification_status,verification_notes,metadata)
 values ('catalogue_of_life_xr','Catalogue of Life Extended Release','Catalogue of Life / GBIF','taxonomic_backbone','https://www.catalogueoflife.org/','Catalogue of Life Extended Release (COL26.10 XR), accessed 2026-12-27. Dataset DOI: 10.48580/dgyy9.',now(),'metadata_only','CC BY 4.0','https://creativecommons.org/licenses/by/4.0/','COL26.10 XR','verified','Official dataset identity and CC BY 4.0 licence checked. Individual taxon concepts remain catalogue-level and require specialist review before GAIA marks them verified.',jsonb_build_object('dataset_doi','10.48580/dgyy9','checklist_key','7ddf754f-d193-4cc9-b351-99906754a03b','release_date','2026-10-16','coverage_note','Global taxonomic backbone; not a substitute for domain-specific expert review'))
 on conflict(source_key) do update set source_name=excluded.source_name,publisher=excluded.publisher,source_url=excluded.source_url,citation=excluded.citation,accessed_at=excluded.accessed_at,access_level=excluded.access_level,license_name=excluded.license_name,license_url=excluded.license_url,source_version=excluded.source_version,verification_status=excluded.verification_status,verification_notes=excluded.verification_notes,metadata=excluded.metadata,updated_at=now()
 returning source_id
),
seed(scientific_name,common_name,canonical_key,description) as (values
('Bos taurus','Domestic cattle','animal:bos-taurus','Domestic cattle; global livestock species.'),
('Ovis aries','Domestic sheep','animal:ovis-aries','Domestic sheep; livestock species.'),
('Capra hircus','Domestic goat','animal:capra-hircus','Domestic goat; livestock species.'),
('Sus scrofa','Wild boar and domestic pig species','animal:sus-scrofa','Species containing domestic pig lineages and wild populations.'),
('Gallus gallus','Red junglefowl / domestic chicken lineage','animal:gallus-gallus','Species from which domestic chickens derive.'),
('Anas platyrhynchos','Mallard duck','animal:anas-platyrhynchos','Mallard; includes ancestry of many domestic duck lineages.'),
('Equus caballus','Horse','animal:equus-caballus','Domestic horse.'),
('Equus asinus','African wild ass / donkey species','animal:equus-asinus','Species associated with domestic donkey ancestry; taxonomic treatment should be reviewed.'),
('Oryctolagus cuniculus','European rabbit','animal:oryctolagus-cuniculus','European rabbit; source of domestic rabbit breeds.'),
('Canis lupus','Grey wolf','animal:canis-lupus','Canid species including domestic dog lineage under many taxonomic treatments.'),
('Felis catus','Domestic cat','animal:felis-catus','Domestic cat.'),
('Loxodonta africana','African savanna elephant','animal:loxodonta-africana','African savanna elephant.'),
('Panthera leo','Lion','animal:panthera-leo','Lion.'),
('Giraffa camelopardalis','Giraffe','animal:giraffa-camelopardalis','Giraffe taxonomic treatment and species limits require specialist review.'),
('Crocodylus niloticus','Nile crocodile','animal:crocodylus-niloticus','Nile crocodile.'),
('Python sebae','African rock python','animal:python-sebae','African rock python.'),
('Xenopus laevis','African clawed frog','animal:xenopus-laevis','African clawed frog.'),
('Apis mellifera','Western honey bee','animal:apis-mellifera','Western honey bee.'),
('Locusta migratoria','Migratory locust','animal:locusta-migratoria','Migratory locust.')
)
insert into public.gaia_taxa
(domain,canonical_key,scientific_name,common_name,taxonomic_rank,external_ids,verification_status,source_name,source_url,entity_type,taxonomic_status,description,metadata)
select 'animal',s.canonical_key,s.scientific_name,s.common_name,'species','{}'::jsonb,'catalogue','Catalogue of Life Extended Release','https://www.catalogueoflife.org/','taxon','provisional',s.description,
jsonb_build_object('import_batch','animalid_stage2_seed_2026_12_27','source_release','COL26.10 XR','review_required',true,'scope_note','Initial curated seed; not a complete Animalia catalogue')
from seed s
on conflict(domain,canonical_key) do update set scientific_name=excluded.scientific_name,common_name=excluded.common_name,taxonomic_rank=excluded.taxonomic_rank,source_name=excluded.source_name,source_url=excluded.source_url,entity_type=excluded.entity_type,taxonomic_status=excluded.taxonomic_status,description=excluded.description,metadata=excluded.metadata,updated_at=now();
