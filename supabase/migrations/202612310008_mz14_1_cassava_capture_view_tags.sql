begin;
alter table public.gaia_diagnostic_case_images
  drop constraint if exists gaia_diagnostic_case_images_view_tag_check;
alter table public.gaia_diagnostic_case_images
  add constraint gaia_diagnostic_case_images_view_tag_check
  check (view_tag in (
    'ear_husk_intact','ear_husk_opened','ear_kernel_closeup','ear_base','ear_tip','tassel_full','tassel_closeup',
    'upper_blade','underside_shade','lower_leaf','upper_whorl','whole_plant','lower_stalk_external','stalk_split','root_crown','root_washed',
    'rice_whole_plant','rice_upper_leaf','rice_lower_leaf','rice_leaf_upper_surface','rice_leaf_underside','rice_leaf_transmitted_light',
    'rice_lower_sheath_waterline','rice_flag_leaf_sheath','rice_split_stem','rice_root_washed','rice_panicle_full','rice_panicle_closeup','rice_grain_closeup',
    'cassava_whole_plant','cassava_upper_leaf','cassava_lower_leaf','cassava_leaf_closeup','cassava_petiole_axil',
    'cassava_green_stem_external','cassava_woody_stem_canker','cassava_stem_cutting_buds','cassava_root_system',
    'cassava_storage_root_exterior','cassava_storage_root_cross_section','cassava_root_rot_closeup','cassava_field_pattern'
  ));
commit;
