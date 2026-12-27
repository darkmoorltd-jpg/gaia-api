-- Stage 15: controlled promotion of accepted evidence candidates into pending canonical records.
-- Promotion never approves canonical veterinary knowledge.
alter table public.gaia_vet_evidence_candidates
  add column if not exists promoted_entity_table text,
  add column if not exists promoted_entity_id uuid,
  add column if not exists promoted_at timestamptz;
do $$
begin
  if not exists (select 1 from pg_constraint where conname='gaia_vet_candidate_promotion_consistency') then
    alter table public.gaia_vet_evidence_candidates
      add constraint gaia_vet_candidate_promotion_consistency
      check (
        (promoted_entity_table is null and promoted_entity_id is null and promoted_at is null)
        or
        (promoted_entity_table in ('sign','diagnostic_test','management_guidance')
         and promoted_entity_id is not null and promoted_at is not null)
      );
  end if;
end $$;

alter table public.gaia_vet_review_events
  drop constraint if exists gaia_vet_review_events_action_check;
alter table public.gaia_vet_review_events
  add constraint gaia_vet_review_events_action_check
  check (action = any (array['submitted','approved','rejected','corrected','reopened','superseded','accepted','duplicate','needs_clarification','promoted']::text[]));

create or replace function public.gaia_vet_promote_evidence_candidate(
  p_candidate_id uuid, p_reviewer_id uuid, p_target_config jsonb default '{}'::jsonb
) returns jsonb
language plpgsql security invoker set search_path = public, pg_temp
as $$
declare
  v_reviewer public.gaia_vet_reviewers%rowtype;
  v_candidate public.gaia_vet_evidence_candidates%rowtype;
  v_source public.gaia_taxon_sources%rowtype;
  v_entity_id uuid;
  v_entity_table text;
  v_guidance_type text;
  v_species_id uuid;
  v_duplicate uuid;
