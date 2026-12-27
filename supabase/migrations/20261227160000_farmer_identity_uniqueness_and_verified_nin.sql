-- Enforce one farmer identity per person across the agent registration data stores.
-- Existing duplicate audit on 2026-12-27 returned zero duplicate groups for
-- phone/email/NIN/BVN in the inspected profile and registry tables.

create unique index if not exists user_profiles_phone_unique_norm
  on public.user_profiles (
    (case
      when regexp_replace(coalesce(phone,''), '[^0-9]', '', 'g') like '0%' then '234' || substr(regexp_replace(phone, '[^0-9]', '', 'g'), 2)
      else regexp_replace(coalesce(phone,''), '[^0-9]', '', 'g')
    end)
  )
  where nullif(regexp_replace(coalesce(phone,''), '[^0-9]', '', 'g'), '') is not null;

create unique index if not exists user_profiles_email_unique_norm
  on public.user_profiles (lower(btrim(email)))
  where nullif(btrim(email), '') is not null;

create unique index if not exists user_profiles_nin_unique_norm
  on public.user_profiles (regexp_replace(nin, '[^0-9]', '', 'g'))
  where nullif(regexp_replace(coalesce(nin,''), '[^0-9]', '', 'g'), '') is not null;

create unique index if not exists user_profiles_bvn_unique_norm
  on public.user_profiles (regexp_replace(bvn, '[^0-9]', '', 'g'))
  where nullif(regexp_replace(coalesce(bvn,''), '[^0-9]', '', 'g'), '') is not null;

create unique index if not exists farmer_registry_phone_unique_norm
  on public.farmer_registry (
    (case
      when regexp_replace(coalesce(phone,''), '[^0-9]', '', 'g') like '0%' then '234' || substr(regexp_replace(phone, '[^0-9]', '', 'g'), 2)
      else regexp_replace(coalesce(phone,''), '[^0-9]', '', 'g')
    end)
  )
  where nullif(regexp_replace(coalesce(phone,''), '[^0-9]', '', 'g'), '') is not null;

create unique index if not exists farmer_registry_nin_unique_norm
  on public.farmer_registry (regexp_replace(nin, '[^0-9]', '', 'g'))
  where nullif(regexp_replace(coalesce(nin,''), '[^0-9]', '', 'g'), '') is not null;

create unique index if not exists farmer_registry_bvn_unique_norm
  on public.farmer_registry (regexp_replace(bvn, '[^0-9]', '', 'g'))
  where nullif(regexp_replace(coalesce(bvn,''), '[^0-9]', '', 'g'), '') is not null;

create or replace function public.enforce_verified_farmer_nin()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  if new.nin is null or length(regexp_replace(new.nin, '[^0-9]', '', 'g')) <> 11 then
    raise exception 'A valid 11-digit NIN is required before farmer registration'
      using errcode = '23514';
  end if;
  if new.nin_verified is distinct from true then
    raise exception 'NIN verification is mandatory before farmer registration'
      using errcode = '23514';
  end if;
  return new;
end;
$$;

drop trigger if exists trg_enforce_verified_farmer_nin on public.farmer_registry;
create trigger trg_enforce_verified_farmer_nin
before insert or update of nin, nin_verified on public.farmer_registry
for each row execute function public.enforce_verified_farmer_nin();

comment on index public.user_profiles_phone_unique_norm is 'One normalized phone number per user profile.';
comment on index public.user_profiles_email_unique_norm is 'One normalized email per user profile.';
comment on index public.user_profiles_nin_unique_norm is 'One NIN per user profile.';
comment on index public.user_profiles_bvn_unique_norm is 'One BVN per user profile.';
