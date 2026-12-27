create or replace function public.ministry_record_satellite_ndvi(
  p_farm_id uuid,
  p_ndvi numeric,
  p_observed_date date default current_date,
  p_pixel_breakdown jsonb default '{}'::jsonb
)
returns jsonb language plpgsql security definer set search_path=public
as $$
declare
  v_scope jsonb:=public.ministry_scope();
  v_level text:=v_scope->>'level'; v_state text:=v_scope->>'state'; v_lga text:=v_scope->>'lga';
  v_farmer_id uuid; v_total integer;
  v_bare numeric; v_stressed numeric; v_moderate numeric; v_healthy numeric;
  v_red integer; v_orange integer; v_yellow integer; v_light_green integer; v_dark_green integer;
begin
  if auth.uid() is null or v_level='none' then raise exception 'ministry access required' using errcode='42501'; end if;
  if p_ndvi is null or p_ndvi < -1 or p_ndvi > 1 then raise exception 'NDVI must be between -1 and 1'; end if;
  select f.user_id into v_farmer_id from public.farms f
  join public.farmer_registry fr on fr.user_id=f.user_id
  where f.id=p_farm_id and (
    v_level in ('national','federal','ifad')
    or (v_level='state' and fr.state=v_state)
    or (v_level='lga' and fr.state=v_state and fr.lga=v_lga)
  );
  if v_farmer_id is null then raise exception 'farm not found in your ministry scope' using errcode='42501'; end if;
  v_total:=coalesce(nullif(p_pixel_breakdown->>'total','')::integer,0);
  v_red:=coalesce(nullif(p_pixel_breakdown->>'red','')::integer,0);
  v_orange:=coalesce(nullif(p_pixel_breakdown->>'orange','')::integer,0);
  v_yellow:=coalesce(nullif(p_pixel_breakdown->>'yellow','')::integer,0);
  v_light_green:=coalesce(nullif(p_pixel_breakdown->>'light_green','')::integer,0);
  v_dark_green:=coalesce(nullif(p_pixel_breakdown->>'dark_green','')::integer,0);
  if v_total<=0 or v_red<0 or v_orange<0 or v_yellow<0 or v_light_green<0 or v_dark_green<0 then
    raise exception 'invalid satellite pixel breakdown';
  end if;
  v_bare:=round(100.0*v_red/v_total,2);
  v_stressed:=round(100.0*v_orange/v_total,2);
  v_moderate:=round(100.0*v_yellow/v_total,2);
  v_healthy:=round(100.0*(v_light_green+v_dark_green)/v_total,2);
  insert into public.farm_satellite_snapshots(
    farm_id,captured_date,index_type,mean_value,pixel_count,healthy_pct,moderate_pct,stressed_pct,bare_pct,source,raw_response
  ) values(
    p_farm_id,coalesce(p_observed_date,current_date),'NDVI',p_ndvi,v_total,
    v_healthy,v_moderate,v_stressed,v_bare,'gaia-api-sentinel-2',p_pixel_breakdown
  )
  on conflict(farm_id,captured_date,index_type) do update set
    mean_value=excluded.mean_value,pixel_count=excluded.pixel_count,
    healthy_pct=excluded.healthy_pct,moderate_pct=excluded.moderate_pct,
    stressed_pct=excluded.stressed_pct,bare_pct=excluded.bare_pct,
    source=excluded.source,raw_response=excluded.raw_response;
  insert into public.farm_ndvi_history(farm_id,user_id,observed_date,ndvi)
  values(p_farm_id,v_farmer_id,coalesce(p_observed_date,current_date),p_ndvi)
  on conflict(farm_id,observed_date) do update set ndvi=excluded.ndvi,user_id=excluded.user_id;
  update public.farmer_registry set latest_ndvi=p_ndvi,latest_ndvi_at=now(),
    latest_ndvi_health=case when p_ndvi>=0.6 then 'healthy' when p_ndvi>=0.4 then 'moderate' when p_ndvi>=0.2 then 'stressed' else 'bare' end,
    satellite_verified=true,satellite_verified_at=now(),updated_at=now()
  where user_id=v_farmer_id;
  return jsonb_build_object(
    'ok',true,'farm_id',p_farm_id,'ndvi',p_ndvi,
    'health',case when p_ndvi>=0.6 then 'healthy' when p_ndvi>=0.4 then 'moderate' when p_ndvi>=0.2 then 'stressed' else 'bare' end,
    'captured_date',coalesce(p_observed_date,current_date)
  );
end; $$;
revoke all on function public.ministry_record_satellite_ndvi(uuid,numeric,date,jsonb) from public,anon;
grant execute on function public.ministry_record_satellite_ndvi(uuid,numeric,date,jsonb) to authenticated;
