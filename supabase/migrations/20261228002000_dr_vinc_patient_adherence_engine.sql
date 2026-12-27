-- Dr. Vinc Patient Adherence Engine
-- Tasks are derived from an active clinician-approved care plan.
-- Entries are patient-reported observations, not proof of clinical adherence.
create table if not exists public.clinical_adherence_tasks (
 id uuid primary key default gen_random_uuid(),
 care_plan_id uuid not null references public.clinical_care_plans(id) on delete restrict,
 patient_user_id uuid not null,
 clinician_user_id uuid not null,
 intervention_index integer not null check (intervention_index >= 0 and intervention_index < 30),
 title text not null check (length(trim(title)) between 3 and 180),
 instruction text not null check (length(trim(instruction)) between 3 and 1000),
 cadence text not null check (cadence in ('daily','weekly','once')),
 weekday smallint null check (weekday between 0 and 6),
 starts_on date not null,
 ends_on date null,
 status text not null default 'active' check (status in ('active','paused','completed','cancelled')),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 check ((cadence = 'weekly' and weekday is not null) or (cadence <> 'weekly' and weekday is null)),
 check (ends_on is null or ends_on >= starts_on)
);
create index if not exists idx_clinical_adherence_tasks_patient_status on public.clinical_adherence_tasks(patient_user_id,status,starts_on);
create index if not exists idx_clinical_adherence_tasks_clinician_status on public.clinical_adherence_tasks(clinician_user_id,status);
create index if not exists idx_clinical_adherence_tasks_plan on public.clinical_adherence_tasks(care_plan_id);
create table if not exists public.clinical_adherence_entries (
 id uuid primary key default gen_random_uuid(),
 task_id uuid not null references public.clinical_adherence_tasks(id) on delete restrict,
 patient_user_id uuid not null,
 entry_date date not null,
 status text not null check (status in ('completed','skipped')),
 patient_note text not null default '' check (length(patient_note) <= 1000),
 created_at timestamptz not null default now(),
 unique(task_id,entry_date)
);
create index if not exists idx_clinical_adherence_entries_patient_date on public.clinical_adherence_entries(patient_user_id,entry_date desc);
create table if not exists public.clinical_adherence_audit (
 id bigint generated always as identity primary key,
 task_id uuid not null references public.clinical_adherence_tasks(id) on delete restrict,
 entry_id uuid null references public.clinical_adherence_entries(id) on delete restrict,
 actor_user_id uuid not null,
 actor_role text not null check (actor_role in ('patient','clinician','clinical_admin','system')),
 action text not null check (action in ('task_created','task_paused','task_resumed','task_cancelled','entry_completed','entry_skipped')),
 details jsonb not null default '{}'::jsonb,
 created_at timestamptz not null default now()
);
create index if not exists idx_clinical_adherence_audit_task on public.clinical_adherence_audit(task_id,created_at desc);
alter table public.clinical_adherence_tasks enable row level security;
alter table public.clinical_adherence_entries enable row level security;
alter table public.clinical_adherence_audit enable row level security;
revoke all on public.clinical_adherence_tasks, public.clinical_adherence_entries, public.clinical_adherence_audit from anon, authenticated;
grant all on public.clinical_adherence_tasks, public.clinical_adherence_entries, public.clinical_adherence_audit to service_role;
grant usage, select on sequence public.clinical_adherence_audit_id_seq to service_role;
