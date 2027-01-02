alter table public.weedid_pesticide_availability
  add column if not exists agrodealer_id uuid
  references public.weedid_agrodealer_directory(id) on delete set null;
create index if not exists weedid_pesticide_availability_dealer_idx
  on public.weedid_pesticide_availability(agrodealer_id, checked_at desc);
