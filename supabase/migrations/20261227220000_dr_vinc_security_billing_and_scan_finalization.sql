-- Dr. Vinc security, billing and scan-finalization hardening.
-- Applied to production on 2026-12-27; kept here as the reproducible migration.
begin;

-- Patient-owned clinical records and server-controlled entitlements.
alter table public.care_subscriptions enable row level security;
drop policy if exists own_care_sub on public.care_subscriptions;
drop policy if exists own_care_sub_select on public.care_subscriptions;
create policy own_care_sub_select on public.care_subscriptions
  for select to authenticated using ((select auth.uid()) = user_id);
revoke all on public.care_subscriptions from anon, authenticated;
grant select on public.care_subscriptions to authenticated;
grant all on public.care_subscriptions to service_role;

alter table public.meal_scans enable row level security;
drop policy if exists meal_scans_owner_select on public.meal_scans;
drop policy if exists meal_scans_owner_insert on public.meal_scans;
drop policy if exists meal_scans_owner_delete on public.meal_scans;
create policy meal_scans_owner_select on public.meal_scans
  for select to authenticated using ((select auth.uid()) = user_id);
create policy meal_scans_owner_insert on public.meal_scans
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy meal_scans_owner_delete on public.meal_scans
  for delete to authenticated using ((select auth.uid()) = user_id);
revoke all on public.meal_scans from anon, authenticated;
grant select, insert, delete on public.meal_scans to authenticated;
grant all on public.meal_scans to service_role;

alter table public.client_health_profiles enable row level security;
drop policy if exists own_health_profile on public.client_health_profiles;
create policy own_health_profile on public.client_health_profiles
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
revoke all on public.client_health_profiles from anon;
grant select, insert, update, delete on public.client_health_profiles to authenticated;
grant all on public.client_health_profiles to service_role;

alter table public.daily_checkins enable row level security;
drop policy if exists own_checkins on public.daily_checkins;
create policy own_checkins on public.daily_checkins
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
revoke all on public.daily_checkins from anon;
grant select, insert, update, delete on public.daily_checkins to authenticated;
grant all on public.daily_checkins to service_role;

-- Family links are pending until the patient explicitly approves them.
alter table public.family_links
  add column if not exists status text not null default 'pending',
  add column if not exists approved_at timestamptz,
  add column if not exists revoked_at timestamptz;
alter table public.family_links drop constraint if exists family_links_status_check;
alter table public.family_links add constraint family_links_status_check
  check (status in ('pending','active','revoked'));
drop policy if exists family_links_view on public.family_links;
drop policy if exists family_links_select_participant on public.family_links;
create policy family_links_select_participant on public.family_links
  for select to authenticated
  using ((select auth.uid()) = sponsor_id or (select auth.uid()) = patient_id);

-- Family sponsors may read clinical chat only while patient consent is active.
drop policy if exists "Sponsors can view patient chats" on public.clinical_chats;
drop policy if exists "Active approved sponsors can view patient chats" on public.clinical_chats;
create policy "Active approved sponsors can view patient chats" on public.clinical_chats
  for select to authenticated
  using (exists (select 1 from public.family_links fl
    where fl.sponsor_id=(select auth.uid()) and fl.patient_id=clinical_chats.user_id
      and fl.status='active' and fl.revoked_at is null));
revoke all on public.family_links from anon, authenticated;
grant select on public.family_links to authenticated;
grant all on public.family_links to service_role;

