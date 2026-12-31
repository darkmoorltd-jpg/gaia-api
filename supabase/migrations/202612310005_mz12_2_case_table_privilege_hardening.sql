begin;
revoke all on public.gaia_diagnostic_cases from public, anon, authenticated;
revoke all on public.gaia_diagnostic_case_images from public, anon, authenticated;
grant select, insert, update, delete on public.gaia_diagnostic_cases to service_role;
grant select, insert, update, delete on public.gaia_diagnostic_case_images to service_role;
commit;
