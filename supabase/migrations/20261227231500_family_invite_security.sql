-- Dr. Vinc family invite hardening: short-lived, single-use codes and per-sponsor throttling.
begin;

alter table public.client_health_profiles
  add column if not exists family_code_expires_at timestamptz;

create table if not exists public.family_link_attempts (
  id bigint generated always as identity primary key,
  user_id uuid not null,
  attempted_at timestamptz not null default now(),
  succeeded boolean not null default false
);
create index if not exists family_link_attempts_user_time_idx
  on public.family_link_attempts(user_id, attempted_at desc);
alter table public.family_link_attempts enable row level security;
revoke all on public.family_link_attempts from public, anon, authenticated;
grant all on public.family_link_attempts to service_role;

create or replace function public.generate_family_code()
returns text language plpgsql security definer
set search_path=public,extensions,pg_temp
as $function$
declare
  v_uid uuid := auth.uid();
  v_bytes bytea;
  v_code text;
  v_attempt integer := 0;
begin
  if v_uid is null then raise exception 'Authentication required' using errcode='28000'; end if;
  loop
    v_attempt := v_attempt + 1;
    v_bytes := extensions.gen_random_bytes(3);
    v_code := lpad((100000 + (
      get_byte(v_bytes,0)::bigint * 65536 +
      get_byte(v_bytes,1)::bigint * 256 +
      get_byte(v_bytes,2)::bigint
    ) % 900000)::text, 6, '0');
    begin
      update public.client_health_profiles
        set family_code=v_code, family_code_expires_at=now()+interval '10 minutes'
        where user_id=v_uid;
      if found then return v_code; end if;
    exception when unique_violation then
      null;
    end;
    if v_attempt >= 10 then raise exception 'Could not generate a family code'; end if;
  end loop;
end;
$function$;

drop function if exists public.link_family_member(text);
create function public.link_family_member(p_code text)
returns json language plpgsql security definer
set search_path=public,extensions,pg_temp
as $function$
declare
  v_sponsor uuid := auth.uid();
  v_patient uuid;
  v_attempts integer;
  v_attempt_id bigint;
begin
  if v_sponsor is null then raise exception 'Authentication required' using errcode='28000'; end if;
  perform pg_advisory_xact_lock(hashtextextended(v_sponsor::text, 0));
  delete from public.family_link_attempts
    where user_id=v_sponsor and attempted_at<now()-interval '30 days';
  select count(*) into v_attempts from public.family_link_attempts
    where user_id=v_sponsor and attempted_at>now()-interval '15 minutes';
  if v_attempts>=5 then
    return json_build_object('success',false,'code','RATE_LIMITED',
      'message','Too many attempts. Try again in 15 minutes.');
  end if;
  insert into public.family_link_attempts(user_id,succeeded)
    values(v_sponsor,false) returning id into v_attempt_id;
  if p_code is null or trim(p_code)!~'^[0-9]{6}$' then
    return json_build_object('success',false,'code','INVALID_CODE','message','Invalid or expired family code.');
  end if;
  select user_id into v_patient from public.client_health_profiles
    where family_code=trim(p_code) and family_code_expires_at>now()
    for update;
  if v_patient is null or v_patient=v_sponsor then
    return json_build_object('success',false,'code','INVALID_CODE','message','Invalid or expired family code.');
  end if;
  if exists(select 1 from public.family_links
    where sponsor_id=v_sponsor and patient_id=v_patient
      and status in ('pending','active') and revoked_at is null) then
    return json_build_object('success',false,'code','ALREADY_LINKED',
      'message','A family request or active link already exists.');
  end if;
  update public.client_health_profiles set family_code=null,family_code_expires_at=null
    where user_id=v_patient and family_code=trim(p_code) and family_code_expires_at>now();
  if not found then
    return json_build_object('success',false,'code','INVALID_CODE','message','Invalid or expired family code.');
  end if;
  insert into public.family_links(sponsor_id,patient_id,status)
    values(v_sponsor,v_patient,'pending')
    on conflict(sponsor_id,patient_id) do update
      set status='pending',approved_at=null,revoked_at=null;
  update public.family_link_attempts set succeeded=true where id=v_attempt_id;
  return json_build_object('success',true,'status','pending',
    'message','Request sent. The patient must approve access.');
end;
$function$;

revoke all on function public.generate_family_code() from public,anon;
grant execute on function public.generate_family_code() to authenticated;
revoke all on function public.link_family_member(text) from public,anon;
grant execute on function public.link_family_member(text) to authenticated;

commit;
