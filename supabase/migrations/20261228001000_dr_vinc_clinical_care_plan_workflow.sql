create table if not exists public.clinical_care_plans (
  id uuid primary key default gen_random_uuid(),
  patient_user_id uuid not null,
  clinician_user_id uuid not null,
  created_by uuid not null,
  created_by_role text not null default 'clinician' check (created_by_role in ('clinician','clinical_admin')),
  updated_by uuid,
  updated_by_role text check (updated_by_role in ('clinician','patient','clinical_admin','system')),
  title text not null check (char_length(title) between 3 and 140),
  clinical_context text not null default '' check (char_length(clinical_context) <= 4000),
  goals jsonb not null default '[]'::jsonb check (jsonb_typeof(goals) = 'array'),
  interventions jsonb not null default '[]'::jsonb check (jsonb_typeof(interventions) = 'array'),
  review_date date,
  status text not null default 'draft' check (status in ('draft','pending_patient','change_requested','accepted','active','completed','cancelled')),
  patient_response_note text,
  patient_responded_at timestamptz,
  clinician_activated_at timestamptz,
  completed_at timestamptz,
  cancelled_at timestamptz,
  version integer not null default 1 check (version > 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint clinical_care_plans_patient_clinician_not_same check (patient_user_id <> clinician_user_id)
);
create index if not exists clinical_care_plans_patient_created_idx on public.clinical_care_plans(patient_user_id, created_at desc);
create index if not exists clinical_care_plans_clinician_created_idx on public.clinical_care_plans(clinician_user_id, created_at desc);
create index if not exists clinical_care_plans_status_idx on public.clinical_care_plans(status, updated_at desc);
create table if not exists public.clinical_care_plan_audit (
  id bigint generated always as identity primary key,
  care_plan_id uuid not null references public.clinical_care_plans(id) on delete restrict,
  actor_user_id uuid not null,
  actor_role text not null check (actor_role in ('clinician','patient','clinical_admin','system')),
  action text not null check (action in ('created','submitted_to_patient','accepted','change_requested','activated','completed','cancelled','edited')),
  from_status text,
  to_status text,
  version integer not null,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists clinical_care_plan_audit_plan_created_idx on public.clinical_care_plan_audit(care_plan_id, created_at desc);
alter table public.clinical_care_plans enable row level security;
alter table public.clinical_care_plan_audit enable row level security;
revoke all on public.clinical_care_plans from public, anon, authenticated;
revoke all on public.clinical_care_plan_audit from public, anon, authenticated;
grant all on public.clinical_care_plans to service_role;
grant all on public.clinical_care_plan_audit to service_role;
create or replace function public.audit_clinical_care_plan_change()
returns trigger language plpgsql security definer set search_path = ''
as $$
declare v_actor uuid; v_role text; v_action text;
begin
  if tg_op = 'INSERT' then
    insert into public.clinical_care_plan_audit(care_plan_id,actor_user_id,actor_role,action,from_status,to_status,version,details)
    values(new.id,new.created_by,new.created_by_role,'created',null,new.status,new.version,jsonb_build_object('title',new.title));
    return new;
  end if;
  v_actor := coalesce(new.updated_by, old.clinician_user_id);
  v_role := coalesce(new.updated_by_role, 'system');
  v_action := case
    when old.status is distinct from new.status and new.status = 'pending_patient' then 'submitted_to_patient'
    when old.status is distinct from new.status and new.status = 'accepted' then 'accepted'
    when old.status is distinct from new.status and new.status = 'change_requested' then 'change_requested'
    when old.status is distinct from new.status and new.status = 'active' then 'activated'
    when old.status is distinct from new.status and new.status = 'completed' then 'completed'
    when old.status is distinct from new.status and new.status = 'cancelled' then 'cancelled'
    else 'edited' end;
  insert into public.clinical_care_plan_audit(care_plan_id,actor_user_id,actor_role,action,from_status,to_status,version,details)
  values(new.id,v_actor,v_role,v_action,old.status,new.status,new.version,jsonb_build_object('title_changed',old.title is distinct from new.title));
  return new;
end;
$$;
drop trigger if exists clinical_care_plan_audit_trigger on public.clinical_care_plans;
create trigger clinical_care_plan_audit_trigger after insert or update on public.clinical_care_plans
for each row execute function public.audit_clinical_care_plan_change();

revoke all on function public.audit_clinical_care_plan_change() from public, anon, authenticated;
grant execute on function public.audit_clinical_care_plan_change() to service_role;
