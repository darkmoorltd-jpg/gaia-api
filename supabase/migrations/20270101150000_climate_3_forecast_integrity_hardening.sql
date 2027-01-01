begin;

create or replace function public.gaia_climate_list_locations()
returns jsonb
language sql
security definer
set search_path=pg_catalog,env_intel
as $$
  select jsonb_build_object(
    'ok',true,
    'locations',coalesce(jsonb_agg(jsonb_build_object(
      'id',id,'climate_id',climate_id,'label',label,
      'latitude',latitude,'longitude',longitude,
      'country_code',country_code,'admin1_code',admin1_code,'admin2_code',admin2_code
    ) order by climate_id),'[]'::jsonb)
  )
  from env_intel.climate_locations;
$$;

create or replace function public.gaia_climate_get_forecasts(
 p_climate_id text,p_start timestamptz,p_end timestamptz,p_variable_codes text[]
) returns jsonb
language plpgsql security definer
set search_path=pg_catalog,env_intel
as $$
declare v_location env_intel.climate_locations%rowtype; v_rows jsonb;
begin
 if p_start is null or p_end is null or p_start>p_end then
   raise exception 'Invalid forecast period' using errcode='22023';
 end if;
 if p_end>now()+interval '16 days' or p_start<now()-interval '2 days'
    or p_end-p_start>interval '16 days' then
   raise exception 'Forecast period exceeds supported bounds' using errcode='22023';
 end if;
 if p_variable_codes is null or cardinality(p_variable_codes)=0 or cardinality(p_variable_codes)>5 then
   raise exception 'Forecast variables required' using errcode='22023';
 end if;
 if exists(select 1 from unnest(p_variable_codes) c
           where c not in ('T2M','TP','RH2M','WS10M','SSRD')) then
   raise exception 'Unsupported forecast variable' using errcode='22023';
 end if;
 select * into v_location from env_intel.climate_locations
 where climate_id=p_climate_id limit 1;
 if not found then
   return jsonb_build_object('ok',false,'error','climate_id_not_found');
 end if;
 with ranked as (
   select f.*,s.source_key,s.source_name,s.publisher,s.licence_name,s.licence_url,
          s.metadata source_metadata,
          row_number() over(
            partition by f.variable_code,f.valid_from,f.valid_to,coalesce(f.ensemble_member,'')
            order by f.issued_at desc,f.created_at desc
          ) rn
   from env_intel.climate_forecasts f
   left join env_intel.source_registry s on s.id=f.source_id
   where f.climate_location_id=v_location.id
     and f.valid_to>=p_start and f.valid_from<=p_end
     and f.variable_code=any(p_variable_codes)
 )
 select coalesce(jsonb_agg(jsonb_build_object(
   'id',id,'variable_code',variable_code,'value',value,'unit',unit,
   'issued_at',issued_at,'valid_from',valid_from,'valid_to',valid_to,
   'lead_hours',lead_hours,'forecast_method',forecast_method,
   'ensemble_member',ensemble_member,'uncertainty',uncertainty,
   'uncertainty_unit',uncertainty_unit,'quality_status',quality_status,
   'metadata',metadata,
   'source',jsonb_build_object('source_key',source_key,'source_name',source_name,
     'publisher',publisher,'licence_name',licence_name,'licence_url',licence_url,
     'metadata',source_metadata)
 ) order by valid_from,variable_code),'[]'::jsonb)
 into v_rows from ranked where rn=1;
 if jsonb_array_length(v_rows)>5000 then
   raise exception 'Forecast query exceeds 5000 records' using errcode='22023';
 end if;
 return jsonb_build_object('ok',true,'location',jsonb_build_object(
   'id',v_location.id,'climate_id',v_location.climate_id,'label',v_location.label,
   'country_code',v_location.country_code,'admin1_code',v_location.admin1_code,
   'admin2_code',v_location.admin2_code,'latitude',v_location.latitude,
   'longitude',v_location.longitude
 ),'forecasts',v_rows);
end;
$$;

create or replace function public.gaia_climate_ingest_forecast_batch(
 p_climate_id text,p_forecasts jsonb,p_source_version text default null,
 p_resolution text default '0p25'
) returns jsonb
language plpgsql security definer
set search_path=pg_catalog,env_intel
as $$
declare
 v_location env_intel.climate_locations%rowtype;
 v_source_id uuid; v_run_id uuid; v_item jsonb;
 v_seen integer:=0; v_inserted integer:=0; v_updated integer:=0;
 v_new boolean; v_code text; v_unit text;
 v_issued timestamptz; v_from timestamptz; v_to timestamptz;
 v_member text; v_lead integer; v_value numeric;
