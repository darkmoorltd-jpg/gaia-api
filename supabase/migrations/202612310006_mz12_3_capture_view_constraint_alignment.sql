begin;

-- Keep the database allow-list exactly aligned with the backend and mobile
-- capture matrix. The original MZ-12.2 constraint omitted ear_base and ear_tip,
-- causing valid API-accepted uploads to fail at persistence time.
alter table public.gaia_diagnostic_case_images
  drop constraint if exists gaia_diagnostic_case_images_view_tag_check;

alter table public.gaia_diagnostic_case_images
  add constraint gaia_diagnostic_case_images_view_tag_check
  check (view_tag in (
    'ear_husk_intact','ear_husk_opened','ear_kernel_closeup','ear_base','ear_tip',
    'tassel_full','tassel_closeup','upper_blade','underside_shade','lower_leaf',
    'upper_whorl','whole_plant','lower_stalk_external','stalk_split',
    'root_crown','root_washed'
  ));

commit;
