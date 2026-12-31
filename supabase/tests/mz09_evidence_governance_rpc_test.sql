-- MZ-09 staging RPC integration test. All fixture writes roll back.
begin;
do $$
declare
  curator uuid := gen_random_uuid();
  reviewer_user uuid := gen_random_uuid();
  reviewer_record jsonb;
  claim_record jsonb;
  source_record jsonb;
  link_record jsonb;
  review_record jsonb;
  blocked boolean := false;
begin
  source_record := public.mz09_create_source(curator,
    '{"source_id":"MZ09-TEST-SOURCE","title":"MZ09 transaction test","source_type":"primary_research","access_level":"full_text"}'::jsonb);
  if source_record->>'source_id' <> 'MZ09-TEST-SOURCE' then raise exception 'source RPC failed'; end if;

  claim_record := public.mz09_create_claim(curator,
    jsonb_build_object('claim_id','MZ-CLM-TEST-9001','claim_version',1,'crop_key','maize',
      'claim_text','Temporary MZ09 integration test claim, not scientific evidence.',
      'claim_type','other','evidence_status','discovered','curator_disposition','pending',
      'geographic_scope','Test only','content_hash',repeat('a',64)));
  if claim_record->>'created_by' <> curator::text then raise exception 'claim actor not recorded'; end if;

  link_record := public.mz09_link_claim_source(curator,
    '{"claim_id":"MZ-CLM-TEST-9001","claim_version":1,"source_id":"MZ09-TEST-SOURCE","access_level":"full_text","supports_claim":true}'::jsonb);
  if link_record->>'source_id' <> 'MZ09-TEST-SOURCE' then raise exception 'source linking failed'; end if;

  reviewer_record := public.mz09_register_reviewer(curator,
    jsonb_build_object('auth_user_id',reviewer_user,'display_name','Temporary MZ09 reviewer',
      'credentials','Automated integration test only','expertise_domains',jsonb_build_array('test')));
  if reviewer_record->>'auth_user_id' <> reviewer_user::text then raise exception 'reviewer registration failed'; end if;

  review_record := public.mz09_submit_review(reviewer_user,
    jsonb_build_object('claim_id','MZ-CLM-TEST-9001','claim_version',1,
      'decision','unresolved','rationale','Automated integration test; this is not an expert decision.',
      'independence_declared',true,'claim_content_hash',repeat('a',64),'reviewed_at',now()));
  if review_record->>'decision' <> 'unresolved' then raise exception 'review submission failed'; end if;

  begin
    update l4_governance.review_events
      set rationale='must be immutable'
      where review_event_id=(review_record->>'review_event_id')::uuid;
  exception when sqlstate '55000' then blocked := true;
  end;
  if not blocked then raise exception 'review event append-only guard failed'; end if;

  if has_function_privilege('anon','public.mz09_create_claim(uuid,jsonb)','execute') then
    raise exception 'anon can execute privileged RPC';
  end if;
  if has_function_privilege('authenticated','public.mz09_create_claim(uuid,jsonb)','execute') then
    raise exception 'authenticated can execute privileged RPC';
  end if;
  if not has_function_privilege('service_role','public.mz09_create_claim(uuid,jsonb)','execute') then
    raise exception 'service_role cannot execute privileged RPC';
  end if;
end $$;
rollback;
