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
  v_nin := regexp_replace(coalesce(to_jsonb(new)->>'nin',''), '[^0-9]', '', 'g');
  v_bvn := regexp_replace(coalesce(to_jsonb(new)->>'bvn',''), '[^0-9]', '', 'g');
  v_email := lower(trim(coalesce(to_jsonb(new)->>'email','')));

  if v_phone <> '' then
    perform pg_advisory_xact_lock(hashtextextended('farmer-phone:' || v_phone, 0));
    if exists (select 1 from public.user_profiles p where p.user_id <> new.user_id
      and regexp_replace(coalesce(p.phone,''), '[^0-9]', '', 'g') = v_phone)
      or exists (select 1 from public.farmer_registry f where f.user_id <> new.user_id
      and regexp_replace(coalesce(f.phone,''), '[^0-9]', '', 'g') = v_phone) then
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

drop trigger if exists trg_user_profiles_cross_table_identity_unique on public.user_profiles;
create trigger trg_user_profiles_cross_table_identity_unique
before insert or update of phone, email, nin, bvn
on public.user_profiles
for each row execute function public.enforce_farmer_identity_cross_table_uniqueness();

drop trigger if exists trg_farmer_registry_cross_table_identity_unique on public.farmer_registry;
create trigger trg_farmer_registry_cross_table_identity_unique
before insert or update of phone, nin, bvn
on public.farmer_registry
for each row execute function public.enforce_farmer_identity_cross_table_uniqueness();