-- GAIA farmer onboarding hardening: consent evidence, BVN proof, private KYC media, farmer profile RLS.
alter table public.user_profiles
  add column if not exists bvn_verified boolean not null default false,
  add column if not exists bvn_verified_at timestamptz,
  add column if not exists bvn_verification_provider text;

alter table public.farmer_registry
  add column if not exists bvn_verified boolean not null default false,
  add column if not exists bvn_verified_at timestamptz,
  add column if not exists bvn_verification_provider text;

create table if not exists public.farmer_bvn_verification_proofs (
  id uuid primary key default gen_random_uuid(),
  bvn text not null,
  agent_id uuid not null references auth.users(id) on delete cascade,
  provider text not null,
  provider_reference text,
  verified_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '15 minutes'),
  created_at timestamptz not null default now(),
  constraint farmer_bvn_proof_digits check (bvn ~ '^[0-9]{11}$')
);
create index if not exists farmer_bvn_proofs_lookup_idx
  on public.farmer_bvn_verification_proofs (bvn, agent_id, expires_at desc);
alter table public.farmer_bvn_verification_proofs enable row level security;
revoke all on public.farmer_bvn_verification_proofs from anon, authenticated;
grant all on public.farmer_bvn_verification_proofs to service_role;

create or replace function public.enforce_verified_farmer_bvn()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare proof public.farmer_bvn_verification_proofs%rowtype;
declare v_agent uuid;
begin
  if new.role is distinct from 'farmer' then
    return new;
  end if;
  if new.bvn is null or new.bvn !~ '^[0-9]{11}$' then
    raise exception 'A valid 11-digit BVN is required for farmer registration';
  end if;
  v_agent := new.registered_by_agent_id;
  select * into proof
  from public.farmer_bvn_verification_proofs p
  where p.bvn = new.bvn
    and p.agent_id = v_agent
    and p.expires_at > now()
    and p.verified_at <= now()
  order by p.verified_at desc
  limit 1;
  if not found then
    raise exception 'BVN must be verified by the authorised provider before farmer registration';
  end if;
  new.bvn_verified := true;
  new.bvn_verified_at := proof.verified_at;
  new.bvn_verification_provider := proof.provider;
  return new;
end;
$$;

drop trigger if exists trg_require_verified_farmer_bvn on public.user_profiles;
create trigger trg_require_verified_farmer_bvn
before insert or update of bvn, role, registered_by_agent_id
on public.user_profiles
for each row execute function public.enforce_verified_farmer_bvn();

create or replace function public.enforce_farmer_registry_bvn_proof()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare proof public.farmer_bvn_verification_proofs%rowtype;
begin
  if new.bvn is null or new.bvn !~ '^[0-9]{11}$' then
    raise exception 'A valid 11-digit BVN is required for farmer registration';
  end if;
  select * into proof
  from public.farmer_bvn_verification_proofs p
  where p.bvn = new.bvn
    and p.agent_id = new.registered_by_agent
    and p.expires_at > now()
    and p.verified_at <= now()
  order by p.verified_at desc
  limit 1;
  if not found then
    raise exception 'BVN verification proof missing or expired';
  end if;
  new.bvn_verified := true;
  new.bvn_verified_at := proof.verified_at;
  new.bvn_verification_provider := proof.provider;
  return new;
end;
$$;
drop trigger if exists trg_require_farmer_registry_bvn_proof on public.farmer_registry;
create trigger trg_require_farmer_registry_bvn_proof
before insert or update of bvn, registered_by_agent
on public.farmer_registry
for each row execute function public.enforce_farmer_registry_bvn_proof();

