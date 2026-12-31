begin;
alter table public.gaia_diagnostic_case_images
  drop constraint if exists gaia_diagnostic_case_images_view_tag_check;
alter table public.gaia_diagnostic_case_images
  add constraint gaia_diagnostic_case_images_view_tag_check
  check (view_tag in (
    'eggplant_whole_plant',
    'eggplant_seedling',
    'eggplant_upper_leaf',
    'eggplant_lower_leaf',
    'eggplant_leaf_underside',
    'eggplant_leaf_lesion_closeup',
    'eggplant_leaf_curl_detail',
    'eggplant_stem_base_external',
    'eggplant_stem_cross_section',
    'eggplant_root_washed',
    'eggplant_flower_cluster',
    'eggplant_fruit_cluster',
    'eggplant_green_fruit',
    'eggplant_ripe_fruit',
    'eggplant_fruit_lesion_closeup',
    'eggplant_calyx_attachment',
    'eggplant_fruit_cross_section',
    'eggplant_field_pattern',
    'eggplant_transplant_plug'
  ));
commit;
