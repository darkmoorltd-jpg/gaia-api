-- Durable farm-level GLAD disturbance observation timeline.
-- "No longer reported" is only emitted for complete current snapshots and
-- alerts still inside the current query window, with identical geometry and dataset version.

create table if not exists public.forest_observation_snapshots (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null unique references public.earth_intelligence_jobs(id) on delete cascade,
  owner_id uuid not null,
  farm_id uuid not null,
  plot_id uuid,
  geometry_sha256 text not null,
  dataset text not null default 'umd_glad_dist_alerts',
  dataset_version text not null,
  query_start_date date not null,
  query_end_date date not null,
  observed_at timestamptz not null default now(),
  is_complete boolean not null,
  truncated_at_limit boolean not null default false,
  alert_count integer not null default 0,
  high_count integer not null default 0,
  nominal_count integer not null default 0,
  low_count integer not null default 0,
  unknown_count integer not null default 0,
  returned_area_ha numeric,
  compared_to_snapshot_id uuid references public.forest_observation_snapshots(id),
  comparison_status text not null default 'baseline' check (comparison_status in ('baseline','compared','comparison_unavailable')),
  created_at timestamptz not null default now(),
  constraint forest_snapshot_date_order check (query_start_date <= query_end_date)
);
create index if not exists idx_forest_snapshots_farm_observed on public.forest_observation_snapshots (farm_id, plot_id, observed_at desc);
create index if not exists idx_forest_snapshots_owner_farm on public.forest_observation_snapshots (owner_id, farm_id, observed_at desc);

create table if not exists public.forest_alert_observations (
  id uuid primary key default gen_random_uuid(),
  snapshot_id uuid not null references public.forest_observation_snapshots(id) on delete cascade,
  alert_fingerprint text not null,
  alert_date date,
  latitude double precision,
  longitude double precision,
  area_ha numeric,
  confidence text not null default 'unknown',
  intensity text,
  observation_status text not null check (observation_status in ('newly_appearing','recurring','no_longer_reported')),
  first_seen_snapshot_id uuid references public.forest_observation_snapshots(id),
  last_seen_snapshot_id uuid references public.forest_observation_snapshots(id),
  source_record jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (snapshot_id, alert_fingerprint, observation_status)
);
create index if not exists idx_forest_alert_observations_snapshot on public.forest_alert_observations (snapshot_id, observation_status);
create index if not exists idx_forest_alert_observations_fingerprint on public.forest_alert_observations (alert_fingerprint);

alter table public.forest_observation_snapshots enable row level security;
alter table public.forest_alert_observations enable row level security;
revoke all on public.forest_observation_snapshots from anon, authenticated;
revoke all on public.forest_alert_observations from anon, authenticated;
grant select, insert, update, delete on public.forest_observation_snapshots to service_role;
grant select, insert, update, delete on public.forest_alert_observations to service_role;

