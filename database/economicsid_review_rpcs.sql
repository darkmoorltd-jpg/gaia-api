-- Atomic reviewer approval functions for EconomicsID.
-- API performs reviewer allowlist checks before calling these service_role-only RPCs.

create or replace function public.economicsid_verify_market_price(
  p_observation_id uuid,
  p_reviewer_id uuid
) returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_row public.economicsid_market_prices%rowtype;
begin
  select * into v_row
  from public.economicsid_market_prices
  where id = p_observation_id
  for update;

  if not found then
    return jsonb_build_object('ok', false, 'code', 'not_found');
  end if;
  if v_row.verification_status <> 'pending' then
    return jsonb_build_object('ok', false, 'code', 'not_pending');
  end if;

  update public.economicsid_market_prices
  set verification_status = 'verified', verified_by = p_reviewer_id, verified_at = now()
  where id = p_observation_id
  returning * into v_row;

  insert into public.economicsid_audit_log (
    actor_user_id, entity_type, entity_id, action, before_state, after_state, reason
  ) values (
    p_reviewer_id, 'market_price', p_observation_id, 'verified',
    jsonb_build_object('verification_status', 'pending'),
    jsonb_build_object('verification_status', 'verified'),
    'Verified through EconomicsID reviewer workflow'
  );

  return jsonb_build_object('ok', true, 'data', to_jsonb(v_row));
end;
$$;

create or replace function public.economicsid_verify_cost_benchmark(
  p_benchmark_id uuid,
  p_reviewer_id uuid
) returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_row public.economicsid_cost_benchmarks%rowtype;
begin
  select * into v_row
  from public.economicsid_cost_benchmarks
  where id = p_benchmark_id
  for update;

  if not found then
    return jsonb_build_object('ok', false, 'code', 'not_found');
  end if;
  if v_row.verification_status <> 'pending' then
    return jsonb_build_object('ok', false, 'code', 'not_pending');
  end if;

  update public.economicsid_cost_benchmarks
  set verification_status = 'verified', verified_by = p_reviewer_id, verified_at = now()
  where id = p_benchmark_id
  returning * into v_row;

  insert into public.economicsid_audit_log (
    actor_user_id, entity_type, entity_id, action, before_state, after_state, reason
  ) values (
    p_reviewer_id, 'cost_benchmark', p_benchmark_id, 'verified',
    jsonb_build_object('verification_status', 'pending'),
    jsonb_build_object('verification_status', 'verified'),
    'Verified through EconomicsID reviewer workflow'
  );

  return jsonb_build_object('ok', true, 'data', to_jsonb(v_row));
end;
$$;

revoke all on function public.economicsid_verify_market_price(uuid, uuid) from public, anon, authenticated;
revoke all on function public.economicsid_verify_cost_benchmark(uuid, uuid) from public, anon, authenticated;
grant execute on function public.economicsid_verify_market_price(uuid, uuid) to service_role;
grant execute on function public.economicsid_verify_cost_benchmark(uuid, uuid) to service_role;
