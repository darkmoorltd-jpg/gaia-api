begin;
alter table public.gaia_diagnostic_cases
  add column if not exists field_context jsonb not null default '{}'::jsonb;
alter table public.gaia_diagnostic_cases
  add constraint gaia_diagnostic_cases_field_context_object
  check (jsonb_typeof(field_context) = 'object');
comment on column public.gaia_diagnostic_cases.field_context is
  'Farmer-reported field, soil, tissue, weather and management context; unverified until independently assessed.';
commit;