begin
  select * into v_reviewer from public.gaia_vet_reviewers
  where reviewer_id=p_reviewer_id and active=true and credential_verified=true;
  if not found then raise exception 'Reviewer is not active and credential-verified'; end if;
  select * into v_candidate from public.gaia_vet_evidence_candidates
  where candidate_id=p_candidate_id for update;
  if not found then raise exception 'Evidence candidate not found'; end if;
  if v_candidate.review_status <> 'accepted' then raise exception 'Only accepted candidates may be promoted'; end if;
  if v_candidate.promoted_entity_id is not null then raise exception 'Candidate has already been promoted'; end if;
  if v_candidate.disease_id is null then raise exception 'Candidate has no canonical disease association'; end if;
  select * into v_source from public.gaia_taxon_sources where source_id=v_candidate.source_id;
  if not found then raise exception 'Evidence source record is missing'; end if;

  if v_candidate.candidate_type = 'clinical_sign' then
    v_entity_table := 'sign';
    if coalesce(v_candidate.candidate_key,'') !~ '^[a-z0-9][a-z0-9_.-]{1,99}$' then raise exception 'Candidate sign key is not a safe canonical key'; end if;
    v_species_id := nullif(p_target_config->>'species_taxon_id','')::uuid;
    if v_species_id is not null and not exists (select 1 from public.gaia_taxa t where t.taxon_id=v_species_id and t.domain='animal') then
      raise exception 'Species taxon is not a canonical AnimalID identity';
    end if;
    select sign_id into v_duplicate from public.gaia_vet_disease_signs
      where disease_id=v_candidate.disease_id and sign_key=v_candidate.candidate_key
        and source_id=v_candidate.source_id and species_taxon_id is not distinct from v_species_id;
    if v_duplicate is not null then raise exception 'Equivalent sign record already exists'; end if;
    insert into public.gaia_vet_disease_signs(
      disease_id,sign_key,sign_name,sign_category,species_taxon_id,specificity,source_id,
      review_status,evidence_excerpt,notes,metadata
    ) values (
      v_candidate.disease_id,v_candidate.candidate_key,v_candidate.claim_text,'clinical',
      v_species_id,'unknown',v_candidate.source_id,'pending',v_candidate.evidence_excerpt,
      'Promoted from accepted evidence candidate; requires independent canonical-record review.',
      jsonb_build_object('candidate_id',v_candidate.candidate_id,'source_checksum',v_candidate.source_checksum,
        'source_locator',v_candidate.source_locator,'extractor_version',v_candidate.extractor_version,
        'promotion_requires_review',true)
    ) returning sign_id into v_entity_id;

  elsif v_candidate.candidate_type = 'diagnostic_test' then
    v_entity_table := 'diagnostic_test';
    if coalesce(v_candidate.candidate_key,'') !~ '^[a-z0-9][a-z0-9_.-]{1,99}$' then raise exception 'Candidate test key is not a safe canonical key'; end if;
    select test_id into v_duplicate from public.gaia_vet_diagnostic_tests
      where disease_id=v_candidate.disease_id and test_key=v_candidate.candidate_key and source_id=v_candidate.source_id;
    if v_duplicate is not null then raise exception 'Equivalent diagnostic test record already exists'; end if;
    insert into public.gaia_vet_diagnostic_tests(
      disease_id,test_key,test_name,specimen_type,method,interpretation,sensitivity,specificity,
      source_id,review_status,notes,metadata
    ) values (
      v_candidate.disease_id,v_candidate.candidate_key,v_candidate.claim_text,null,
      v_candidate.claim_text,'{}'::jsonb,null,null,v_candidate.source_id,'pending',
      'Promoted from accepted evidence candidate; specimen and performance metrics require independent validation.',
      jsonb_build_object('candidate_id',v_candidate.candidate_id,'evidence_excerpt',v_candidate.evidence_excerpt,
        'source_checksum',v_candidate.source_checksum,'source_locator',v_candidate.source_locator,
        'extractor_version',v_candidate.extractor_version,'promotion_requires_review',true)
    ) returning test_id into v_entity_id;

  elsif v_candidate.candidate_type = 'management_guidance' then
    v_entity_table := 'management_guidance';
    v_guidance_type := p_target_config->>'guidance_type';
    if v_guidance_type not in ('treatment','supportive_care','biosecurity','vaccination','prevention','reporting','withdrawal_period','public_health') then
      raise exception 'A valid guidance_type must be supplied by the reviewer';
    end if;
    if coalesce(v_candidate.candidate_key,'') = '' then raise exception 'Guidance candidate requires a title key'; end if;
    select guidance_id into v_duplicate from public.gaia_vet_management_guidance
      where disease_id=v_candidate.disease_id and title=v_candidate.candidate_key and source_id=v_candidate.source_id;
    if v_duplicate is not null then raise exception 'Equivalent management guidance record already exists'; end if;
    insert into public.gaia_vet_management_guidance(
      disease_id,guidance_type,title,guidance,applicable_species_taxon_id,jurisdiction_code,
      source_id,review_status,requires_veterinarian,metadata
    ) values (
      v_candidate.disease_id,v_guidance_type,v_candidate.candidate_key,
      jsonb_build_object('statement',v_candidate.claim_text,'evidence_excerpt',v_candidate.evidence_excerpt,
        'source_locator',v_candidate.source_locator),
      null,null,v_candidate.source_id,'pending',true,
      jsonb_build_object('candidate_id',v_candidate.candidate_id,'source_checksum',v_candidate.source_checksum,
        'extractor_version',v_candidate.extractor_version,'promotion_requires_review',true)
    ) returning guidance_id into v_entity_id;
  else
    raise exception 'This candidate type requires structured taxon or epidemiology adjudication and is not eligible for automatic mapping';
  end if;

  update public.gaia_vet_evidence_candidates
  set promoted_entity_table=v_entity_table,promoted_entity_id=v_entity_id,promoted_at=now(),updated_at=now()
  where candidate_id=p_candidate_id;

  insert into public.gaia_vet_review_events(
    entity_table,entity_id,action,reviewer_id,reviewer_role,rationale,source_ids,metadata
  ) values (
    'evidence_candidate',p_candidate_id,'promoted',v_reviewer.auth_user_id,v_reviewer.reviewer_role,
    'Accepted candidate mapped to a pending canonical record; separate canonical review is required.',
    array[v_candidate.source_id],
    jsonb_build_object('target_table',v_entity_table,'target_id',v_entity_id,
      'promotion_channel','gaia_api','canonical_status','pending','reviewer_registry_id',v_reviewer.reviewer_id)
  );
  insert into public.gaia_vet_review_events(
    entity_table,entity_id,action,reviewer_id,reviewer_role,rationale,source_ids,metadata
  ) values (
    v_entity_table,v_entity_id,'submitted',v_reviewer.auth_user_id,v_reviewer.reviewer_role,
    'Canonical record created from accepted evidence candidate; independent review required.',
    array[v_candidate.source_id],jsonb_build_object('candidate_id',p_candidate_id,'canonical_status','pending')
  );
  return jsonb_build_object('ok',true,'candidate_id',p_candidate_id,'target_table',v_entity_table,
    'target_id',v_entity_id,'canonical_review_status','pending','promotion_performed',true);
end;
$$;
revoke all on function public.gaia_vet_promote_evidence_candidate(uuid,uuid,jsonb) from public, anon, authenticated;
grant execute on function public.gaia_vet_promote_evidence_candidate(uuid,uuid,jsonb) to service_role;
