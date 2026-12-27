-- Ministry dashboard, farm boundary and satellite workflows.
-- All privileged Ministry RPCs require an authenticated active ministry scope.

create or replace function public.ministry_satellite_farms()
returns jsonb language plpgsql security definer
set search_path = public, extensions
as $$
declare
  v_scope jsonb := public.ministry_scope();
  v_level text := v_scope->>'level';
  v_state text := v_scope->>'state';
  v_lga text := v_scope->>'lga';
  v_result jsonb;
begin
  if auth.uid() is null or v_level = 'none' then
    raise exception 'ministry access required' using errcode='42501';
  end if;
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',f.id,'name',f.name,'crop',f.crop,'state',fr.state,'lga',fr.lga,
    'area_hectares',f.area_hectares,
    'polygon',case when f.polygon is not null then ST_AsGeoJSON(f.polygon)::jsonb else f.boundary end,
    'centroid_lat',coalesce(f.centroid_lat,case when f.centroid is not null then ST_Y(f.centroid) end),
    'centroid_lng',coalesce(f.centroid_lng,case when f.centroid is not null then ST_X(f.centroid) end),
    'farmer_id',fr.user_id,'farmer_name',fr.full_name
  ) order by f.created_at desc),'[]'::jsonb)
  into v_result
  from public.farms f join public.farmer_registry fr on fr.user_id=f.user_id
  where v_level in ('national','federal','ifad')
     or (v_level='state' and fr.state=v_state)
     or (v_level='lga' and fr.state=v_state and fr.lga=v_lga);
  return v_result;
end; $$;

create or replace function public.ministry_farm_satellite_summary(p_farm_id uuid)
returns jsonb language plpgsql security definer
set search_path = public, extensions
as $$
declare
  v_scope jsonb := public.ministry_scope();
  v_level text := v_scope->>'level';
  v_state text := v_scope->>'state';
  v_lga text := v_scope->>'lga';
  v_farm record;
  v_ndvi jsonb; v_ndmi jsonb; v_ndwi jsonb; v_savi jsonb;
  v_trend jsonb; v_alerts jsonb;
begin
  if auth.uid() is null or v_level='none' then
    raise exception 'ministry access required' using errcode='42501';
  end if;
  select f.*,fr.state as farmer_state,fr.lga as farmer_lga into v_farm
  from public.farms f join public.farmer_registry fr on fr.user_id=f.user_id
  where f.id=p_farm_id and (
    v_level in ('national','federal','ifad')
    or (v_level='state' and fr.state=v_state)
    or (v_level='lga' and fr.state=v_state and fr.lga=v_lga)
  );
  if not found then raise exception 'farm not found in your ministry scope' using errcode='42501'; end if;

  select to_jsonb(s) into v_ndvi from (
    select captured_date,mean_value,min_value,max_value,cloud_pct,healthy_pct,moderate_pct,stressed_pct,bare_pct,water_pct
    from public.farm_satellite_snapshots where farm_id=p_farm_id and upper(index_type)='NDVI'
    order by captured_date desc,created_at desc limit 1
  ) s;
  select to_jsonb(s) into v_ndmi from (
    select captured_date,mean_value,min_value,max_value,cloud_pct,healthy_pct,moderate_pct,stressed_pct,bare_pct,water_pct
    from public.farm_satellite_snapshots where farm_id=p_farm_id and upper(index_type)='NDMI'
    order by captured_date desc,created_at desc limit 1
  ) s;
  select to_jsonb(s) into v_ndwi from (
    select captured_date,mean_value,min_value,max_value,cloud_pct,healthy_pct,moderate_pct,stressed_pct,bare_pct,water_pct
    from public.farm_satellite_snapshots where farm_id=p_farm_id and upper(index_type)='NDWI'
    order by captured_date desc,created_at desc limit 1
  ) s;
  select to_jsonb(s) into v_savi from (
    select captured_date,mean_value,min_value,max_value,cloud_pct,healthy_pct,moderate_pct,stressed_pct,bare_pct,water_pct
    from public.farm_satellite_snapshots where farm_id=p_farm_id and upper(index_type)='SAVI'
    order by captured_date desc,created_at desc limit 1
  ) s;
  select coalesce(jsonb_agg(jsonb_build_object('captured_date',x.captured_date,'mean_value',x.mean_value) order by x.captured_date),'[]'::jsonb)
  into v_trend from (
    select distinct on (captured_date) captured_date,mean_value
    from public.farm_satellite_snapshots
    where farm_id=p_farm_id and upper(index_type)='NDVI' and captured_date>=current_date-90
    order by captured_date,created_at desc
  ) x;
  select coalesce(jsonb_agg(jsonb_build_object('id',a.id,'severity',a.severity,'title',a.title,'body',a.body,'triggered_at',a.triggered_at) order by a.triggered_at desc),'[]'::jsonb)
  into v_alerts from public.farm_alerts a where a.farm_id=p_farm_id and a.acknowledged_at is null;

  return jsonb_build_object(
    'farm',jsonb_build_object(
      'id',v_farm.id,'name',v_farm.name,'crop',v_farm.crop,'area_hectares',v_farm.area_hectares,
      'polygon',case when v_farm.polygon is not null then ST_AsGeoJSON(v_farm.polygon)::jsonb else v_farm.boundary end,
      'centroid_lat',coalesce(v_farm.centroid_lat,case when v_farm.centroid is not null then ST_Y(v_farm.centroid) end),
      'centroid_lng',coalesce(v_farm.centroid_lng,case when v_farm.centroid is not null then ST_X(v_farm.centroid) end)
    ),
    'ndvi',v_ndvi,'ndmi',v_ndmi,'ndwi',v_ndwi,'savi',v_savi,'trend_90d',v_trend,'alerts',v_alerts
  );
