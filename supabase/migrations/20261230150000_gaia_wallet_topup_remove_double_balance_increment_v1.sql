-- Fix double-credit defect: ledger_post already updates both escrow balances.
-- Keep wallet_topup service-role-only and validate the server-side inputs.
create or replace function public.wallet_topup(
  p_owner_type text,
  p_owner_id uuid,
  p_amount numeric,
  p_paystack_ref text
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_to uuid;
  v_external uuid;
  v_tx uuid;
begin
  if p_amount is null or p_amount <= 0 or p_amount > 100000000 then
    raise exception 'INVALID_TOPUP_AMOUNT';
  end if;

  if p_paystack_ref is null or length(btrim(p_paystack_ref)) < 8 then
    raise exception 'INVALID_TOPUP_REFERENCE';
  end if;

  if p_owner_type not in ('farmer', 'agent', 'business') or p_owner_id is null then
    raise exception 'INVALID_TOPUP_OWNER';
  end if;

  v_to := public.ensure_escrow_account(p_owner_type, p_owner_id);
  v_external := public.ensure_escrow_account('external', null);

  -- ledger_post is the sole balance mutator. It updates both account
  -- balances and writes the double-entry ledger rows atomically.
  v_tx := public.ledger_post(
    v_to,
    v_external,
    p_amount,
    'paystack_topup',
    null,
    'Topup ' || btrim(p_paystack_ref)
  );

  insert into public.event_queue (event_type, aggregate_type, aggregate_id, payload)
  values (
    'wallet.topup',
    p_owner_type,
    p_owner_id,
    jsonb_build_object('amount', p_amount, 'ref', btrim(p_paystack_ref), 'ledger_transaction_id', v_tx)
  );

  return v_tx;
end;
$function$;

revoke all on function public.wallet_topup(text, uuid, numeric, text) from public, anon, authenticated;
grant execute on function public.wallet_topup(text, uuid, numeric, text) to service_role;