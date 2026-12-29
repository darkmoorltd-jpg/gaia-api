-- Atomic, idempotent wallet deposit settlement for initiated deposits and DVA credits.
create unique index if not exists wallet_deposit_provider_ref_uidx
  on public.wallet_transactions(provider_ref)
  where type = 'deposit' and provider_ref is not null and provider_ref <> '';

create or replace function public.wallet_deposit_settle(
  p_user_id uuid, p_reference text, p_amount numeric, p_provider_ref text, p_currency text
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare v_tx public.wallet_transactions%rowtype; v_balance numeric;
begin
  if p_user_id is null or p_reference is null or p_provider_ref is null
     or p_amount is null or p_amount <= 0 or upper(coalesce(p_currency,'')) <> 'NGN' then
    raise exception 'INVALID_DEPOSIT_SETTLEMENT';
  end if;
  select * into v_tx from public.wallet_transactions
   where reference = p_reference and type = 'deposit' for update;
  if not found then raise exception 'DEPOSIT_INTENT_NOT_FOUND'; end if;
  if v_tx.user_id <> p_user_id then raise exception 'DEPOSIT_OWNER_MISMATCH'; end if;
  if v_tx.amount <> p_amount then raise exception 'DEPOSIT_AMOUNT_MISMATCH'; end if;
  if v_tx.status = 'success' then
    if v_tx.provider_ref = p_provider_ref then
      select balance into v_balance from public.farmer_wallets where user_id=p_user_id;
      return jsonb_build_object('ok',true,'already_settled',true,'balance',coalesce(v_balance,0));
    end if;
    raise exception 'DEPOSIT_ALREADY_SETTLED';
  end if;
  if v_tx.status <> 'pending' then raise exception 'DEPOSIT_NOT_PENDING'; end if;
  if exists(select 1 from public.wallet_transactions where type='deposit' and provider_ref=p_provider_ref and reference<>p_reference) then
    raise exception 'PROVIDER_TRANSACTION_ALREADY_USED';
  end if;
  v_balance := public.wallet_credit(p_user_id,p_amount);
  update public.wallet_transactions set status='success', direction='in',
    balance_after=v_balance, provider_ref=p_provider_ref, updated_at=now() where id=v_tx.id;
  return jsonb_build_object('ok',true,'already_settled',false,'balance',v_balance);
end;
$$;

create or replace function public.wallet_dva_deposit_settle(
  p_user_id uuid, p_provider_reference text, p_provider_transaction_id text,
  p_amount numeric, p_currency text, p_metadata jsonb default '{}'::jsonb
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare v_balance numeric; v_ref text;
begin
  if p_user_id is null or coalesce(p_provider_reference,'')='' or coalesce(p_provider_transaction_id,'')=''
     or p_amount is null or p_amount <= 0 or upper(coalesce(p_currency,'')) <> 'NGN' then
    raise exception 'INVALID_DVA_SETTLEMENT';
  end if;
  v_ref := 'GAIA_DVA_' || p_provider_transaction_id;
  insert into public.wallet_transactions(user_id,type,direction,amount,status,reference,provider_ref,meta,created_at,updated_at)
  values(p_user_id,'deposit','in',p_amount,'pending',v_ref,p_provider_transaction_id,
    coalesce(p_metadata,'{}'::jsonb) || jsonb_build_object('source','dva','paystack_reference',p_provider_reference),now(),now())
  on conflict (reference) do nothing;
  if not found then
    select balance into v_balance from public.farmer_wallets where user_id=p_user_id;
    if exists(select 1 from public.wallet_transactions where reference=v_ref and user_id=p_user_id and status='success' and provider_ref=p_provider_transaction_id) then
      return jsonb_build_object('ok',true,'already_settled',true,'balance',coalesce(v_balance,0));
    end if;
    raise exception 'DVA_REFERENCE_CONFLICT';
  end if;
  v_balance := public.wallet_credit(p_user_id,p_amount);
  update public.wallet_transactions set status='success',balance_after=v_balance,updated_at=now()
   where reference=v_ref and user_id=p_user_id;
  return jsonb_build_object('ok',true,'already_settled',false,'balance',v_balance);
end;
$$;

revoke all on function public.wallet_deposit_settle(uuid,text,numeric,text,text) from public,anon,authenticated;
revoke all on function public.wallet_dva_deposit_settle(uuid,text,text,numeric,text,jsonb) from public,anon,authenticated;
grant execute on function public.wallet_deposit_settle(uuid,text,numeric,text,text) to service_role;
grant execute on function public.wallet_dva_deposit_settle(uuid,text,text,numeric,text,jsonb) to service_role;