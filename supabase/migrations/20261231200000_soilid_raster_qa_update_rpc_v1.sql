create or replace function public.gaia_soil_update_raster_qa(
  p_asset_id uuid,
  p_qa_report jsonb,
  p_qa_status text
) returns jsonb
language plpgsql
security definer
set search_path = env_intel, public
as $$
declare v_count integer;
begin
  if coalesce(auth.jwt()->>'role','') <> 'service_role' then
    raise exception 'service_role required' using errcode='42501';
  end if;
  if p_qa_status not in ('partial','passed','failed','quarantined') then
    raise exception 'invalid QA status' using errcode='22023';
  end if;
  update env_intel.soil_raster_assets
     set qa_status=p_qa_status,
         qa_report=coalesce(qa_report,'{}'::jsonb) || coalesce(p_qa_report,'{}'::jsonb)
   where id=p_asset_id;
  get diagnostics v_count = row_count;
  if v_count=0 then raise exception 'asset not found' using errcode='P0002'; end if;
  return jsonb_build_object('updated',true,'asset_id',p_asset_id,'qa_status',p_qa_status);
end;
$$;
revoke all on function public.gaia_soil_update_raster_qa(uuid,jsonb,text) from public,anon,authenticated;
grant execute on function public.gaia_soil_update_raster_qa(uuid,jsonb,text) to service_role;
