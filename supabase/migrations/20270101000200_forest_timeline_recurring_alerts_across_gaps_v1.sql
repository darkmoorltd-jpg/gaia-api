-- Classify an alert as recurring when it has appeared in any prior complete
-- comparable snapshot, even if one or more intervening snapshots omitted it.
do $migration$
declare
  definition text;
  old_block text;
  new_block text;
begin
  select pg_get_functiondef('public.record_forest_observation_snapshot(uuid,text,text,date,date,boolean,jsonb)'::regprocedure) into definition;
  old_block := $old$
      select a.first_seen_snapshot_id, a.last_seen_snapshot_id
      into v_first, v_last
      from public.forest_alert_observations a
      where a.snapshot_id = v_previous.id
        and a.alert_fingerprint = v_fingerprint
        and a.observation_status in ('newly_appearing','recurring')
      order by a.created_at desc limit 1;

      if found then
$old$;
  new_block := $new$
      select a.first_seen_snapshot_id into v_first
      from public.forest_alert_observations a
      join public.forest_observation_snapshots s on s.id = a.snapshot_id
      where s.farm_id = v_job.farm_id
        and s.plot_id is not distinct from v_job.plot_id
        and s.geometry_sha256 = p_geometry_sha256
        and s.dataset = 'umd_glad_dist_alerts'
        and s.dataset_version = p_dataset_version
        and s.is_complete = true
        and s.observed_at <= v_previous.observed_at
        and a.alert_fingerprint = v_fingerprint
        and a.observation_status in ('newly_appearing','recurring')
      order by s.observed_at asc limit 1;

      if found then
        select a.last_seen_snapshot_id into v_last
        from public.forest_alert_observations a
        join public.forest_observation_snapshots s on s.id = a.snapshot_id
        where s.farm_id = v_job.farm_id
          and s.plot_id is not distinct from v_job.plot_id
          and s.geometry_sha256 = p_geometry_sha256
          and s.dataset = 'umd_glad_dist_alerts'
          and s.dataset_version = p_dataset_version
          and s.is_complete = true
          and s.observed_at <= v_previous.observed_at
          and a.alert_fingerprint = v_fingerprint
          and a.observation_status in ('newly_appearing','recurring')
        order by s.observed_at desc limit 1;
$new$;
  if position(old_block in definition) = 0 then raise exception 'Expected fingerprint lookup was not found'; end if;
  execute replace(definition, old_block, new_block);
end
$migration$;