end; $$;

create or replace function public.ministry_dismiss_farm_alert(p_alert_id uuid)
returns jsonb language plpgsql security definer set search_path=public
as $$
declare
  v_scope jsonb:=public.ministry_scope();
  v_level text:=v_scope->>'level'; v_state text:=v_scope->>'state'; v_lga text:=v_scope->>'lga';
  v_updated integer;
begin
  if auth.uid() is null or v_level='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  update public.farm_alerts a set acknowledged_at=now()
  from public.farms f join public.farmer_registry fr on fr.user_id=f.user_id
  where a.id=p_alert_id and a.farm_id=f.id and (
    v_level in ('national','federal','ifad')
    or (v_level='state' and fr.state=v_state)
    or (v_level='lga' and fr.state=v_state and fr.lga=v_lga)
  );
  get diagnostics v_updated=row_count;
  if v_updated=0 then raise exception 'alert not found in your ministry scope' using errcode='42501'; end if;
  return jsonb_build_object('ok',true);
end; $$;

create or replace function public.ministry_save_farm_polygon(p_farmer_id uuid,p_polygon jsonb)
returns jsonb language plpgsql security definer
set search_path=public,extensions
as $$
declare
  v_scope jsonb:=public.ministry_scope();
  v_level text:=v_scope->>'level'; v_state text:=v_scope->>'state'; v_lga text:=v_scope->>'lga';
  v_farmer record; v_geom geometry; v_centroid geometry;
  v_area_m2 double precision; v_perimeter_m double precision; v_area_ha double precision;
  v_vertices integer; v_farmer_farm_id uuid; v_farm_id uuid;
