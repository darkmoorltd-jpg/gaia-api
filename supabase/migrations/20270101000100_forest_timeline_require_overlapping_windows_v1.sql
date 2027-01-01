-- Do not compare snapshots whose query windows do not overlap.
do $migration$
declare
  definition text;
begin
  select pg_get_functiondef('public.record_forest_observation_snapshot(uuid,text,text,date,date,boolean,jsonb)'::regprocedure)
    into definition;
  definition := replace(
    definition,
    'and s.query_end_date <= p_query_end_date',
    'and s.query_end_date <= p_query_end_date
    and s.query_end_date >= p_query_start_date
    and s.query_start_date <= p_query_end_date'
  );
  if definition = pg_get_functiondef('public.record_forest_observation_snapshot(uuid,text,text,date,date,boolean,jsonb)'::regprocedure) then
    raise exception 'Expected previous-snapshot overlap predicate was not found';
  end if;
  execute definition;
end
$migration$;
