create table if not exists public.domain_image_identifications (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  domain text not null check (domain in ('animal','aquaculture')),
  object_path text not null,
  quality_result jsonb not null,
  identification_result jsonb not null,
  model_name text not null default 'deepseek-flash',
  created_at timestamptz not null default now(),
  unique (owner_id, object_path)
);
create index if not exists domain_image_identifications_owner_created_idx
  on public.domain_image_identifications(owner_id, created_at desc);
alter table public.domain_image_identifications enable row level security;
revoke all on public.domain_image_identifications from public, anon, authenticated;
grant select, insert on public.domain_image_identifications to service_role;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('gaia-domain-images', 'gaia-domain-images', false, 15728640, array['image/jpeg','image/png','image/webp'])
on conflict (id) do update set public=false, file_size_limit=15728640, allowed_mime_types=array['image/jpeg','image/png','image/webp'];

drop policy if exists "domain images owner insert" on storage.objects;
create policy "domain images owner insert" on storage.objects
for insert to authenticated
with check (bucket_id='gaia-domain-images' and (storage.foldername(name))[1]=auth.uid()::text);

drop policy if exists "domain images owner read" on storage.objects;
create policy "domain images owner read" on storage.objects
for select to authenticated
using (bucket_id='gaia-domain-images' and (storage.foldername(name))[1]=auth.uid()::text);

drop policy if exists "domain images owner update" on storage.objects;
create policy "domain images owner update" on storage.objects
for update to authenticated
using (bucket_id='gaia-domain-images' and (storage.foldername(name))[1]=auth.uid()::text)
with check (bucket_id='gaia-domain-images' and (storage.foldername(name))[1]=auth.uid()::text);

drop policy if exists "domain images owner delete" on storage.objects;
create policy "domain images owner delete" on storage.objects
for delete to authenticated
using (bucket_id='gaia-domain-images' and (storage.foldername(name))[1]=auth.uid()::text);