begin
  if auth.uid() is null or v_level='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  if p_polygon is null or jsonb_typeof(p_polygon)<>'object' or p_polygon->>'type'<>'Polygon'
     or jsonb_typeof(p_polygon->'coordinates')<>'array' or jsonb_array_length(p_polygon->'coordinates')=0
     or jsonb_typeof(p_polygon->'coordinates'->0)<>'array' or jsonb_array_length(p_polygon->'coordinates'->0)<4 then
    raise exception 'invalid polygon GeoJSON';
  end if;
  select * into v_farmer from public.farmer_registry fr where fr.user_id=p_farmer_id and (
    v_level in ('national','federal','ifad')
    or (v_level='state' and fr.state=v_state)
    or (v_level='lga' and fr.state=v_state and fr.lga=v_lga)
  ) limit 1 for update;
  if not found then raise exception 'farmer not found in your ministry scope' using errcode='42501'; end if;
  begin v_geom:=ST_SetSRID(ST_GeomFromGeoJSON(p_polygon::text),4326);
  exception when others then raise exception 'invalid polygon geometry'; end;
  if GeometryType(v_geom)<>'POLYGON' or ST_IsEmpty(v_geom) or not ST_IsValid(v_geom) then
    raise exception 'invalid polygon geometry: %',ST_IsValidReason(v_geom);
  end if;
  if exists(select 1 from ST_DumpPoints(v_geom) dp where ST_X(dp.geom)<-180 or ST_X(dp.geom)>180 or ST_Y(dp.geom)<-90 or ST_Y(dp.geom)>90) then
    raise exception 'polygon contains coordinates outside valid latitude/longitude ranges';
  end if;
  v_area_m2:=ST_Area(v_geom::geography); v_perimeter_m:=ST_Perimeter(v_geom::geography);
  v_area_ha:=v_area_m2/10000.0; v_vertices:=ST_NPoints(v_geom); v_centroid:=ST_Centroid(v_geom);
  if v_area_ha<=0 or v_area_ha>1000000 then raise exception 'polygon area is outside accepted bounds'; end if;

  update public.farmer_registry set farm_polygon_geojson=p_polygon,farm_polygon=p_polygon,
    polygon_area_hectares=v_area_ha,land_area_hectares=coalesce(land_area_hectares,v_area_ha),
    polygon_centroid_lat=ST_Y(v_centroid),polygon_centroid_lon=ST_X(v_centroid),
    polygon_perimeter_meters=v_perimeter_m,polygon_vertices_count=v_vertices,updated_at=now()
  where user_id=p_farmer_id;

  select id into v_farmer_farm_id from public.farmer_farms
  where farmer_user_id=p_farmer_id and lower(name)='primary farm' limit 1 for update;
  if v_farmer_farm_id is null then
    insert into public.farmer_farms(farmer_user_id,name,polygon_geojson,polygon_area_hectares,polygon_perimeter_meters,polygon_vertices_count,centroid_lat,centroid_lon,is_primary)
    values(p_farmer_id,'Primary Farm',p_polygon,v_area_ha,v_perimeter_m,v_vertices,ST_Y(v_centroid),ST_X(v_centroid),true)
    returning id into v_farmer_farm_id;
  else
    update public.farmer_farms set polygon_geojson=p_polygon,polygon_area_hectares=v_area_ha,
      polygon_perimeter_meters=v_perimeter_m,polygon_vertices_count=v_vertices,
      centroid_lat=ST_Y(v_centroid),centroid_lon=ST_X(v_centroid),is_primary=true,updated_at=now()
    where id=v_farmer_farm_id;
  end if;
  update public.farmer_farms set is_primary=false,updated_at=now()
  where farmer_user_id=p_farmer_id and is_primary=true and id<>v_farmer_farm_id;

  select id into v_farm_id from public.farms where user_id=p_farmer_id order by created_at asc limit 1 for update;
  if v_farm_id is null then
    insert into public.farms(user_id,name,crop,boundary,area_m2,area_acres,area_hectares,boundary_length_m,perimeter_m,perimeter_meters,centroid_lat,centroid_lng,state,lga,community,ward,polygon,centroid,completed)
    values(p_farmer_id,coalesce(v_farmer.full_name,'Farmer')||' Farm',coalesce(v_farmer.primary_crops,v_farmer.crop),p_polygon,
      v_area_m2,v_area_m2/4046.8564224,v_area_ha,v_perimeter_m,v_perimeter_m,v_perimeter_m,
      ST_Y(v_centroid),ST_X(v_centroid),v_farmer.state,v_farmer.lga,v_farmer.community,v_farmer.ward,v_geom,v_centroid,true)
    returning id into v_farm_id;
  else
    update public.farms set boundary=p_polygon,area_m2=v_area_m2,area_acres=v_area_m2/4046.8564224,
      area_hectares=v_area_ha,boundary_length_m=v_perimeter_m,perimeter_m=v_perimeter_m,
      perimeter_meters=v_perimeter_m,centroid_lat=ST_Y(v_centroid),centroid_lng=ST_X(v_centroid),
      state=v_farmer.state,lga=v_farmer.lga,community=v_farmer.community,ward=v_farmer.ward,
      polygon=v_geom,centroid=v_centroid,completed=true,updated_at=now() where id=v_farm_id;
  end if;
  return jsonb_build_object('ok',true,'farmer_id',p_farmer_id,'farmer_farm_id',v_farmer_farm_id,'farm_id',v_farm_id,'area_hectares',round(v_area_ha::numeric,4),'vertices',v_vertices);
