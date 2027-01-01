create or replace function public.gaia_climate_get_history(
 p_climate_id text,p_start_date date,p_end_date date,p_variable_codes text[]
) returns jsonb language plpgsql security definer set search_path=pg_catalog,env_intel as $$
declare v_location env_intel.climate_locations%rowtype; v_rows jsonb;
begin
 if p_start_date is null or p_end_date is null or p_start_date>p_end_date then raise exception 'Invalid date range' using errcode='22023'; end if;
 if p_end_date>current_date or p_end_date-p_start_date>1826 then raise exception 'Date range exceeds bounds' using errcode='22023'; end if;
 if p_variable_codes is null or cardinality(p_variable_codes)=0 then raise exception 'Variables required' using errcode='22023'; end if;
 if exists(select 1 from unnest(p_variable_codes) c where c not in ('T2M','T2M_MAX','T2M_MIN','PRECTOTCORR','RH2M','WS2M','ALLSKY_SFC_SW_DWN')) then raise exception 'Unsupported variable' using errcode='22023'; end if;
 select * into v_location from env_intel.climate_locations where climate_id=p_climate_id limit 1;
 if not found then return jsonb_build_object('ok',false,'error','climate_id_not_found'); end if;
 select coalesce(jsonb_agg(jsonb_build_object('id',o.id,'source_id',o.source_id,'variable_code',o.variable_code,'value',o.value,'unit',o.unit,'observed_at',o.observed_at,'method',o.method,'quality_status',o.quality_status,'uncertainty',o.uncertainty,'uncertainty_unit',o.uncertainty_unit,'metadata',o.metadata,'source',case when s.id is null then null else jsonb_build_object('id',s.id,'source_key',s.source_key,'source_name',s.source_name,'publisher',s.publisher,'verification_status',s.verification_status,'metadata',s.metadata) end) order by o.observed_at,o.variable_code),'[]'::jsonb)
 into v_rows from env_intel.climate_observations o left join env_intel.source_registry s on s.id=o.source_id
 where o.climate_location_id=v_location.id and o.observed_at>=p_start_date::timestamptz and o.observed_at<(p_end_date+1)::timestamptz and o.variable_code=any(p_variable_codes);
 if jsonb_array_length(v_rows)>5000 then raise exception 'Query exceeds 5000 records' using errcode='22023'; end if;
 return jsonb_build_object('ok',true,'location',jsonb_build_object('id',v_location.id,'climate_id',v_location.climate_id,'label',v_location.label,'country_code',v_location.country_code,'admin1_code',v_location.admin1_code,'admin2_code',v_location.admin2_code,'latitude',v_location.latitude,'longitude',v_location.longitude,'spatial_support',v_location.spatial_support,'spatial_resolution_m',v_location.spatial_resolution_m),'observations',v_rows);
end; $$;
revoke all on function public.gaia_climate_get_history(text,date,date,text[]) from public,anon,authenticated;
grant execute on function public.gaia_climate_get_history(text,date,date,text[]) to service_role;
