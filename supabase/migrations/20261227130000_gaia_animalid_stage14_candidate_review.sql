-- Stage 14: credential-gated adjudication of extracted veterinary evidence candidates.
-- Candidate acceptance is an intermediate review state, never canonical promotion.
alter table public.gaia_vet_review_events
  drop constraint if exists gaia_vet_review_events_action_check;
alter table public.gaia_vet_review_events
  add constraint gaia_vet_review_events_action_check
  check (action = any (array['submitted','approved','rejected','corrected','reopened','superseded','accepted','duplicate','needs_clarification']::text[]));
alter table public.gaia_vet_review_events
  drop constraint if exists gaia_vet_review_events_entity_table_check;
alter table public.gaia_vet_review_events
  add constraint gaia_vet_review_events_entity_table_check
  check (entity_table = any (array['disease','host','sign','diagnostic_test','management_guidance','evidence_candidate']::text[]));

create or replace function public.gaia_vet_review_evidence_candidate(
  p_candidate_id uuid, p_decision text, p_rationale text, p_reviewer_id uuid
) returns jsonb
language plpgsql security invoker set search_path = public, pg_temp
as $$
declare
  v_reviewer public.gaia_vet_reviewers%rowtype;
  v_candidate public.gaia_vet_evidence_candidates%rowtype;
  v_rows integer;
begin
  if p_decision not in ('accepted','rejected','duplicate','needs_clarification') then
    raise exception 'Unsupported candidate review decision';
  end if;
  if length(trim(coalesce(p_rationale,''))) < 20 then
    raise exception 'Review rationale must contain at least 20 characters';
  end if;
  select * into v_reviewer from public.gaia_vet_reviewers
  where reviewer_id=p_reviewer_id and active=true and credential_verified=true;
  if not found then raise exception 'Reviewer is not active and credential-verified'; end if;
  select * into v_candidate from public.gaia_vet_evidence_candidates
  where candidate_id=p_candidate_id for update;
  if not found then raise exception 'Evidence candidate not found'; end if;
  if v_candidate.review_status <> 'pending' then raise exception 'Evidence candidate is no longer pending review'; end if;
  update public.gaia_vet_evidence_candidates
  set review_status=p_decision, review_rationale=trim(p_rationale),
      reviewed_by=v_reviewer.auth_user_id, reviewed_at=now(), updated_at=now()
  where candidate_id=p_candidate_id and review_status='pending';
  get diagnostics v_rows=row_count;
  if v_rows <> 1 then raise exception 'Candidate changed during review'; end if;
  insert into public.gaia_vet_review_events(
    entity_table,entity_id,action,reviewer_id,reviewer_role,rationale,source_ids,metadata
  ) values (
    'evidence_candidate',p_candidate_id,p_decision,v_reviewer.auth_user_id,
    v_reviewer.reviewer_role,trim(p_rationale),array[v_candidate.source_id],
    jsonb_build_object('reviewer_registry_id',v_reviewer.reviewer_id,
      'review_channel','gaia_api','candidate_type',v_candidate.candidate_type,
      'disease_id',v_candidate.disease_id,'promotion_performed',false)
  );
  return jsonb_build_object('ok',true,'candidate_id',p_candidate_id,
    'review_status',p_decision,'promotion_performed',false,'reviewer_role',v_reviewer.reviewer_role);
end;
$$;
revoke all on function public.gaia_vet_review_evidence_candidate(uuid,text,text,uuid) from public, anon, authenticated;
grant execute on function public.gaia_vet_review_evidence_candidate(uuid,text,text,uuid) to service_role;
