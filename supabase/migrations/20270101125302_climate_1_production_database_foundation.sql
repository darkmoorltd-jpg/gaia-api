-- CLIMATE-1 production database foundation.
-- Applied to production project pxvtvuwlpzwlkdoxjrep as migration
-- climate_1_production_database_foundation (20270101125302).
-- Internal schema: service-role only; RLS is enabled on every table.
begin;
create schema if not exists env_intel;
revoke all on schema env_intel from public, anon, authenticated;
grant usage on schema env_intel to service_role;
create table if not exists env_intel.source_registry (
 id uuid primary key default gen_random_uuid(), source_key text not null unique,
 source_name text not null, publisher text not null, source_domain text not null,
 source_type text not null, licence_name text, licence_url text, terms_url text,
 spatial_resolution text, temporal_resolution text, update_cadence text,
 coverage_geojson jsonb, permitted_use text,
 verification_status text not null default 'unreviewed'
  check (verification_status in ('unreviewed','reviewed','verified','restricted','rejected')),
 metadata jsonb not null default '{}'::jsonb,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists env_intel.ingestion_runs (
 id uuid primary key default gen_random_uuid(),
 source_id uuid not null references env_intel.source_registry(id),
 domain text not null check (domain in ('climate','soil')),
 status text not null default 'queued' check (status in ('queued','running','succeeded','partial','failed','cancelled')),
 source_version text, source_checksum text, started_at timestamptz, completed_at timestamptz,
 records_seen bigint not null default 0 check(records_seen >= 0),
 records_inserted bigint not null default 0 check(records_inserted >= 0),
 records_rejected bigint not null default 0 check(records_rejected >= 0),
 error_summary text, processing_version text,
 metadata jsonb not null default '{}'::jsonb, created_at timestamptz not null default now()
);
create table if not exists env_intel.climate_locations (
 id uuid primary key default gen_random_uuid(),
 climate_id text not null unique default ('CID-' || upper(substr(replace(gen_random_uuid()::text,'-',''),1,16))),
 label text, country_code char(2), admin1_code text, admin2_code text,
 latitude numeric not null check(latitude between -90 and 90),
 longitude numeric not null check(longitude between -180 and 180),
 location geography(Point,4326),
 spatial_support text not null default 'point'
  check(spatial_support in ('point','grid_cell','farm_centroid','admin_area','station')),
 spatial_resolution_m numeric check(spatial_resolution_m is null or spatial_resolution_m >= 0),
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 unique(latitude,longitude,spatial_support)
);
create index if not exists climate_locations_admin_idx on env_intel.climate_locations(country_code,admin1_code,admin2_code);
create index if not exists climate_locations_location_gix on env_intel.climate_locations using gist(location);
create table if not exists env_intel.climate_observations (
 id uuid primary key default gen_random_uuid(),
 climate_location_id uuid not null references env_intel.climate_locations(id) on delete cascade,
 source_id uuid not null references env_intel.source_registry(id),
 ingestion_run_id uuid references env_intel.ingestion_runs(id),
 variable_code text not null, value numeric not null, unit text not null, observed_at timestamptz not null,
 period_start timestamptz, period_end timestamptz,
 method text not null check(method in ('station','satellite','reanalysis','interpolation','model','farmer_report','sensor','other')),
 quality_status text not null default 'unreviewed' check(quality_status in ('unreviewed','valid','suspect','invalid','corrected')),
 uncertainty numeric, uncertainty_unit text, source_record_key text,
 metadata jsonb not null default '{}'::jsonb, created_at timestamptz not null default now(),
 check(period_start is null or period_end is null or period_end >= period_start),
 unique(source_id,source_record_key,variable_code,observed_at)
);
create index if not exists climate_obs_location_time_idx on env_intel.climate_observations(climate_location_id,variable_code,observed_at desc);
create index if not exists climate_obs_source_idx on env_intel.climate_observations(source_id,observed_at desc);
create table if not exists env_intel.climate_forecasts (
 id uuid primary key default gen_random_uuid(),
 climate_location_id uuid not null references env_intel.climate_locations(id) on delete cascade,
 source_id uuid not null references env_intel.source_registry(id),
 ingestion_run_id uuid references env_intel.ingestion_runs(id),
 variable_code text not null, value numeric not null, unit text not null,
 issued_at timestamptz not null, valid_from timestamptz not null, valid_to timestamptz not null,
 lead_hours integer check(lead_hours is null or lead_hours >= 0),
 forecast_method text not null, ensemble_member text, uncertainty numeric, uncertainty_unit text,
 quality_status text not null default 'unreviewed' check(quality_status in ('unreviewed','valid','suspect','invalid','corrected')),
 metadata jsonb not null default '{}'::jsonb, created_at timestamptz not null default now(),
 check(valid_to >= valid_from)
);
create index if not exists climate_forecasts_lookup_idx on env_intel.climate_forecasts(climate_location_id,variable_code,valid_from,issued_at desc);
alter table env_intel.source_registry enable row level security;
alter table env_intel.ingestion_runs enable row level security;
alter table env_intel.climate_locations enable row level security;
alter table env_intel.climate_observations enable row level security;
alter table env_intel.climate_forecasts enable row level security;
revoke all on all tables in schema env_intel from public,anon,authenticated;
grant select,insert,update,delete on all tables in schema env_intel to service_role;
grant usage,select on all sequences in schema env_intel to service_role;
insert into env_intel.source_registry(source_key,source_name,publisher,source_domain,source_type,licence_name,licence_url,spatial_resolution,temporal_resolution,update_cadence,permitted_use,verification_status,metadata)
values('nasa_power_daily_v1','NASA POWER Daily API','NASA Langley Research Center POWER Project','climate','other','NASA POWER data policy; review before redistribution','https://power.larc.nasa.gov/docs/','Parameter-dependent gridded resolution; retain NASA product metadata','Daily','Near real-time with subsequent quality updates','Agricultural meteorological context; preserve source attribution and parameter metadata','reviewed','{"api":"https://power.larc.nasa.gov/api/temporal/daily/point","community":"AG","method_note":"NASA POWER parameters combine satellite observations and meteorological assimilation products; do not label all parameters as station observations.","initial_parameters":["T2M","T2M_MAX","T2M_MIN","PRECTOTCORR","RH2M","WS2M","ALLSKY_SFC_SW_DWN"]}'::jsonb)
on conflict(source_key) do update set source_name=excluded.source_name,publisher=excluded.publisher,source_domain=excluded.source_domain,source_type=excluded.source_type,licence_name=excluded.licence_name,licence_url=excluded.licence_url,spatial_resolution=excluded.spatial_resolution,temporal_resolution=excluded.temporal_resolution,update_cadence=excluded.update_cadence,permitted_use=excluded.permitted_use,verification_status=excluded.verification_status,metadata=excluded.metadata,updated_at=now();
create or replace function public.gaia_climate_register_location(p_lat double precision,p_lon double precision,p_country_code text default null,p_admin1_code text default null,p_admin2_code text default null)
returns jsonb language plpgsql security definer set search_path=pg_catalog,env_intel,public as $$
declare r env_intel.climate_locations%rowtype;
begin
 if p_lat is null or p_lon is null or p_lat < -90 or p_lat > 90 or p_lon < -180 or p_lon > 180 then raise exception 'Invalid coordinates'; end if;
 insert into env_intel.climate_locations(latitude,longitude,country_code,admin1_code,admin2_code,spatial_support,location)
 values(round(p_lat::numeric,6),round(p_lon::numeric,6),upper(p_country_code),p_admin1_code,p_admin2_code,'point',st_setsrid(st_makepoint(p_lon,p_lat),4326)::geography)
 on conflict(latitude,longitude,spatial_support) do update set country_code=coalesce(env_intel.climate_locations.country_code,excluded.country_code),admin1_code=coalesce(env_intel.climate_locations.admin1_code,excluded.admin1_code),admin2_code=coalesce(env_intel.climate_locations.admin2_code,excluded.admin2_code),updated_at=now()
 returning * into r;
 return jsonb_build_object('climate_id',r.climate_id,'location_id',r.id,'latitude',r.latitude,'longitude',r.longitude,'spatial_support',r.spatial_support);
end; $$;
create or replace function public.gaia_climate_ingest_power_batch(p_climate_location_id uuid,p_observations jsonb,p_source_version text default null)
returns jsonb language plpgsql security definer set search_path=pg_catalog,env_intel as $$
declare v_source_id uuid; v_run_id uuid; v_item jsonb; v_seen integer:=0; v_inserted integer:=0; v_updated integer:=0; v_rows integer:=0; v_key text; v_var text; v_at timestamptz;
begin
 if p_observations is null or jsonb_typeof(p_observations)<>'array' or jsonb_array_length(p_observations)>3000 then raise exception 'Observations must be an array containing at most 3000 items'; end if;
 if not exists(select 1 from env_intel.climate_locations where id=p_climate_location_id) then raise exception 'Climate location not found'; end if;
 select id into v_source_id from env_intel.source_registry where source_key='nasa_power_daily_v1';
 if v_source_id is null then raise exception 'NASA POWER source is not registered'; end if;
 insert into env_intel.ingestion_runs(source_id,domain,status,source_version,started_at,processing_version) values(v_source_id,'climate','running',p_source_version,now(),'nasa-power-ingestor-v2') returning id into v_run_id;
 for v_item in select value from jsonb_array_elements(p_observations) loop
  v_seen:=v_seen+1;
  if jsonb_typeof(v_item)<>'object' or not(v_item?'variable_code' and v_item?'value' and v_item?'unit' and v_item?'observed_at' and v_item?'source_record_key') then raise exception 'Observation missing required fields'; end if;
  v_key:=v_item->>'source_record_key'; v_var:=v_item->>'variable_code'; v_at:=(v_item->>'observed_at')::timestamptz;
  if v_key is null or v_var is null or nullif(v_item->>'unit','') is null then raise exception 'Observation identity and unit are required'; end if;
  insert into env_intel.climate_observations(climate_location_id,source_id,ingestion_run_id,variable_code,value,unit,observed_at,method,quality_status,source_record_key,metadata)
  values(p_climate_location_id,v_source_id,v_run_id,v_var,(v_item->>'value')::numeric,v_item->>'unit',v_at,'other','unreviewed',v_key,coalesce(v_item->'metadata','{}'::jsonb)||jsonb_build_object('source_product','NASA POWER Daily API'))
  on conflict(source_id,source_record_key,variable_code,observed_at) do nothing;
  get diagnostics v_rows=row_count;
  if v_rows=1 then v_inserted:=v_inserted+1; else
   update env_intel.climate_observations set value=(v_item->>'value')::numeric,unit=v_item->>'unit',ingestion_run_id=v_run_id,quality_status='unreviewed',metadata=coalesce(v_item->'metadata','{}'::jsonb)||jsonb_build_object('source_product','NASA POWER Daily API')
   where source_id=v_source_id and source_record_key=v_key and variable_code=v_var and observed_at=v_at;
   get diagnostics v_rows=row_count; if v_rows=1 then v_updated:=v_updated+1; end if;
  end if;
 end loop;
 update env_intel.ingestion_runs set status='succeeded',completed_at=now(),records_seen=v_seen,records_inserted=v_inserted,records_rejected=0,metadata=metadata||jsonb_build_object('records_updated',v_updated,'records_upserted',v_inserted+v_updated) where id=v_run_id;
 return jsonb_build_object('ingestion_run_id',v_run_id,'records_seen',v_seen,'records_inserted',v_inserted,'records_updated',v_updated,'records_upserted',v_inserted+v_updated,'status','succeeded','source_key','nasa_power_daily_v1');
exception when others then
 if v_run_id is not null then update env_intel.ingestion_runs set status='failed',completed_at=now(),error_summary=left(sqlerrm,500) where id=v_run_id; end if;
 raise;
end; $$;
revoke all on function public.gaia_climate_register_location(double precision,double precision,text,text,text) from public,anon,authenticated;
revoke all on function public.gaia_climate_ingest_power_batch(uuid,jsonb,text) from public,anon,authenticated;
grant execute on function public.gaia_climate_register_location(double precision,double precision,text,text,text) to service_role;
grant execute on function public.gaia_climate_ingest_power_batch(uuid,jsonb,text) to service_role;
commit;
