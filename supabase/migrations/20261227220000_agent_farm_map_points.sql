-- Agent-scoped farm overview for the mobile field map.
-- Returns only farms registered by the authenticated agent; never exposes
-- another agent's farm coordinates or farmer PII.
create or replace function public.get_agent_farm_map()
returns json
language plpgsql
security definer
set search_path = public
as $$
declare
  v_agent_id uuid := auth.uid();
  v_role text;
  v_result json;
begin
  if v_agent_id is null then
    raise exception 'auth required';
  end if;

  select role into v_role
  from public.user_profiles
  where user_id = v_agent_id;

  if v_role is distinct from 'agent' then
    raise exception 'agent account required';
  end if;

  select coalesce(json_agg(row_to_json(t)), '[]'::json)
  into v_result
  from (
    select
      fr.user_id as farmer_id,
      fr.full_name,
      fr.state,
      fr.lga,
      fr.primary_crops,
      coalesce(fr.polygon_centroid_lat, fr.gps_lat) as latitude,
      coalesce(fr.polygon_centroid_lon, fr.gps_lon) as longitude,
      fr.farm_polygon_geojson as polygon_geojson,
      fr.polygon_area_hectares as area_hectares,
      coalesce(fv.status, 'unverified') as verification_status,
      fr.created_at
    from public.farmer_registry fr
    left join lateral (
      select status
      from public.farmer_verifications
      where user_id = fr.user_id
      order by created_at desc
      limit 1
    ) fv on true
    where fr.registered_by_agent = v_agent_id
      and (
        (fr.polygon_centroid_lat is not null and fr.polygon_centroid_lon is not null)
        or (fr.gps_lat is not null and fr.gps_lon is not null)
        or fr.farm_polygon_geojson is not null
      )
    order by fr.created_at desc
    limit 2000
  ) t;

  return coalesce(v_result, '[]'::json);
end;
$$;

revoke all on function public.get_agent_farm_map() from public, anon;
grant execute on function public.get_agent_farm_map() to authenticated;
