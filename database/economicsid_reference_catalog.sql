-- EconomicsID reference catalogue seed.
-- Safe to re-run. This registers catalogue metadata only; it does NOT seed prices or costs.

insert into public.economicsid_commodities (commodity_code, name, category, default_unit, description)
values
('NG_RICE_IMPORTED','Imported rice','cereal','kg','Canonical catalogue unit only; each observation retains its published market unit.'),
('NG_RICE_LOCAL','Local rice','cereal','kg','Canonical catalogue unit only; each observation retains its published market unit.'),
('NG_MAIZE_WHITE','White maize','cereal','kg','Canonical catalogue unit only; each observation retains its published market unit.'),
('NG_MAIZE_YELLOW','Yellow maize','cereal','kg','Canonical catalogue unit only; each observation retains its published market unit.'),
('NG_GARRI','Garri','processed_product','kg','Processed cassava product; each observation retains its published market unit.'),
('NG_BEANS_WHITE','White beans','legume','kg','Canonical catalogue unit only; each observation retains its published market unit.'),
('NG_BEANS_BROWN','Brown beans','legume','kg','Canonical catalogue unit only; each observation retains its published market unit.'),
('NG_SOYBEAN','Soybeans','legume','kg','Canonical catalogue unit only; each observation retains its published market unit.'),
('NG_SORGHUM','Sorghum','cereal','kg','Canonical catalogue unit only; each observation retains its published market unit.'),
('NG_YAM','Yam','root_tuber','kg','Canonical catalogue unit only; each observation retains its published market unit.')
on conflict (commodity_code) do update set
  name = excluded.name,
  category = excluded.category,
  default_unit = excluded.default_unit,
  description = excluded.description,
  is_active = true,
  updated_at = now();

with source_rows (
  source_name, publisher, source_type, source_url, publication_title,
  publication_year, access_type, geography_scope, methodology,
  limitations, evidence_notes
) as (
  values
  (
    'Selected Food Price Watch',
    'National Bureau of Statistics, Nigeria',
    'government',
    'https://microdata.nigerianstat.gov.ng/index.php/catalog/162',
    'Selected Food Price Watch (NGA-NBS-FOODPW)',
    2026,
    'dataset',
    '{"country":"Nigeria","coverage":"national; state and LGA coverage described by publisher"}'::jsonb,
    'Monthly food price collection; NBS catalogue describes field collection, consumption-expenditure weighting and random audit verification.',
    'Published weighted food prices are not automatically farm-gate prices. Preserve original market level, unit, reporting period and methodology.',
    'Official NBS microdata catalogue and study description inspected. Source identity verified; individual observations still require row-level validation.'
  ),
  (
    'High Frequency Crowdsourced Prices of Staple Food Commodities at National Scale 2024-2025',
    'World Bank Microdata Library; dataset curated by National Bureau of Statistics, Nigeria',
    'survey',
    'https://microdata.worldbank.org/catalog/8197',
    'Nigeria - High Frequency Crowdsourced Prices (HFCP) of Staple Food Commodities at National Scale 2024-2025',
    2026,
    'dataset',
    '{"country":"Nigeria","coverage":"hundreds of markets across states and FCT; 2024-12 to 2025-06 collection period"}'::jsonb,
    'High-frequency crowdsourced retail, wholesale and farmgate food price survey; daily submissions; catalogue describes automated validation and technical review.',
    'Crowdsourced submissions are not equivalent to NBS staff field-survey observations. The catalogue describes collection from 2024-12-01 to 2025-06-27; this is not a live current-price feed.',
    'Official World Bank Microdata Library catalogue inspected. Dataset identity, survey period, NBS curation and methodology description recorded. Imported rows require validation.'
  ),
  (
    'FAOSTAT Agricultural Producer Prices',
    'Food and Agriculture Organization of the United Nations',
    'intergovernmental',
    'https://data.fao.org/catalog/dataset/47c17894-8ca1-4bd0-ba4d-6078e919e9b1',
    'Agricultural producer prices (Global, National - Annual, Monthly) - FAOSTAT',
    2025,
    'dataset',
    '{"scope":"global; national series including Nigeria subject to dataset coverage"}'::jsonb,
    'Annual and monthly producer prices and producer price indices. Producer prices represent prices received by farmers at farm gate/first point of sale.',
    'National-level rather than LGA-level price series; reporting lag and revisions apply. Farm-gate values exclude separately invoiced post-farm transport and other marketing costs. Validate country, product, time period and unit.',
    'FAO data catalogue metadata inspected; dataset revision shown as 2025-12-04. Source identity verified; each extracted value requires metadata and unit validation.'
  ),
  (
    'World Bank Commodity Markets Pink Sheet',
    'World Bank Prospects Group',
    'intergovernmental',
    'https://www.worldbank.org/en/research/commodity-markets',
    'World Bank Commodities Price Data (The Pink Sheet)',
    2026,
    'dataset',
    '{"scope":"global international commodity reference prices"}'::jsonb,
    'Monthly, quarterly and annual international commodity price series published with the Commodity Markets Outlook data.',
    'International benchmark prices are not Nigeria-specific farm-gate, wholesale or retail observations. Do not substitute them for local market prices without a documented transmission and currency/unit model.',
    'Official World Bank commodity markets page and Pink Sheet publication inspected. Source identity verified; values must retain international benchmark context and published units.'
  )
)
insert into public.economicsid_economic_sources (
  source_name, publisher, source_type, source_url, publication_title,
  publication_year, access_type, geography_scope, methodology,
  limitations, evidence_notes, verification_status, verified_at
)
select
  s.source_name, s.publisher, s.source_type, s.source_url, s.publication_title,
  s.publication_year, s.access_type, s.geography_scope, s.methodology,
  s.limitations, s.evidence_notes, 'verified', now()
from source_rows s
where not exists (
  select 1
  from public.economicsid_economic_sources existing
  where existing.source_url = s.source_url
);
