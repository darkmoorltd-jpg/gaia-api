create table if not exists public.crop_climate_profiles (
  profile_id uuid primary key default gen_random_uuid(),
  crop_key text not null,
  region_code text not null,
  profile_version text not null,
  review_status text not null default 'draft'
    check (review_status in ('draft','in_review','approved','rejected','superseded')),
  growth_stages jsonb not null default '{}'::jsonb,
  sources jsonb not null default '[]'::jsonb,
  reviewed_by uuid,
  reviewed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint crop_climate_profile_approval_guard check (
    review_status <> 'approved' or
    (reviewed_by is not null and reviewed_at is not null and jsonb_typeof(sources)='array' and jsonb_array_length(sources)>0)
  ),
  unique(crop_key, region_code, profile_version)
);
create index if not exists crop_climate_profiles_lookup_idx
  on public.crop_climate_profiles(crop_key, region_code, review_status);
alter table public.crop_climate_profiles enable row level security;
revoke all on public.crop_climate_profiles from public, anon, authenticated;
grant select, insert, update, delete on public.crop_climate_profiles to service_role;
