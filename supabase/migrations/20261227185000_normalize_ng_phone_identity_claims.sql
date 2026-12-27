create or replace function public.enforce_farmer_identity_cross_table_uniqueness()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  v_phone text;
  v_nin text;
  v_bvn text;
  v_email text;
begin
  v_phone := regexp_replace(coalesce(to_jsonb(new)->>'phone',''), '[^0-9]', '', 'g');
  if length(v_phone) = 11 and left(v_phone,1) = '0' then
    v_phone := '234' || substr(v_phone,2);
  end if;
  v_nin := regexp_replace(coalesce(to_jsonb(new)->>'nin',''), '[^0-9]', '', 'g');
  v_bvn := regexp_replace(coalesce(to_jsonb(new)->>'bvn',''), '[^0-9]', '', 'g');
  v_email := lower(trim(coalesce(to_jsonb(new)->>'email','')));

  if v_phone <> '' then
    perform pg_advisory_xact_lock(hashtextextended('farmer-phone:' || v_phone, 0));
    if exists (select 1 from public.user_profiles p where p.user_id <> new.user_id
      and (case when length(regexp_replace(coalesce(p.phone,''), '[^0-9]', '', 'g')) = 11
        and left(regexp_replace(coalesce(p.phone,''), '[^0-9]', '', 'g'),1) = '0'
        then '234' || substr(regexp_replace(coalesce(p.phone,''), '[^0-9]', '', 'g'),2)
        else regexp_replace(coalesce(p.phone,''), '[^0-9]', '', 'g') end) = v_phone)
      or exists (select 1 from public.farmer_registry f where f.user_id <> new.user_id
      and (case when length(regexp_replace(coalesce(f.phone,''), '[^0-9]', '', 'g')) = 11
        and left(regexp_replace(coalesce(f.phone,''), '[^0-9]', '', 'g'),1) = '0'
        then '234' || substr(regexp_replace(coalesce(f.phone,''), '[^0-9]', '', 'g'),2)
        else regexp_replace(coalesce(f.phone,''), '[^0-9]', '', 'g') end) = v_phone) then
      raise exception 'Phone number is already linked to another farmer account';
    end if;
  end if;

  if v_nin <> '' then
    perform pg_advisory_xact_lock(hashtextextended('farmer-nin:' || v_nin, 0));
    if exists (select 1 from public.user_profiles p where p.user_id <> new.user_id
      and regexp_replace(coalesce(p.nin,''), '[^0-9]', '', 'g') = v_nin)
      or exists (select 1 from public.farmer_registry f where f.user_id <> new.user_id
      and regexp_replace(coalesce(f.nin,''), '[^0-9]', '', 'g') = v_nin) then
      raise exception 'NIN is already linked to another farmer account';
    end if;
  end if;

  if v_bvn <> '' then
    perform pg_advisory_xact_lock(hashtextextended('farmer-bvn:' || v_bvn, 0));
    if exists (select 1 from public.user_profiles p where p.user_id <> new.user_id
      and regexp_replace(coalesce(p.bvn,''), '[^0-9]', '', 'g') = v_bvn)
      or exists (select 1 from public.farmer_registry f where f.user_id <> new.user_id
      and regexp_replace(coalesce(f.bvn,''), '[^0-9]', '', 'g') = v_bvn) then
      raise exception 'BVN is already linked to another farmer account';
    end if;
  end if;

  if v_email <> '' then
    perform pg_advisory_xact_lock(hashtextextended('farmer-email:' || v_email, 0));
    if exists (select 1 from public.user_profiles p where p.user_id <> new.user_id
      and lower(trim(coalesce(p.email,''))) = v_email)
      or exists (select 1 from public.farmer_registry f where f.user_id <> new.user_id
      and lower(trim(coalesce(to_jsonb(f)->>'email',''))) = v_email) then
      raise exception 'Email is already linked to another farmer account';
    end if;
  end if;
  return new;
end;
$$;