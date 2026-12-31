begin;
alter table public.gaia_diagnostic_cases
  add column if not exists yam_species text;

alter table public.gaia_diagnostic_cases
  drop constraint if exists gaia_diagnostic_cases_yam_species_check;

alter table public.gaia_diagnostic_cases
  add constraint gaia_diagnostic_cases_yam_species_check
  check (
    yam_species is null
    or (
      crop_key = 'yam'
      and yam_species in (
        'Dioscorea rotundata',
        'Dioscorea alata',
        'Dioscorea cayenensis',
        'Dioscorea dumetorum',
        'Dioscorea bulbifera',
        'unknown'
      )
    )
  );

comment on column public.gaia_diagnostic_cases.yam_species is
  'Farmer-declared yam species for case context; not an image-verified taxonomic determination.';
commit;
