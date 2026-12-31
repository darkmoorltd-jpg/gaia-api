-- Correct NASA POWER ingestion accounting.
-- records_inserted is strictly inserts; updates are separately reported.
create or replace function public.gaia_climate_ingest_power_batch(
 p_climate_location_id uuid, p_observations jsonb, p_source_version text default null
) returns jsonb
language plpgsql security definer
set search_path to 'pg_catalog', 'env_intel'
as $function$
declare
 v_source_id uuid; v_run_id uuid; v_item jsonb;
 v_seen integer := 0; v_inserted integer := 0; v_updated integer := 0; v_rows integer := 0;
 v_record_key text; v_variable_code text; v_observed_at timestamptz;
begin
 if jsonb_typeof(p_observations) <> 'array' or jsonb_array_length(p_observations) > 3000 then
  raise exception 'Observations must be an array containing at most 3000 items';
 end if;
 if not exists(select 1 from env_intel.climate_locations where id=p_climate_location_id) then
  raise exception 'Climate location not found';
 end if;
 select id into v_source_id from env_intel.source_registry where source_key='nasa_power_daily_v1';
 if v_source_id is null then raise exception 'NASA POWER source is not registered'; end if;
 insert into env_intel.ingestion_runs(source_id,domain,status,source_version,started_at,processing_version)
 values(v_source_id,'climate','running',p_source_version,now(),'nasa-power-ingestor-v2')
 returning id into v_run_id;
 for v_item in select value from jsonb_array_elements(p_observations) loop
  v_seen := v_seen + 1;
  if not (v_item ? 'variable_code' and v_item ? 'value' and v_item ? 'unit'
          and v_item ? 'observed_at' and v_item ? 'source_record_key') then
   raise exception 'Observation missing required fields';
  end if;
  v_record_key := v_item->>'source_record_key';
  v_variable_code := v_item->>'variable_code';
  v_observed_at := (v_item->>'observed_at')::timestamptz;
  insert into env_intel.climate_observations(
   climate_location_id,source_id,ingestion_run_id,variable_code,value,unit,observed_at,
   method,quality_status,source_record_key,metadata
  ) values(
   p_climate_location_id,v_source_id,v_run_id,v_variable_code,
   (v_item->>'value')::numeric,v_item->>'unit',v_observed_at,'other','unreviewed',
   v_record_key,coalesce(v_item->'metadata','{}'::jsonb) ||
    jsonb_build_object('source_product','NASA POWER Daily API')
  ) on conflict(source_id,source_record_key,variable_code,observed_at) do nothing;
  get diagnostics v_rows = row_count;
  if v_rows = 1 then
   v_inserted := v_inserted + 1;
  else
   update env_intel.climate_observations
   set value=(v_item->>'value')::numeric, unit=v_item->>'unit',
       ingestion_run_id=v_run_id, quality_status='unreviewed',
       metadata=coalesce(v_item->'metadata','{}'::jsonb) ||
        jsonb_build_object('source_product','NASA POWER Daily API')
   where source_id=v_source_id and source_record_key=v_record_key
     and variable_code=v_variable_code and observed_at=v_observed_at;
   get diagnostics v_rows = row_count;
   if v_rows = 1 then v_updated := v_updated + 1; end if;
  end if;
 end loop;
 update env_intel.ingestion_runs
 set status='succeeded',completed_at=now(),records_seen=v_seen,
     records_inserted=v_inserted,records_rejected=0,
     metadata=coalesce(metadata,'{}'::jsonb) ||
      jsonb_build_object('records_updated',v_updated,'records_upserted',v_inserted+v_updated)
 where id=v_run_id;
 return jsonb_build_object('ingestion_run_id',v_run_id,'records_seen',v_seen,
  'records_inserted',v_inserted,'records_updated',v_updated,
  'records_upserted',v_inserted+v_updated,'status','succeeded',
  'source_key','nasa_power_daily_v1');
exception when others then
 if v_run_id is not null then
  update env_intel.ingestion_runs set status='failed',completed_at=now(),
   error_summary=left(sqlerrm,500) where id=v_run_id;
 end if;
 raise;
end;
$function$;
revoke all on function public.gaia_climate_ingest_power_batch(uuid,jsonb,text) from public,anon,authenticated;
grant execute on function public.gaia_climate_ingest_power_batch(uuid,jsonb,text) to service_role;
