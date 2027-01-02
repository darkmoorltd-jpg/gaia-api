create table if not exists public.weedid_agrodealer_directory (
  id uuid primary key default gen_random_uuid(),
  country_code text not null default 'NG' check (country_code ~ '^[A-Z]{2}$'),
  business_name text not null,
  state_name text not null,
  lga_name text,
  locality text,
  address text,
  phone text,
  email text,
  website_url text,
  source_url text not null,
  dealer_scope text not null default 'agro_input_supplier'
    check (dealer_scope in ('agrochemical_dealer','agro_input_supplier','distributor','manufacturer')),
  accreditation_status text not null default 'unverified'
    check (accreditation_status in ('unverified','verification_pending','verified','suspended','rejected')),
  last_contacted_at timestamptz,
  last_stock_check_at timestamptz,
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create unique index if not exists weedid_agrodealer_directory_identity_idx
  on public.weedid_agrodealer_directory(country_code, business_name, state_name, coalesce(address,''));
create index if not exists weedid_agrodealer_location_idx
  on public.weedid_agrodealer_directory(country_code, state_name, lga_name, accreditation_status);
alter table public.weedid_agrodealer_directory enable row level security;
drop policy if exists "Authenticated users can read agrodealer directory" on public.weedid_agrodealer_directory;
create policy "Authenticated users can read agrodealer directory"
  on public.weedid_agrodealer_directory for select to authenticated using (true);
grant select on public.weedid_agrodealer_directory to authenticated;

create table if not exists public.weedid_pesticide_catalogue_import_runs (
  id uuid primary key default gen_random_uuid(),
  country_code text not null default 'NG' check (country_code ~ '^[A-Z]{2}$'),
  authority_name text not null,
  source_url text not null,
  source_type text not null check (source_type in ('official_registry','official_label','regulatory_notice','supplier_catalogue','manual_submission')),
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  records_seen integer not null default 0,
  records_imported integer not null default 0,
  records_rejected integer not null default 0,
  status text not null default 'started' check (status in ('started','completed','failed','requires_manual_review')),
  notes text,
  created_at timestamptz not null default now()
);
alter table public.weedid_pesticide_catalogue_import_runs enable row level security;
drop policy if exists "Authenticated users can read pesticide import provenance" on public.weedid_pesticide_catalogue_import_runs;
create policy "Authenticated users can read pesticide import provenance"
  on public.weedid_pesticide_catalogue_import_runs for select to authenticated using (true);
grant select on public.weedid_pesticide_catalogue_import_runs to authenticated;

insert into public.weedid_agrodealer_directory
(business_name,state_name,lga_name,locality,address,phone,email,website_url,source_url,dealer_scope,accreditation_status,notes)
values
('Harvestime Agric Ltd','Kaduna','Zaria','Yankarfe / Graceland Area','Plot 1 Zone A Yankarfe, Graceland Area, Zaria','+2348032312004','info@harvestimeagric.com','https://www.harverstimeagric.com/','https://www.harverstimeagric.com/','agro_input_supplier','unverified','Public business website lists pesticides among product categories and a Zaria head-office address. NAFDAC agro-dealer accreditation, exact pesticide products and live stock have not been verified.'),
('GAS Trading & Agricultural Ltd','Kaduna','Zaria','PZ Central Area','Green House, 10/12 Wharf Road, PZ Central Area, Zaria','+2348037716929','info@gastradingagric.com','https://gastradingagric.com/','https://gastradingagric.com/contact-us/','agrochemical_dealer','unverified','Business website lists an Agro-allied & Chemical contact. Agrochemical authorization, product registrations and live stock remain unverified.'),
('K2 Nexus Integrated Services','Kaduna','Zaria','Hanwa Road GRA','No. 13B Hanwa Road GRA, Zaria','+2348032989251','info@k2nexus.com.ng','https://k2nexus.com.ng/','https://k2nexus.com.ng/','agro_input_supplier','unverified','Public website describes agricultural supply services. Specific pesticide dealer accreditation and live stock are unverified.'),
('Al-Salam Agro Chemical and Input Distribution','Kaduna','Zaria','PZ Area','No. 6 Waff Road, PZ Area, Zaria','+2348037004154',null,null,'https://ng.worldorgs.com/catalog/kaduna/agricultural-service/alsalamagrochemicalandinputdistribution','agrochemical_dealer','unverified','Public directory listing only. NAFDAC agro-dealer accreditation, exact products and live stock are unverified.')
on conflict do nothing;