begin
 if p_resolution not in ('0p25','0p1') then
   raise exception 'Unsupported ECMWF resolution';
 end if;
 if p_forecasts is null or jsonb_typeof(p_forecasts)<>'array'
    or jsonb_array_length(p_forecasts)>3000 then
   raise exception 'Forecast batch must contain at most 3000 records';
 end if;
 select * into v_location from env_intel.climate_locations where climate_id=p_climate_id;
 if not found then raise exception 'Climate location not found'; end if;
 select id into v_source_id from env_intel.source_registry
 where source_key='ecmwf_ifs_open_data_v1';
 if v_source_id is null then raise exception 'ECMWF source is not registered'; end if;

 insert into env_intel.ingestion_runs(
   source_id,domain,status,source_version,started_at,processing_version,metadata
 ) values (
   v_source_id,'forecast','running',p_source_version,now(),
   'ecmwf-ifs-normalizer-v2',
   jsonb_build_object('climate_id',p_climate_id,'resolution',p_resolution)
 ) returning id into v_run_id;

 for v_item in select value from jsonb_array_elements(p_forecasts) loop
   v_seen:=v_seen+1;
   if jsonb_typeof(v_item)<>'object'
      or not(v_item?'variable_code' and v_item?'value' and v_item?'unit'
      and v_item?'issued_at' and v_item?'valid_from' and v_item?'valid_to'
      and v_item?'forecast_method' and v_item?'lead_hours') then
     raise exception 'Forecast record missing required fields';
   end if;
   v_code:=v_item->>'variable_code';
   v_unit:=v_item->>'unit';
   v_issued:=(v_item->>'issued_at')::timestamptz;
   v_from:=(v_item->>'valid_from')::timestamptz;
   v_to:=(v_item->>'valid_to')::timestamptz;
   v_lead:=(v_item->>'lead_hours')::integer;
   v_member:=nullif(v_item->>'ensemble_member','');
   v_value:=(v_item->>'value')::numeric;

   if v_code not in ('T2M','TP','RH2M','WS10M','SSRD') then
     raise exception 'Unsupported forecast variable';
   end if;
   if (v_code='T2M' and v_unit<>'°C')
      or (v_code='TP' and v_unit<>'mm')
      or (v_code='RH2M' and v_unit<>'%')
      or (v_code='WS10M' and v_unit<>'m/s')
      or (v_code='SSRD' and v_unit<>'kWh/m²') then
     raise exception 'Forecast variable unit mismatch';
   end if;
   if v_to<v_from or v_issued>now()+interval '1 day'
      or v_from<v_issued or v_to>v_issued+interval '16 days'
      or v_lead<0 or v_lead>384
      or abs(extract(epoch from (v_to-v_issued))/3600-v_lead)>0.01 then
     raise exception 'Invalid forecast timestamps or lead time';
   end if;
   if v_value::text in ('NaN','Infinity','-Infinity')
      or nullif(v_item->>'forecast_method','') is null then
     raise exception 'Invalid forecast value or method';
   end if;
   insert into env_intel.climate_forecasts(
     climate_location_id,source_id,ingestion_run_id,variable_code,value,unit,
     issued_at,valid_from,valid_to,lead_hours,forecast_method,ensemble_member,
     uncertainty,uncertainty_unit,quality_status,metadata
   ) values (
     v_location.id,v_source_id,v_run_id,v_code,v_value,v_unit,
     v_issued,v_from,v_to,v_lead,v_item->>'forecast_method',v_member,
     nullif(v_item->>'uncertainty','')::numeric,
     nullif(v_item->>'uncertainty_unit',''),'unreviewed',
     coalesce(v_item->'metadata','{}'::jsonb)
       || jsonb_build_object('model','IFS','resolution',p_resolution,
                             'source_product','ECMWF IFS Open Data')
   )
   on conflict(climate_location_id,source_id,variable_code,issued_at,
               valid_from,valid_to,(coalesce(ensemble_member,'')))
   do update set
     value=excluded.value,unit=excluded.unit,
     ingestion_run_id=excluded.ingestion_run_id,
     lead_hours=excluded.lead_hours,forecast_method=excluded.forecast_method,
     uncertainty=excluded.uncertainty,uncertainty_unit=excluded.uncertainty_unit,
     quality_status='unreviewed',metadata=excluded.metadata
   returning (xmax=0) into v_new;
   if v_new then v_inserted:=v_inserted+1; else v_updated:=v_updated+1; end if;
 end loop;

 update env_intel.ingestion_runs
 set status='succeeded',completed_at=now(),records_seen=v_seen,
     records_inserted=v_inserted,
     metadata=metadata||jsonb_build_object('records_updated',v_updated,
       'records_upserted',v_inserted+v_updated)
 where id=v_run_id;
 return jsonb_build_object(
   'ok',true,'ingestion_run_id',v_run_id,'records_seen',v_seen,
   'records_inserted',v_inserted,'records_updated',v_updated,
   'records_upserted',v_inserted+v_updated,'status','succeeded',
   'source_key','ecmwf_ifs_open_data_v1'
 );
exception when others then
 if v_run_id is not null then
   update env_intel.ingestion_runs set status='failed',completed_at=now(),
     error_summary=left(sqlerrm,500) where id=v_run_id;
 end if;
 raise;
end;
$$;

revoke all on function public.gaia_climate_list_locations() from public,anon,authenticated;
grant execute on function public.gaia_climate_list_locations() to service_role;
revoke all on function public.gaia_climate_get_forecasts(text,timestamptz,timestamptz,text[]) from public,anon,authenticated;
grant execute on function public.gaia_climate_get_forecasts(text,timestamptz,timestamptz,text[]) to service_role;
revoke all on function public.gaia_climate_ingest_forecast_batch(text,jsonb,text,text) from public,anon,authenticated;
grant execute on function public.gaia_climate_ingest_forecast_batch(text,jsonb,text,text) to service_role;
commit;