end; $$;

-- Backfill existing registered farm boundaries into the satellite farm index.
insert into public.farms(
  user_id,name,crop,boundary,area_m2,area_acres,area_hectares,
  boundary_length_m,perimeter_m,perimeter_meters,centroid_lat,centroid_lng,
  state,lga,community,ward,polygon,centroid,completed
)
select
  fr.user_id,coalesce(fr.full_name,'Farmer')||' Farm',coalesce(fr.primary_crops,fr.crop),
  fr.farm_polygon_geojson,
  ST_Area(g.geom::geography),ST_Area(g.geom::geography)/4046.8564224,ST_Area(g.geom::geography)/10000.0,
  ST_Perimeter(g.geom::geography),ST_Perimeter(g.geom::geography),ST_Perimeter(g.geom::geography),
  ST_Y(ST_Centroid(g.geom)),ST_X(ST_Centroid(g.geom)),
  fr.state,fr.lga,fr.community,fr.ward,g.geom,ST_Centroid(g.geom),true
from public.farmer_registry fr
cross join lateral (
  select ST_SetSRID(ST_GeomFromGeoJSON(fr.farm_polygon_geojson::text),4326) geom
) g
where fr.user_id is not null
  and fr.farm_polygon_geojson->>'type'='Polygon'
  and ST_IsValid(g.geom)
  and not exists(select 1 from public.farms f where f.user_id=fr.user_id);

-- Guard previously unscoped aggregate Ministry RPCs with the active access record.
do $guard$
begin
  if to_regprocedure('public.ministry_cooperative_network()') is not null and to_regprocedure('public.ministry_cooperative_network_internal()') is null then alter function public.ministry_cooperative_network() rename to ministry_cooperative_network_internal; end if;
  if to_regprocedure('public.ministry_disease_map(integer)') is not null and to_regprocedure('public.ministry_disease_map_internal(integer)') is null then alter function public.ministry_disease_map(integer) rename to ministry_disease_map_internal; end if;
  if to_regprocedure('public.ministry_extension_impact()') is not null and to_regprocedure('public.ministry_extension_impact_internal()') is null then alter function public.ministry_extension_impact() rename to ministry_extension_impact_internal; end if;
  if to_regprocedure('public.ministry_farmer_registry(text,text,text)') is not null and to_regprocedure('public.ministry_farmer_registry_internal(text,text,text)') is null then alter function public.ministry_farmer_registry(text,text,text) rename to ministry_farmer_registry_internal; end if;
  if to_regprocedure('public.ministry_food_security_index()') is not null and to_regprocedure('public.ministry_food_security_index_internal()') is null then alter function public.ministry_food_security_index() rename to ministry_food_security_index_internal; end if;
  if to_regprocedure('public.ministry_harvest_forecast(text)') is not null and to_regprocedure('public.ministry_harvest_forecast_internal(text)') is null then alter function public.ministry_harvest_forecast(text) rename to ministry_harvest_forecast_internal; end if;
  if to_regprocedure('public.ministry_national_summary(integer)') is not null and to_regprocedure('public.ministry_national_summary_internal(integer)') is null then alter function public.ministry_national_summary(integer) rename to ministry_national_summary_internal; end if;
  if to_regprocedure('public.ministry_policy_simulator(text,text,numeric)') is not null and to_regprocedure('public.ministry_policy_simulator_internal(text,text,numeric)') is null then alter function public.ministry_policy_simulator(text,text,numeric) rename to ministry_policy_simulator_internal; end if;
  if to_regprocedure('public.ministry_price_monitor()') is not null and to_regprocedure('public.ministry_price_monitor_internal()') is null then alter function public.ministry_price_monitor() rename to ministry_price_monitor_internal; end if;
  if to_regprocedure('public.ministry_program_delivery()') is not null and to_regprocedure('public.ministry_program_delivery_internal()') is null then alter function public.ministry_program_delivery() rename to ministry_program_delivery_internal; end if;
  if to_regprocedure('public.ministry_rosca_oversight(text)') is not null and to_regprocedure('public.ministry_rosca_oversight_internal(text)') is null then alter function public.ministry_rosca_oversight(text) rename to ministry_rosca_oversight_internal; end if;
  if to_regprocedure('public.ministry_yield_gap()') is not null and to_regprocedure('public.ministry_yield_gap_internal()') is null then alter function public.ministry_yield_gap() rename to ministry_yield_gap_internal; end if;
