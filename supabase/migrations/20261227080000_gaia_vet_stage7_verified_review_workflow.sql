-- Credential-verified veterinary reviewer registry and atomic review/audit RPC.
create table if not exists public.gaia_vet_reviewers (
  reviewer_id uuid primary key default gen_random_uuid(),
  auth_user_id uuid not null unique references auth.users(id) on delete cascade,
  reviewer_name text not null,
  reviewer_role text not null check (reviewer_role in ('veterinarian','veterinary_epidemiologist','veterinary_diagnostic_specialist','veterinary_administrator')),
  credential_reference text not null,
  credential_verified boolean not null default false,
  active boolean not null default true,
  verified_by uuid references auth.users(id),
  verified_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint gaia_vet_reviewer_verification_consistency check (
    (credential_verified = false) or (verified_by is not null and verified_at is not null)
  )
);
alter table public.gaia_vet_reviewers enable row level security;
revoke all on public.gaia_vet_reviewers from public, anon, authenticated;
grant select, insert, update, delete on public.gaia_vet_reviewers to service_role;
create index if not exists gaia_vet_reviewers_active_idx on public.gaia_vet_reviewers(active, credential_verified);

create or replace function public.gaia_vet_review_entity(
  p_entity_table text, p_entity_id uuid, p_decision text, p_rationale text, p_reviewer_id uuid
) returns jsonb
language plpgsql security invoker set search_path = public, pg_temp
as $$
declare
  v_reviewer public.gaia_vet_reviewers%rowtype;
  v_source_id uuid;
  v_rows integer;
begin
  if p_decision not in ('approved','rejected') then raise exception 'Decision must be approved or rejected'; end if;
  if length(trim(coalesce(p_rationale,''))) < 20 then raise exception 'Review rationale must contain at least 20 characters'; end if;
  select * into v_reviewer from public.gaia_vet_reviewers
  where reviewer_id=p_reviewer_id and active=true and credential_verified=true;
  if not found then raise exception 'Reviewer is not active and credential-verified'; end if;

  case p_entity_table
    when 'disease' then
      update public.gaia_vet_diseases set review_status=p_decision, updated_at=now()
      where disease_id=p_entity_id and review_status in ('pending','in_review');
    when 'host' then
      update public.gaia_vet_disease_hosts set review_status=p_decision
      where disease_host_id=p_entity_id and review_status='pending';
    when 'sign' then
      update public.gaia_vet_disease_signs set review_status=p_decision
      where sign_id=p_entity_id and review_status='pending';
    when 'diagnostic_test' then
      update public.gaia_vet_diagnostic_tests set review_status=p_decision
      where test_id=p_entity_id and review_status='pending';
    when 'management_guidance' then
      update public.gaia_vet_management_guidance set review_status=p_decision
      where guidance_id=p_entity_id and review_status='pending';
    else raise exception 'Unsupported veterinary review entity';
  end case;
  get diagnostics v_rows=row_count;
  if v_rows <> 1 then raise exception 'Record not found or no longer pending review'; end if;

  if p_entity_table='host' then
    select source_id into v_source_id from public.gaia_vet_disease_hosts where disease_host_id=p_entity_id;
  elsif p_entity_table='sign' then
    select source_id into v_source_id from public.gaia_vet_disease_signs where sign_id=p_entity_id;
  elsif p_entity_table='diagnostic_test' then
    select source_id into v_source_id from public.gaia_vet_diagnostic_tests where test_id=p_entity_id;
  elsif p_entity_table='management_guidance' then
    select source_id into v_source_id from public.gaia_vet_management_guidance where guidance_id=p_entity_id;
  end if;

  insert into public.gaia_vet_review_events(
    entity_table,entity_id,action,reviewer_id,reviewer_role,rationale,source_ids,metadata
  ) values (
    p_entity_table,p_entity_id,p_decision,v_reviewer.auth_user_id,v_reviewer.reviewer_role,
    trim(p_rationale),case when v_source_id is null then '{}'::uuid[] else array[v_source_id] end,
    jsonb_build_object('reviewer_registry_id',v_reviewer.reviewer_id,'review_channel','gaia_api')
  );
  return jsonb_build_object('ok',true,'entity_table',p_entity_table,'entity_id',p_entity_id,
    'review_status',p_decision,'reviewer_role',v_reviewer.reviewer_role);
end;
$$;
revoke all on function public.gaia_vet_review_entity(text,uuid,text,text,uuid) from public, anon, authenticated;
grant execute on function public.gaia_vet_review_entity(text,uuid,text,text,uuid) to service_role;
