-- MZ-09 backend-only evidence governance RPC boundary.
begin;

alter table l4_governance.reviewers
  add column if not exists auth_user_id uuid unique;

create or replace function public.mz09_create_source(p_actor uuid, p_payload jsonb)
returns jsonb
language plpgsql security definer
set search_path = ''
as $$
declare rowj jsonb;
begin
  insert into l4_governance.sources(
    source_id,title,authors,publisher,published_at,doi,accession,canonical_url,
    source_type,version_label,retrieved_at,access_level,source_notes,created_by
  ) values (
    p_payload->>'source_id', p_payload->>'title', p_payload->>'authors',
    p_payload->>'publisher', nullif(p_payload->>'published_at','')::date,
    p_payload->>'doi',p_payload->>'accession',p_payload->>'canonical_url',
    p_payload->>'source_type',p_payload->>'version_label',
    nullif(p_payload->>'retrieved_at','')::timestamptz,
    coalesce(p_payload->>'access_level','metadata_only'),
    p_payload->>'source_notes',p_actor::text
  ) returning to_jsonb(sources.*) into rowj;
  return rowj;
end $$;

create or replace function public.mz09_create_claim(p_actor uuid, p_payload jsonb)
returns jsonb
language plpgsql security definer
set search_path = ''
as $$
declare rowj jsonb;
begin
  insert into l4_governance.claims(
    claim_id,claim_version,crop_key,claim_text,claim_type,evidence_class,
    evidence_status,curator_disposition,study_context,geographic_scope,
    temporal_scope,limitations,contradictions,curator_rationale,content_hash,created_by
  ) values (
    p_payload->>'claim_id',(p_payload->>'claim_version')::integer,
    p_payload->>'crop_key',p_payload->>'claim_text',p_payload->>'claim_type',
    p_payload->>'evidence_class',coalesce(p_payload->>'evidence_status','discovered'),
    coalesce(p_payload->>'curator_disposition','pending'),
    coalesce(p_payload->'study_context','{}'::jsonb),
    p_payload->>'geographic_scope',p_payload->>'temporal_scope',
    coalesce(array(select jsonb_array_elements_text(coalesce(p_payload->'limitations','[]'::jsonb))),array[]::text[]),
    coalesce(array(select jsonb_array_elements_text(coalesce(p_payload->'contradictions','[]'::jsonb))),array[]::text[]),
    p_payload->>'curator_rationale',p_payload->>'content_hash',p_actor::text
  ) returning to_jsonb(claims.*) into rowj;
  return rowj;
end $$;

create or replace function public.mz09_link_claim_source(p_actor uuid, p_payload jsonb)
returns jsonb
language plpgsql security definer
set search_path = ''
as $$
declare rowj jsonb;
begin
  insert into l4_governance.claim_sources(
    claim_id,claim_version,source_id,passage_location,short_excerpt,
    access_level,supports_claim,source_version,extraction_notes,created_by
  ) values (
    p_payload->>'claim_id',(p_payload->>'claim_version')::integer,
    p_payload->>'source_id',p_payload->>'passage_location',
    p_payload->>'short_excerpt',p_payload->>'access_level',
    (p_payload->>'supports_claim')::boolean,p_payload->>'source_version',
    p_payload->>'extraction_notes',p_actor::text
  ) returning to_jsonb(claim_sources.*) into rowj;
  return rowj;
end $$;

create or replace function public.mz09_register_reviewer(p_actor uuid, p_payload jsonb)
returns jsonb
language plpgsql security definer
set search_path = ''
as $$
declare rowj jsonb;
begin
  insert into l4_governance.reviewers(
    auth_user_id,display_name,credentials,institution,expertise_domains,
    affiliation_reference,created_by
  ) values (
    (p_payload->>'auth_user_id')::uuid,p_payload->>'display_name',
    p_payload->>'credentials',p_payload->>'institution',
    coalesce(array(select jsonb_array_elements_text(coalesce(p_payload->'expertise_domains','[]'::jsonb))),array[]::text[]),
    p_payload->>'affiliation_reference',p_actor::text
  ) returning to_jsonb(reviewers.*) into rowj;
  return rowj;
