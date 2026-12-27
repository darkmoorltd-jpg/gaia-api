create table if not exists public.clinical_staff_access_audit (
  id bigint generated always as identity primary key,
  target_user_id uuid not null,
  actor_user_id uuid not null,
  action text not null check (action in ('granted','role_changed','activated','deactivated','patient_assigned','patient_unassigned')),
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists clinical_staff_access_audit_target_created_idx
  on public.clinical_staff_access_audit(target_user_id, created_at desc);
alter table public.clinical_staff_access_audit enable row level security;
revoke all on public.clinical_staff_access_audit from public, anon, authenticated;
grant all on public.clinical_staff_access_audit to service_role;