create table if not exists public.farmer_data_consents (
  id uuid primary key default gen_random_uuid(),
  farmer_user_id uuid not null references auth.users(id) on delete cascade,
  captured_by_agent uuid not null references auth.users(id),
  status text not null default 'granted' check (status in ('granted','withdrawn','superseded')),
  privacy_notice_version text not null,
  terms_version text not null,
  method text not null check (method in ('agent_attested_in_person','electronic','assisted_readout')),
  language text not null default 'en',
  affirmative_attestation boolean not null check (affirmative_attestation = true),
  bvn_provider_disclosure_accepted boolean not null default false,
  notice_hash text not null,
  terms_hash text not null,
  statement text not null,
  captured_at timestamptz not null default now(),
  ip_address inet,
  device_metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists farmer_data_consents_farmer_time_idx
  on public.farmer_data_consents (farmer_user_id, captured_at desc);
alter table public.farmer_data_consents enable row level security;
revoke all on public.farmer_data_consents from anon, authenticated;
grant all on public.farmer_data_consents to service_role;

create or replace function public.agent_record_farmer_consent(
  p_farmer_id uuid,
  p_privacy_notice_version text,
  p_terms_version text,
  p_method text,
  p_language text,
  p_bvn_provider_disclosure_accepted boolean,
  p_notice_hash text,
  p_terms_hash text,
  p_statement text
) returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare v_id uuid;
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  if not exists (
    select 1 from public.user_profiles a
    where a.user_id = auth.uid() and a.role = 'agent'
  ) then raise exception 'Only an authorised field agent may attest assisted consent'; end if;
  if not exists (
    select 1 from public.user_profiles f
    where f.user_id = p_farmer_id
      and f.role = 'farmer'
      and f.registered_by_agent_id = auth.uid()
  ) then raise exception 'Farmer is not registered by this agent'; end if;
  if p_privacy_notice_version <> 'GAIA-PRIVACY-2026-12-27'
    or p_terms_version <> 'GAIA-TERMS-2026-12-27' then
    raise exception 'The current privacy notice and terms must be accepted';
  end if;
  if p_method not in ('agent_attested_in_person','electronic','assisted_readout') then
    raise exception 'Invalid consent method';
  end if;
  if coalesce(length(trim(p_statement)),0) < 40 then
    raise exception 'Consent statement evidence is required';
  end if;
  insert into public.farmer_data_consents (
    farmer_user_id, captured_by_agent, privacy_notice_version, terms_version,
    method, language, affirmative_attestation, bvn_provider_disclosure_accepted,
    notice_hash, terms_hash, statement
  ) values (
    p_farmer_id, auth.uid(), p_privacy_notice_version, p_terms_version,
    p_method, coalesce(nullif(p_language,''),'en'), true,
    coalesce(p_bvn_provider_disclosure_accepted,false),
    p_notice_hash, p_terms_hash, p_statement
  ) returning id into v_id;
  update public.user_profiles set ndpa_consent = true, ndpa_consent_at = now()
  where user_id = p_farmer_id;
  update public.farmer_registry set ndpa_consent = true, ndpa_consent_at = now()
  where user_id = p_farmer_id;
  return v_id;
end;
$$;
revoke all on function public.agent_record_farmer_consent(uuid,text,text,text,text,boolean,text,text,text) from public, anon;
grant execute on function public.agent_record_farmer_consent(uuid,text,text,text,text,boolean,text,text,text) to authenticated;

create or replace function public.admin_farmer_consent_audit(p_farmer_id uuid)
returns json
language plpgsql
security definer
set search_path = public
as $$
declare v_history json;
declare v_latest json;
begin
  if not public.is_admin() then raise exception 'admin only'; end if;
  select coalesce(json_agg(json_build_object(
    'id', c.id,
    'status', c.status,
    'privacy_notice_version', c.privacy_notice_version,
    'terms_version', c.terms_version,
    'consent_version', c.terms_version,
    'method', c.method,
    'timestamp', c.captured_at,
    'ip_address', c.ip_address,
    'captured_by_agent', c.captured_by_agent,
    'language', c.language,
    'bvn_provider_disclosure_accepted', c.bvn_provider_disclosure_accepted,
    'notice_hash', c.notice_hash,
    'terms_hash', c.terms_hash,
    'statement', c.statement
  ) order by c.captured_at desc), '[]'::json)
  into v_history
  from public.farmer_data_consents c
  where c.farmer_user_id = p_farmer_id;
  select to_json(c) into v_latest
  from public.farmer_data_consents c
  where c.farmer_user_id = p_farmer_id
  order by c.captured_at desc limit 1;
  return json_build_object(
    'valid', coalesce((v_latest->>'status') = 'granted'
      and v_latest->>'privacy_notice_version' = 'GAIA-PRIVACY-2026-12-27', false),
    'current_privacy_version', 'GAIA-PRIVACY-2026-12-27',
    'latest', v_latest,
    'history', v_history
  );
end;
$$;
revoke all on function public.admin_farmer_consent_audit(uuid) from public, anon;
grant execute on function public.admin_farmer_consent_audit(uuid) to authenticated;

-- Farmer profile records are not public data. Keep owner read/insert and admin read only.
alter table public.farmer_profiles enable row level security;
drop policy if exists "Users can insert own profile" on public.farmer_profiles;
drop policy if exists "Users can view own profile" on public.farmer_profiles;
create policy farmer_profiles_owner_select on public.farmer_profiles
for select to authenticated using (auth.uid() = user_id or public.is_admin());
create policy farmer_profiles_owner_insert on public.farmer_profiles
for insert to authenticated with check (auth.uid() = user_id);

-- Government ID and KYC images must not be publicly readable.
update storage.buckets set public = false where id in ('farmer-assets','verifications');
drop policy if exists public_read_assets on storage.objects;
drop policy if exists agent_upload_assets on storage.objects;
create policy farmer_assets_agent_upload on storage.objects
for insert to authenticated
with check (
  bucket_id = 'farmer-assets'
  and exists (
    select 1 from public.user_profiles a
    join public.user_profiles f on f.user_id::text = (storage.foldername(name))[1]
    where a.user_id = auth.uid()
      and a.role = 'agent'
      and f.role = 'farmer'
      and f.registered_by_agent_id = auth.uid()
  )
);
create policy farmer_assets_private_read on storage.objects
for select to authenticated
using (
  bucket_id = 'farmer-assets'
  and (
    (storage.foldername(name))[1] = auth.uid()::text
    or public.is_admin()
    or exists (
      select 1 from public.user_profiles f
      where f.user_id::text = (storage.foldername(name))[1]
        and f.registered_by_agent_id = auth.uid()
    )
  )
);

-- Remove the legacy public-read and broad-upload policies for the private KYC bucket only.
drop policy if exists "verify reads" on storage.objects;
drop policy if exists "verify uploads" on storage.objects;
drop policy if exists "public read files" on storage.objects;
drop policy if exists "auth upload verification" on storage.objects;
create policy public_read_non_kyc_media on storage.objects
for select to public
using (bucket_id in ('listing-images','chat-media','support_attachments'));
create policy authenticated_upload_non_kyc_media on storage.objects
for insert to authenticated
with check (bucket_id in ('listing-images','chat-media','support_attachments'));