create or replace function public.get_family_data(p_patient_id uuid)
returns json language plpgsql security definer
set search_path=public,pg_temp
as $function$
declare v_caller uuid := auth.uid();
begin
  if v_caller is null then raise exception 'Authentication required' using errcode='28000'; end if;
  if p_patient_id is null then raise exception 'Patient is required'; end if;
  if v_caller <> p_patient_id and not exists (
    select 1 from public.family_links fl
    where fl.patient_id=p_patient_id and fl.sponsor_id=v_caller
      and fl.status='active' and fl.revoked_at is null
  ) then
    raise exception 'No active patient-approved family relationship' using errcode='42501';
  end if;
  return json_build_object(
    'vitals', coalesce((select json_agg(row_to_json(d)) from
      (select id,user_id,date,systolic_bp,diastolic_bp,blood_sugar_mgdl,weight_kg,water_intake_liters,created_at
       from public.daily_checkins where user_id=p_patient_id order by created_at desc limit 10) d), '[]'::json),
    'scans', coalesce((select json_agg(row_to_json(m)) from
      (select id,user_id,condition,analysis,created_at from public.meal_scans
       where user_id=p_patient_id order by created_at desc limit 10) m), '[]'::json)
  );
end;
$function$;

create or replace function public.link_family_member(p_code text)
returns void language plpgsql security definer
set search_path=public,pg_temp
as $function$
declare v_patient_id uuid;
begin
  if auth.uid() is null then raise exception 'Authentication required' using errcode='28000'; end if;
  if p_code is null or length(trim(p_code)) < 6 then raise exception 'Invalid code'; end if;
  select user_id into v_patient_id from public.client_health_profiles
   where family_code=trim(p_code) limit 1;
  if v_patient_id is null then raise exception 'Invalid code'; end if;
  if v_patient_id=auth.uid() then raise exception 'Cannot link yourself'; end if;
  insert into public.family_links(sponsor_id,patient_id,status)
   values(auth.uid(),v_patient_id,'pending')
   on conflict(sponsor_id,patient_id) do update
    set status='pending',approved_at=null,revoked_at=null;
end;
$function$;

create or replace function public.approve_family_link(p_sponsor_id uuid)
returns void language plpgsql security definer
set search_path=public,pg_temp
as $function$
begin
  if auth.uid() is null then raise exception 'Authentication required' using errcode='28000'; end if;
  update public.family_links set status='active',approved_at=now(),revoked_at=null
   where sponsor_id=p_sponsor_id and patient_id=auth.uid() and status='pending';
  if not found then raise exception 'Pending family request not found'; end if;
end;
$function$;

create or replace function public.revoke_family_link(p_sponsor_id uuid)
returns void language plpgsql security definer
set search_path=public,pg_temp
as $function$
begin
  if auth.uid() is null then raise exception 'Authentication required' using errcode='28000'; end if;
  update public.family_links set status='revoked',revoked_at=now()
   where sponsor_id=p_sponsor_id and patient_id=auth.uid();
  if not found then raise exception 'Family link not found'; end if;
end;
$function$;

revoke all on function public.get_family_data(uuid) from public,anon;
revoke all on function public.link_family_member(text) from public,anon;
revoke all on function public.approve_family_link(uuid) from public,anon;
revoke all on function public.revoke_family_link(uuid) from public,anon;
grant execute on function public.get_family_data(uuid) to authenticated,service_role;
grant execute on function public.link_family_member(text) to authenticated,service_role;
grant execute on function public.approve_family_link(uuid) to authenticated,service_role;
grant execute on function public.revoke_family_link(uuid) to authenticated,service_role;

-- Remove ambiguous monthly-only overload. Two-argument signature defaults to monthly.
drop function if exists public.purchase_care_plan_with_wallet(text);
create or replace function public.purchase_care_plan_with_wallet(p_plan_id text,p_is_yearly boolean default false)
returns json language plpgsql security definer
set search_path=public,pg_temp
as $function$
declare
  v_user_id uuid := auth.uid(); v_price numeric; v_balance numeric;
  v_next_date date; v_max_scans integer; v_days integer;
  v_plan_name text; v_new_balance numeric; v_reference text;
