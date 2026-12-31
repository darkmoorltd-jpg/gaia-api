begin;

create table if not exists public.gaia_diagnostic_cases (
  id uuid primary key default gen_random_uuid(),
  owner_user_id uuid not null references auth.users(id) on delete cascade,
  crop_key text not null check (length(crop_key) between 2 and 80),
  growth_stage text,
  region_code text,
  status text not null default 'open'
    check (status in ('open','analyzing','needs_more_evidence','abstained','completed','failed')),
  analysis_version text,
  analysis jsonb,
  analysis_error text,
  image_count integer not null default 0 check (image_count >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  analyzed_at timestamptz,
  unique (id, owner_user_id)
);

create index if not exists gaia_diagnostic_cases_owner_created_idx
  on public.gaia_diagnostic_cases(owner_user_id, created_at desc);

create table if not exists public.gaia_diagnostic_case_images (
  id uuid primary key default gen_random_uuid(),
  case_id uuid not null references public.gaia_diagnostic_cases(id) on delete cascade,
  owner_user_id uuid not null references auth.users(id) on delete cascade,
  view_tag text not null check (view_tag in (
    'ear_husk_intact','ear_husk_opened','ear_kernel_closeup','ear_base','ear_tip',
    'tassel_full','tassel_closeup','upper_blade','underside_shade','whole_plant',
    'lower_stalk_external','stalk_split','root_crown','root_washed'
  )),
  organ text not null check (organ in ('ear','tassel','leaf','whole_plant','stalk','root')),
  bucket_id text not null default 'gaia-diagnostic-evidence'
    check (bucket_id = 'gaia-diagnostic-evidence'),
  object_path text not null unique,
  mime_type text not null check (mime_type in ('image/jpeg','image/png','image/webp')),
  byte_size bigint not null check (byte_size > 0 and byte_size <= 15728640),
  sha256_hex text not null check (sha256_hex ~ '^[0-9a-f]{64}$'),
  width integer not null check (width > 0),
  height integer not null check (height > 0),
  quality jsonb not null,
  created_at timestamptz not null default now(),
  unique(case_id, sha256_hex),
  unique(case_id, id),
  foreign key (case_id, owner_user_id)
    references public.gaia_diagnostic_cases(id, owner_user_id) on delete cascade
);

create index if not exists gaia_diagnostic_case_images_case_view_idx
  on public.gaia_diagnostic_case_images(case_id, view_tag, created_at);

alter table public.gaia_diagnostic_cases enable row level security;
alter table public.gaia_diagnostic_case_images enable row level security;

revoke all on public.gaia_diagnostic_cases from anon, authenticated;
revoke all on public.gaia_diagnostic_case_images from anon, authenticated;
grant select, insert, update, delete on public.gaia_diagnostic_cases to service_role;
grant select, insert, update, delete on public.gaia_diagnostic_case_images to service_role;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'gaia-diagnostic-evidence',
  'gaia-diagnostic-evidence',
  false,
  15728640,
  array['image/jpeg','image/png','image/webp']
)
on conflict (id) do update
set public = false,
    file_size_limit = 15728640,
    allowed_mime_types = array['image/jpeg','image/png','image/webp'];

commit;
