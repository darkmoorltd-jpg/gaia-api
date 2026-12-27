create table if not exists public.clinical_staff_access (
  user_id uuid primary key references auth.users(id) on delete cascade,
  staff_role text not null check (staff_role in ('clinician','clinical_admin')),
  is_active boolean not null default false,
  granted_by uuid references auth.users(id),
  granted_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.clinical_staff_access enable row level security;
revoke all on public.clinical_staff_access from public, anon, authenticated;
grant all on public.clinical_staff_access to service_role;

create table if not exists public.clinical_staff_patient_assignments (
  clinician_user_id uuid not null references auth.users(id) on delete cascade,
  patient_user_id uuid not null references auth.users(id) on delete cascade,
  assigned_by uuid references auth.users(id),
  is_active boolean not null default true,
  assigned_at timestamptz not null default now(),
  primary key (clinician_user_id, patient_user_id),
  check (clinician_user_id <> patient_user_id)
);
create index if not exists clinical_staff_patient_assignments_patient_idx on public.clinical_staff_patient_assignments(patient_user_id,is_active);
alter table public.clinical_staff_patient_assignments enable row level security;
revoke all on public.clinical_staff_patient_assignments from public, anon, authenticated;
grant all on public.clinical_staff_patient_assignments to service_role;

create table if not exists public.clinical_alert_thresholds (
  id uuid primary key default gen_random_uuid(),
  metric text not null check (metric in ('systolic_bp','diastolic_bp','blood_sugar_mgdl','weight_kg')),
  comparator text not null check (comparator in ('gt','gte','lt','lte')),
  threshold_value numeric not null,
  severity text not null check (severity in ('warning','urgent')),
  label text not null,
  guidance text not null,
  evidence_reference text not null,
  is_active boolean not null default false,
  approved_by uuid references auth.users(id),
  approved_at timestamptz,
  created_by uuid references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (not is_active or (approved_by is not null and approved_at is not null))
);
create index if not exists clinical_alert_thresholds_active_metric_idx on public.clinical_alert_thresholds(metric,is_active);
alter table public.clinical_alert_thresholds enable row level security;
revoke all on public.clinical_alert_thresholds from public, anon, authenticated;
grant all on public.clinical_alert_thresholds to service_role;

create table if not exists public.clinical_alerts (
  id uuid primary key default gen_random_uuid(),
  patient_id uuid not null references auth.users(id) on delete cascade,
  category text not null check (category in ('measurement','emergency_symptom','clinical_review')),
  severity text not null check (severity in ('info','warning','urgent','emergency')),
  title text not null,
  description text not null,
  source_type text not null,
  source_id text,
  threshold_id uuid references public.clinical_alert_thresholds(id),
  dedupe_key text,
  status text not null default 'open' check (status in ('open','acknowledged','resolved')),
  acknowledged_by uuid references auth.users(id),
  acknowledged_at timestamptz,
  resolved_by uuid references auth.users(id),
  resolved_at timestamptz,
  resolution_note text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists clinical_alerts_patient_created_idx on public.clinical_alerts(patient_id,created_at desc);
create index if not exists clinical_alerts_queue_idx on public.clinical_alerts(status,severity,created_at desc);
create unique index if not exists clinical_alerts_active_dedupe_idx on public.clinical_alerts(patient_id,dedupe_key) where dedupe_key is not null and status <> 'resolved';
alter table public.clinical_alerts enable row level security;
revoke all on public.clinical_alerts from public, anon, authenticated;
grant all on public.clinical_alerts to service_role;

create table if not exists public.clinical_alert_audit (
  id bigint generated always as identity primary key,
  alert_id uuid not null references public.clinical_alerts(id) on delete cascade,
  actor_user_id uuid references auth.users(id),
  action text not null check (action in ('created','acknowledged','resolved','reopened','threshold_created','threshold_activated','threshold_deactivated')),
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists clinical_alert_audit_alert_idx on public.clinical_alert_audit(alert_id,created_at);
alter table public.clinical_alert_audit enable row level security;
revoke all on public.clinical_alert_audit from public, anon, authenticated;
grant all on public.clinical_alert_audit to service_role;

create table if not exists public.clinical_threshold_audit (
  id bigint generated always as identity primary key,
  threshold_id uuid not null references public.clinical_alert_thresholds(id) on delete cascade,
  actor_user_id uuid references auth.users(id),
  action text not null check (action in ('created','activated','deactivated')),
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists clinical_threshold_audit_threshold_idx on public.clinical_threshold_audit(threshold_id,created_at);
alter table public.clinical_threshold_audit enable row level security;
revoke all on public.clinical_threshold_audit from public, anon, authenticated;
grant all on public.clinical_threshold_audit to service_role;