end $$;

create or replace function public.mz09_submit_review(p_actor uuid, p_payload jsonb)
returns jsonb
language plpgsql security definer
set search_path = ''
as $$
declare
  reviewer_row l4_governance.reviewers%rowtype;
  claim_row l4_governance.claims%rowtype;
  rowj jsonb;
begin
  select * into reviewer_row from l4_governance.reviewers
    where auth_user_id=p_actor and active=true;
  if not found then raise exception 'active reviewer identity not registered' using errcode='42501'; end if;

  select * into claim_row from l4_governance.claims
    where claim_id=p_payload->>'claim_id'
      and claim_version=(p_payload->>'claim_version')::integer;
  if not found then raise exception 'claim version not found' using errcode='P0002'; end if;
  if claim_row.created_by = p_actor::text then
    raise exception 'claim author cannot independently review own claim' using errcode='42501';
  end if;
  if claim_row.content_hash <> p_payload->>'claim_content_hash' then
    raise exception 'claim content hash mismatch; review packet is stale' using errcode='40001';
  end if;
  if coalesce((p_payload->>'independence_declared')::boolean,false) is not true then
    raise exception 'reviewer independence declaration required' using errcode='42501';
  end if;

  insert into l4_governance.review_events(
    claim_id,claim_version,reviewer_id,reviewer_role,decision,rationale,
    independence_declared,conflict_declaration,claim_content_hash,reviewed_at,
    signature_reference,created_by
  ) values (
    claim_row.claim_id,claim_row.claim_version,reviewer_row.reviewer_id,
    array_to_string(reviewer_row.expertise_domains,', '),
    p_payload->>'decision',p_payload->>'rationale',true,
    p_payload->>'conflict_declaration',claim_row.content_hash,
    (p_payload->>'reviewed_at')::timestamptz,p_payload->>'signature_reference',
    p_actor::text
  ) returning to_jsonb(review_events.*) into rowj;
  return rowj;
end $$;

create or replace function public.mz09_get_claim(p_actor uuid, p_claim_id text, p_claim_version integer)
returns jsonb
language plpgsql security definer
set search_path = ''
as $$
declare resultj jsonb;
begin
  select jsonb_build_object(
    'claim',to_jsonb(c),
    'sources',coalesce((select jsonb_agg(to_jsonb(cs) order by cs.source_id)
      from l4_governance.claim_sources cs
      where cs.claim_id=c.claim_id and cs.claim_version=c.claim_version),'[]'::jsonb),
    'reviews',coalesce((select jsonb_agg(to_jsonb(re) order by re.reviewed_at desc)
      from l4_governance.review_events re
      where re.claim_id=c.claim_id and re.claim_version=c.claim_version),'[]'::jsonb)
  ) into resultj
  from l4_governance.claims c
  where c.claim_id=p_claim_id and c.claim_version=p_claim_version;
  if resultj is null then raise exception 'claim version not found' using errcode='P0002'; end if;
  return resultj;
end $$;

revoke all on function public.mz09_create_source(uuid,jsonb) from public,anon,authenticated;
revoke all on function public.mz09_create_claim(uuid,jsonb) from public,anon,authenticated;
revoke all on function public.mz09_link_claim_source(uuid,jsonb) from public,anon,authenticated;
revoke all on function public.mz09_register_reviewer(uuid,jsonb) from public,anon,authenticated;
revoke all on function public.mz09_submit_review(uuid,jsonb) from public,anon,authenticated;
revoke all on function public.mz09_get_claim(uuid,text,integer) from public,anon,authenticated;
grant execute on function public.mz09_create_source(uuid,jsonb) to service_role;
grant execute on function public.mz09_create_claim(uuid,jsonb) to service_role;
grant execute on function public.mz09_link_claim_source(uuid,jsonb) to service_role;
grant execute on function public.mz09_register_reviewer(uuid,jsonb) to service_role;
grant execute on function public.mz09_submit_review(uuid,jsonb) to service_role;
grant execute on function public.mz09_get_claim(uuid,text,integer) to service_role;

commit;
