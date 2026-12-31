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
    'cassava_storage_root_exterior','cassava_storage_root_cross_section','cassava_root_rot_closeup','cassava_field_pattern',
    'potato_whole_plant','potato_upper_leaf','potato_lower_leaf','potato_leaf_underside','potato_lesion_closeup',
    'potato_stem_base','potato_stem_cross_section','potato_root_system','potato_seed_tuber_sprouts',
    'potato_tuber_exterior','potato_tuber_eye_closeup','potato_tuber_cross_section','potato_tuber_rot_closeup','potato_field_pattern',
    'sweetpotato_whole_plant','sweetpotato_upper_leaf','sweetpotato_lower_leaf','sweetpotato_leaf_underside','sweetpotato_leaf_lesion_closeup',
    'sweetpotato_vine_base','sweetpotato_vine_cross_section','sweetpotato_petiole_node','sweetpotato_fibrous_root_system',
    'sweetpotato_storage_root_exterior','sweetpotato_storage_root_cross_section','sweetpotato_root_damage_closeup',
    'sweetpotato_field_pattern','sweetpotato_planting_vine_cutting','sweetpotato_storage_root_storage',
    'soybean_whole_plant','soybean_seedling','soybean_upper_leaf','soybean_lower_leaf','soybean_leaf_underside','soybean_leaf_lesion_closeup','soybean_leaf_pustule_closeup','soybean_stem_base','soybean_stem_cross_section','soybean_root_washed','soybean_root_nodules','soybean_pod_cluster','soybean_pod_closeup','soybean_seed_closeup','soybean_field_pattern',
    'groundnut_whole_plant','groundnut_seedling','groundnut_upper_leaf','groundnut_lower_leaf','groundnut_leaf_underside','groundnut_leaf_lesion_closeup','groundnut_rust_pustule_closeup','groundnut_stem_base','groundnut_stem_cross_section','groundnut_root_system','groundnut_root_nodules','groundnut_peg_attachment','groundnut_peg_closeup','groundnut_pod_cluster','groundnut_pod_shell_closeup','groundnut_kernel_closeup','groundnut_field_pattern',
    'yam_whole_vine','yam_vine_base','yam_stem_external','yam_stem_cross_section','yam_leaf_upper','yam_leaf_lower','yam_leaf_lesion_closeup','yam_leaf_mosaic_pattern','yam_leaf_vein_pattern','yam_tendril_and_leaf_node','yam_root_system','yam_tuber_whole','yam_tuber_skin_closeup','yam_tuber_eye_bud','yam_tuber_cut_surface','yam_tuber_rot_margin','yam_tuber_cross_section','yam_field_pattern','yam_storage_conditions'
  ));
commit;