create or replace function public.record_forest_observation_snapshot(
  p_job_id uuid, p_geometry_sha256 text, p_dataset_version text,
  p_query_start_date date, p_query_end_date date, p_truncated boolean, p_alerts jsonb
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_job public.earth_intelligence_jobs%rowtype;
  v_previous public.forest_observation_snapshots%rowtype;
  v_snapshot_id uuid;
  v_alert jsonb;
  v_fingerprint text;
  v_alert_date date;
  v_confidence text;
  v_status text;
  v_first uuid;
  v_last uuid;
  v_alert_count integer := 0;
  v_high integer := 0;
  v_nominal integer := 0;
  v_low integer := 0;
  v_unknown integer := 0;
  v_area numeric := 0;
  v_new_count integer := 0;
  v_recurring_count integer := 0;
  v_no_longer_count integer := 0;
  v_complete boolean := not coalesce(p_truncated, false);
begin
  if p_alerts is null or jsonb_typeof(p_alerts) <> 'array' then raise exception 'p_alerts must be a JSON array'; end if;
  if p_query_start_date > p_query_end_date then raise exception 'query start date must not exceed query end date'; end if;
  if length(coalesce(p_geometry_sha256, '')) <> 64 then raise exception 'geometry SHA-256 is required'; end if;
  select * into v_job from public.earth_intelligence_jobs where id = p_job_id and engine = 'forest';
  if not found then raise exception 'forest job not found'; end if;

  perform pg_advisory_xact_lock(hashtextextended(v_job.farm_id::text || ':' || coalesce(v_job.plot_id::text, 'farm'), 0));

  select * into v_previous
  from public.forest_observation_snapshots s
  where s.farm_id = v_job.farm_id
    and s.plot_id is not distinct from v_job.plot_id
    and s.geometry_sha256 = p_geometry_sha256
    and s.dataset = 'umd_glad_dist_alerts'
    and s.dataset_version = p_dataset_version
    and s.is_complete = true
    and s.query_end_date <= p_query_end_date
  order by s.observed_at desc limit 1;

  insert into public.forest_observation_snapshots (
    job_id, owner_id, farm_id, plot_id, geometry_sha256, dataset, dataset_version,
    query_start_date, query_end_date, is_complete, truncated_at_limit,
    compared_to_snapshot_id, comparison_status
  ) values (
    p_job_id, v_job.owner_id, v_job.farm_id, v_job.plot_id, p_geometry_sha256,
    'umd_glad_dist_alerts', p_dataset_version, p_query_start_date, p_query_end_date,
    v_complete, coalesce(p_truncated, false), v_previous.id,
    case when v_previous.id is null then 'comparison_unavailable' else 'compared' end
  ) returning id into v_snapshot_id;

  for v_alert in select value from jsonb_array_elements(p_alerts)
  loop
    v_fingerprint := nullif(v_alert->>'fingerprint', '');
    if v_fingerprint is null then raise exception 'every alert requires a stable fingerprint'; end if;
    begin v_alert_date := nullif(v_alert->>'alert_date', '')::date;
    exception when others then v_alert_date := null; end;
    v_confidence := lower(coalesce(v_alert->>'confidence', 'unknown'));
    if v_confidence not in ('high','nominal','low') then v_confidence := 'unknown'; end if;
    v_first := v_snapshot_id;
    v_last := v_snapshot_id;
    v_status := 'newly_appearing';

    if v_previous.id is not null then
      select a.first_seen_snapshot_id, a.last_seen_snapshot_id into v_first, v_last
      from public.forest_alert_observations a
      where a.snapshot_id = v_previous.id and a.alert_fingerprint = v_fingerprint
        and a.observation_status in ('newly_appearing','recurring')
      order by a.created_at desc limit 1;
      if found then
        v_status := 'recurring';
        if v_first is null then v_first := v_previous.id; end if;
        v_last := v_snapshot_id;
      else
        v_first := v_snapshot_id; v_last := v_snapshot_id;
      end if;
    end if;

    insert into public.forest_alert_observations (
      snapshot_id, alert_fingerprint, alert_date, latitude, longitude, area_ha,
      confidence, intensity, observation_status, first_seen_snapshot_id,
      last_seen_snapshot_id, source_record
    ) values (
      v_snapshot_id, v_fingerprint, v_alert_date,
      nullif(v_alert->>'latitude','')::double precision,
      nullif(v_alert->>'longitude','')::double precision,
      nullif(v_alert->>'area_ha','')::numeric,
      v_confidence, nullif(v_alert->>'intensity',''), v_status, v_first, v_last,
      coalesce(v_alert->'source_record','{}'::jsonb)
    );
    v_alert_count := v_alert_count + 1;
    if v_confidence = 'high' then v_high := v_high + 1;
    elsif v_confidence = 'nominal' then v_nominal := v_nominal + 1;
    elsif v_confidence = 'low' then v_low := v_low + 1;
    else v_unknown := v_unknown + 1; end if;
    v_area := v_area + coalesce(nullif(v_alert->>'area_ha','')::numeric, 0);
    if v_status = 'recurring' then v_recurring_count := v_recurring_count + 1;
    else v_new_count := v_new_count + 1; end if;
  end loop;

  -- Absence is meaningful only when the current source inventory is complete.
  -- Ignore events that have aged out of the current rolling query window.
  if v_previous.id is not null and v_complete then
    for v_alert in
      select to_jsonb(a) as row_data
      from public.forest_alert_observations a
      where a.snapshot_id = v_previous.id
        and a.observation_status in ('newly_appearing','recurring')
        and a.alert_date is not null and a.alert_date >= p_query_start_date
        and not exists (
          select 1 from public.forest_alert_observations current_alert
          where current_alert.snapshot_id = v_snapshot_id
            and current_alert.alert_fingerprint = a.alert_fingerprint
            and current_alert.observation_status in ('newly_appearing','recurring')
        )
    loop
      insert into public.forest_alert_observations (
        snapshot_id, alert_fingerprint, alert_date, latitude, longitude, area_ha,
        confidence, intensity, observation_status, first_seen_snapshot_id,
        last_seen_snapshot_id, source_record
      ) values (
        v_snapshot_id, v_alert->>'alert_fingerprint',
        nullif(v_alert->>'alert_date','')::date,
        nullif(v_alert->>'latitude','')::double precision,
        nullif(v_alert->>'longitude','')::double precision,
        nullif(v_alert->>'area_ha','')::numeric,
        coalesce(v_alert->>'confidence','unknown'), v_alert->>'intensity',
        'no_longer_reported',
        nullif(v_alert->>'first_seen_snapshot_id','')::uuid,
        v_previous.id, coalesce(v_alert->'source_record','{}'::jsonb)
      );
      v_no_longer_count := v_no_longer_count + 1;
    end loop;
  end if;

  update public.forest_observation_snapshots
  set alert_count = v_alert_count, high_count = v_high, nominal_count = v_nominal,
      low_count = v_low, unknown_count = v_unknown, returned_area_ha = v_area,
      comparison_status = case when v_previous.id is null then 'comparison_unavailable' else 'compared' end
  where id = v_snapshot_id;

  return jsonb_build_object(
    'snapshot_id', v_snapshot_id, 'previous_snapshot_id', v_previous.id,
    'is_complete', v_complete, 'newly_appearing', v_new_count,
    'recurring', v_recurring_count, 'no_longer_reported', v_no_longer_count,
    'alert_count', v_alert_count
  );
end;
$$;

revoke all on function public.record_forest_observation_snapshot(uuid,text,text,date,date,boolean,jsonb) from public, anon, authenticated;
grant execute on function public.record_forest_observation_snapshot(uuid,text,text,date,date,boolean,jsonb) to service_role;
