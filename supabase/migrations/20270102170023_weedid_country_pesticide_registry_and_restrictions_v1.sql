create table if not exists public.weedid_pesticide_registrations (
  id uuid primary key default gen_random_uuid(),
  country_code text not null check (country_code ~ '^[A-Z]{2}$'),
  authority_name text not null,
  registration_number text not null,
  product_name text not null,
  active_ingredient text not null,
  formulation text,
  registration_status text not null default 'pending_verification'
    check (registration_status in ('active','suspended','cancelled','expired','pending_verification')),
  approved_crops text[] not null default '{}',
  target_weeds text[] not null default '{}',
  approved_growth_stages text[] not null default '{}',
  label_source_url text not null,
  source_record_url text not null,
  approval_date date,
  expiry_date date,
  verified_at timestamptz,
  verified_by text,
  verification_notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(country_code, registration_number)
);
create index if not exists weedid_pesticide_reg_country_status_idx
  on public.weedid_pesticide_registrations(country_code, registration_status, expiry_date);
create index if not exists weedid_pesticide_reg_crops_gin_idx
  on public.weedid_pesticide_registrations using gin(approved_crops);
create index if not exists weedid_pesticide_reg_weeds_gin_idx
  on public.weedid_pesticide_registrations using gin(target_weeds);

create table if not exists public.weedid_pesticide_availability (
  id uuid primary key default gen_random_uuid(),
  registration_id uuid not null references public.weedid_pesticide_registrations(id) on delete cascade,
  state_name text not null,
  lga_name text,
  supplier_name text not null,
  supplier_contact text,
  availability_status text not null
    check (availability_status in ('in_stock','out_of_stock','unknown')),
  checked_at timestamptz not null,
  source_url text,
  verified_by text,
  created_at timestamptz not null default now()
);
create index if not exists weedid_pesticide_availability_lookup_idx
  on public.weedid_pesticide_availability(registration_id, state_name, lga_name, checked_at desc);

create table if not exists public.weedid_pesticide_restrictions (
  id uuid primary key default gen_random_uuid(),
  country_code text not null check (country_code ~ '^[A-Z]{2}$'),
  active_ingredient text not null,
  restriction_status text not null
    check (restriction_status in ('banned','phase_out','restricted','suspended')),
  effective_date date,
  authority_name text not null,
  source_url text not null,
  verified_at timestamptz not null,
  notes text,
  unique(country_code, active_ingredient, restriction_status)
);
create index if not exists weedid_pesticide_restrictions_lookup_idx
  on public.weedid_pesticide_restrictions(country_code, restriction_status);

alter table public.weedid_pesticide_registrations enable row level security;
alter table public.weedid_pesticide_availability enable row level security;
alter table public.weedid_pesticide_restrictions enable row level security;

drop policy if exists "Authenticated users can read pesticide registrations" on public.weedid_pesticide_registrations;
create policy "Authenticated users can read pesticide registrations"
  on public.weedid_pesticide_registrations for select to authenticated using (true);
drop policy if exists "Authenticated users can read pesticide availability" on public.weedid_pesticide_availability;
create policy "Authenticated users can read pesticide availability"
  on public.weedid_pesticide_availability for select to authenticated using (true);
drop policy if exists "Authenticated users can read pesticide restrictions" on public.weedid_pesticide_restrictions;
create policy "Authenticated users can read pesticide restrictions"
  on public.weedid_pesticide_restrictions for select to authenticated using (true);

grant select on public.weedid_pesticide_registrations to authenticated;
grant select on public.weedid_pesticide_availability to authenticated;
grant select on public.weedid_pesticide_restrictions to authenticated;

insert into public.weedid_pesticide_restrictions
  (country_code, active_ingredient, restriction_status, effective_date, authority_name, source_url, verified_at, notes)
values
  ('NG','Atrazine','banned','2025-01-01','NAFDAC',
   'https://www.nafdac.gov.ng/wp-content/uploads/Files/Resources/Regulatory_Directive/Regulatory-Directive-on-ban-on-the-use-of-Atrazine.pdf',
   now(),'NAFDAC directive: no importation, manufacture, distribution, sale or use of bulk or retail pack sizes from 1 January 2025.'),
  ('NG','Paraquat','banned','2024-01-01','NAFDAC',
   'https://nafdac.gov.ng/press-release-on-the-regulation-and-control-of-pesticides-in-nigeria/',
   now(),'NAFDAC stated ban and enforcement action commenced 1 January 2024.')
on conflict (country_code, active_ingredient, restriction_status) do update set
  effective_date=excluded.effective_date,
  authority_name=excluded.authority_name,
  source_url=excluded.source_url,
  verified_at=excluded.verified_at,
  notes=excluded.notes;
