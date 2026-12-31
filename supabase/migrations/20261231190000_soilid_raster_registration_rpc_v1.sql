-- Service-role-only bridge from the ingestion worker to the private env_intel schema.
create or replace function public.gaia_soil_register_raster_asset(p_asset jsonb)
returns jsonb
language plpgsql
security definer
set search_path = env_intel, public
as $$
declare
  v_source_id uuid;
  v_asset_id uuid;
  v_status text;
begin
  if coalesce(auth.jwt()->>'role','') <> 'service_role' then
    raise exception 'service_role required' using errcode = '42501';
  end if;

  insert into env_intel.source_registry
    (source_key, source_name, publisher, source_domain, source_type,
     licence_name, licence_url, terms_url, spatial_resolution,
     verification_status, permitted_use, metadata)
  values
    ('isric_soilgrids_2','SoilGrids 2.0','ISRIC - World Soil Information',
     'soil','modelled_raster','CC BY 4.0',
     'https://creativecommons.org/licenses/by/4.0/',
     'https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_01.html',
     'nominal 250 m','verified',
     'Regional and national screening; not farm-level decisions',
     jsonb_build_object('attribution','Poggio et al. (2021), SoilGrids 2.0, ISRIC - World Soil Information; CC BY 4.0.',
                        'distribution','https://files.isric.org/soilgrids/latest/data/'))
  on conflict (source_key) do update set updated_at=now()
  returning id into v_source_id;

  insert into env_intel.soil_raster_assets
    (source_id,dataset_key,dataset_version,asset_key,asset_role,
     property_code,statistic_code,depth_top_cm,depth_bottom_cm,
     native_crs,pixel_size_x,pixel_size_y,raster_width,raster_height,
     nodata_value,scale_factor,offset_value,unit,source_uri,object_uri,
     sha256,byte_size,media_type,coverage_geojson,processed_at,
     evidence_status,qa_status,qa_report,processing_version,metadata)
  values
    (v_source_id,p_asset->>'dataset_key',p_asset->>'dataset_version',
     p_asset->>'asset_key',p_asset->>'asset_role',p_asset->>'property_code',
     p_asset->>'statistic_code',(p_asset->>'depth_top_cm')::numeric,
     (p_asset->>'depth_bottom_cm')::numeric,p_asset->>'native_crs',
     (p_asset->>'pixel_size_x')::numeric,(p_asset->>'pixel_size_y')::numeric,
     (p_asset->>'raster_width')::integer,(p_asset->>'raster_height')::integer,
     p_asset->>'nodata_value',(p_asset->>'scale_factor')::numeric,
     (p_asset->>'offset_value')::numeric,p_asset->>'unit',p_asset->>'source_uri',
     p_asset->>'object_uri',p_asset->>'sha256',(p_asset->>'byte_size')::bigint,
     coalesce(p_asset->>'media_type','image/tiff'),
     coalesce(p_asset->'coverage_geojson','{}'::jsonb),
     (p_asset->>'processed_at')::timestamptz,'mapped_estimate',
     coalesce(p_asset->>'qa_status','partial'),
     coalesce(p_asset->'qa_report','{}'::jsonb),
     p_asset->>'processing_version',coalesce(p_asset->'metadata','{}'::jsonb))
  on conflict (dataset_key,dataset_version,asset_key,property_code,statistic_code,
               depth_top_cm,depth_bottom_cm,sha256) do nothing
  returning id into v_asset_id;

  if v_asset_id is null then
    v_status := 'duplicate';
    select id into v_asset_id from env_intel.soil_raster_assets
     where dataset_key=p_asset->>'dataset_key'
       and dataset_version=p_asset->>'dataset_version'
       and asset_key=p_asset->>'asset_key'
       and property_code=p_asset->>'property_code'
       and statistic_code=p_asset->>'statistic_code'
       and depth_top_cm=(p_asset->>'depth_top_cm')::numeric
       and depth_bottom_cm=(p_asset->>'depth_bottom_cm')::numeric
       and sha256=p_asset->>'sha256';
  else
    v_status := 'inserted';
  end if;
  return jsonb_build_object('status',v_status,'asset_id',v_asset_id,'source_id',v_source_id);
end;
$$;

revoke all on function public.gaia_soil_register_raster_asset(jsonb) from public, anon, authenticated;
grant execute on function public.gaia_soil_register_raster_asset(jsonb) to service_role;
