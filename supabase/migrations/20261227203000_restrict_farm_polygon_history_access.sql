create or replace function public.get_farm_polygon_history(p_farm_id uuid)
returns json
language plpgsql
security definer
set search_path = public
as $$
declare v_result json;
begin
  if auth.uid() is null then raise exception 'auth required' using errcode='42501'; end if;
  if not exists (
    select 1 from public.farms f
    where f.id = p_farm_id and public.can_access_farmer(f.user_id)
  ) then
    raise exception 'not authorized to view this farm history' using errcode='42501';
  end if;
  select coalesce(json_agg(row_to_json(t)), '[]'::json) into v_result
  from (
    select id, polygon, area_hectares, centroid_lat, centroid_lon, archived_at
    from public.farm_polygon_history
    where farm_id = p_farm_id
    order by archived_at desc
    limit 20
  ) t;
  return v_result;
end;
$$;
revoke all on function public.get_farm_polygon_history(uuid) from public, anon;
grant execute on function public.get_farm_polygon_history(uuid) to authenticated, service_role;