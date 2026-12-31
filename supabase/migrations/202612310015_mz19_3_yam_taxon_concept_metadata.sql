begin;
alter table public.gaia_diagnostic_cases
  add column if not exists yam_taxon_concept_id text;

alter table public.gaia_diagnostic_cases
  drop constraint if exists gaia_diagnostic_cases_yam_taxon_concept_id_check;

alter table public.gaia_diagnostic_cases
  add constraint gaia_diagnostic_cases_yam_taxon_concept_id_check
  check (
    yam_taxon_concept_id is null
    or (
      crop_key = 'yam'
      and yam_taxon_concept_id in (
        'yam.guinea_yam.rotundata_group',
        'yam.guinea_yam.cayenensis_group',
        'yam.water_yam.alata',
        'yam.bitter_yam.dumetorum',
        'yam.aerial_yam.bulbifera',
        'yam.unresolved.dioscorea'
      )
    )
  );

comment on column public.gaia_diagnostic_cases.yam_taxon_concept_id is
  'Versioned agricultural taxonomic concept resolved from farmer-declared yam label; not image-verified botanical identity.';
commit;