end $guard$;

create or replace function public.ministry_cooperative_network() returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_cooperative_network_internal(); end; $$;
create or replace function public.ministry_disease_map(p_days integer default 30) returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_disease_map_internal(p_days); end; $$;
create or replace function public.ministry_extension_impact() returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_extension_impact_internal(); end; $$;
create or replace function public.ministry_farmer_registry(p_state text default null,p_crop text default null,p_search text default null) returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_farmer_registry_internal(p_state,p_crop,p_search); end; $$;
create or replace function public.ministry_food_security_index() returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_food_security_index_internal(); end; $$;
create or replace function public.ministry_harvest_forecast(p_crop text default null) returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_harvest_forecast_internal(p_crop); end; $$;
create or replace function public.ministry_national_summary(p_days integer default 7) returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_national_summary_internal(p_days); end; $$;
create or replace function public.ministry_policy_simulator(p_policy text,p_target text default null,p_magnitude numeric default 0) returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_policy_simulator_internal(p_policy,p_target,p_magnitude); end; $$;
create or replace function public.ministry_price_monitor() returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_price_monitor_internal(); end; $$;
create or replace function public.ministry_program_delivery() returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_program_delivery_internal(); end; $$;
create or replace function public.ministry_rosca_oversight(p_state text default null) returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_rosca_oversight_internal(p_state); end; $$;
create or replace function public.ministry_yield_gap() returns json language plpgsql security definer set search_path=public as $$ begin
  if auth.uid() is null or coalesce(public.ministry_scope()->>'level','none')='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  return public.ministry_yield_gap_internal(); end; $$;

do $$
declare f record;
begin
  for f in
    select p.oid::regprocedure signature
    from pg_proc p join pg_namespace n on n.oid=p.pronamespace
    where n.nspname='public' and p.proname like 'ministry\_%' escape '\'
      and right(p.proname,9) <> '_internal'
  loop
    execute format('revoke all on function %s from public, anon',f.signature);
    execute format('grant execute on function %s to authenticated',f.signature);
  end loop;
end $$;

revoke all on function public.ministry_cooperative_network_internal() from public,anon,authenticated;
revoke all on function public.ministry_disease_map_internal(integer) from public,anon,authenticated;
revoke all on function public.ministry_extension_impact_internal() from public,anon,authenticated;
revoke all on function public.ministry_farmer_registry_internal(text,text,text) from public,anon,authenticated;
revoke all on function public.ministry_food_security_index_internal() from public,anon,authenticated;
revoke all on function public.ministry_harvest_forecast_internal(text) from public,anon,authenticated;
revoke all on function public.ministry_national_summary_internal(integer) from public,anon,authenticated;
revoke all on function public.ministry_policy_simulator_internal(text,text,numeric) from public,anon,authenticated;
revoke all on function public.ministry_price_monitor_internal() from public,anon,authenticated;
revoke all on function public.ministry_program_delivery_internal() from public,anon,authenticated;
revoke all on function public.ministry_rosca_oversight_internal(text) from public,anon,authenticated;
revoke all on function public.ministry_yield_gap_internal() from public,anon,authenticated;