begin
  if v_user_id is null then raise exception 'Authentication required' using errcode='28000'; end if;
  if p_plan_id is null or length(trim(p_plan_id))=0 then raise exception 'A valid care plan is required'; end if;
  select name,case when p_is_yearly then yearly_price_ngn else price_ngn end,scan_credits
   into v_plan_name,v_price,v_max_scans from public.care_plans where id=p_plan_id;
  if not found or v_price is null or v_price<=0 then raise exception 'Care plan or billing price is unavailable'; end if;
  if v_max_scans is null or v_max_scans<0 then raise exception 'Care plan scan allowance is invalid'; end if;
  select balance into v_balance from public.farmer_wallets where user_id=v_user_id for update;
  if not found or v_balance is null or v_balance<v_price then raise exception 'INSUFFICIENT_FUNDS'; end if;
  v_new_balance:=v_balance-v_price;
  v_days:=case when p_is_yearly then 365 else 30 end;
  v_next_date:=current_date+v_days;
  v_reference:='CARE-'||replace(gen_random_uuid()::text,'-','');
  update public.farmer_wallets set balance=v_new_balance,updated_at=now() where user_id=v_user_id;
  insert into public.care_subscriptions(user_id,plan,price_ngn,next_billing_date,status,scan_credits,last_reset_at,payment_reference)
   values(v_user_id,p_plan_id,v_price,v_next_date,'active',v_max_scans,current_date,v_reference)
   on conflict(user_id) do update set plan=excluded.plan,price_ngn=excluded.price_ngn,
    next_billing_date=excluded.next_billing_date,status='active',scan_credits=excluded.scan_credits,
    last_reset_at=current_date,payment_reference=excluded.payment_reference;
  insert into public.wallet_transactions(user_id,type,amount,status,reference,description,direction,balance_after,meta,updated_at)
   values(v_user_id,'care_subscription',v_price,'success',v_reference,
    'Dr. Vinc care plan: '||coalesce(v_plan_name,p_plan_id),'debit',v_new_balance,
    jsonb_build_object('plan_id',p_plan_id,'billing_cycle',case when p_is_yearly then 'yearly' else 'monthly' end,'term_days',v_days),now());
  return json_build_object('success',true,'new_balance',v_new_balance,
   'billing_cycle',case when p_is_yearly then 'yearly' else 'monthly' end,
   'next_billing_date',v_next_date,'reference',v_reference);
end;
$function$;
revoke all on function public.purchase_care_plan_with_wallet(text,boolean) from public,anon;
grant execute on function public.purchase_care_plan_with_wallet(text,boolean) to authenticated,service_role;

-- Server-only finalization makes credit deduction and scan insertion atomic.
create or replace function public.finalize_dr_vinc_meal_scan(p_user_id uuid,p_condition text,p_analysis text)
returns json language plpgsql security definer
set search_path=public,pg_temp
as $function$
declare v_remaining integer;
begin
  if (auth.jwt() ->> 'role') <> 'service_role' then raise exception 'Service role required' using errcode='42501'; end if;
  if p_user_id is null or coalesce(length(trim(p_analysis)),0)=0 then raise exception 'Invalid meal scan payload'; end if;
  update public.care_subscriptions set scan_credits=scan_credits-1
   where user_id=p_user_id and status='active' and scan_credits>0
   returning scan_credits into v_remaining;
  if not found then raise exception 'No active subscription or scans remaining'; end if;
  insert into public.meal_scans(user_id,condition,analysis)
   values(p_user_id,left(coalesce(p_condition,'Not specified'),200),left(p_analysis,20000));
  return json_build_object('success',true,'remaining_scans',v_remaining);
end;
$function$;
revoke all on function public.finalize_dr_vinc_meal_scan(uuid,text,text) from public,anon,authenticated;
grant execute on function public.finalize_dr_vinc_meal_scan(uuid,text,text) to service_role;

revoke all on function public.consume_scan_credit() from public,anon;
grant execute on function public.consume_scan_credit() to authenticated,service_role;

commit;
