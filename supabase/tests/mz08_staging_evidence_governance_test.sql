-- MZ-08 staging verification. Run in a transaction; all fixture rows roll back.
begin;
do $$
declare reviewer uuid; event_id uuid; blocked boolean := false; n integer;
begin
  insert into l4_governance.sources(source_id,title,source_type,access_level)
  values ('MZ08-TEST-SOURCE','MZ08 test source','primary_research','full_text');
  insert into l4_governance.claims(claim_id,claim_version,crop_key,claim_text,claim_type,evidence_status,curator_disposition,geographic_scope,content_hash)
  values ('MZ-TEST-0001',1,'maize','Temporary MZ08 schema verification claim only.','other','source_located','pending','test scope','test-hash');
  insert into l4_governance.claim_sources(claim_id,claim_version,source_id,access_level,supports_claim)
  values ('MZ-TEST-0001',1,'MZ08-TEST-SOURCE','full_text',true);
  insert into l4_governance.reviewers(display_name,credentials,expertise_domains)
  values ('Temporary test reviewer','Automated test identity',array['test']) returning reviewer_id into reviewer;
  insert into l4_governance.review_events(claim_id,claim_version,reviewer_id,reviewer_role,decision,rationale,independence_declared,claim_content_hash,reviewed_at)
  values ('MZ-TEST-0001',1,reviewer,'test_only','unresolved','Automated test only; not a scientific review.',false,'test-hash',now())
  returning review_event_id into event_id;
  begin
    update l4_governance.review_events set rationale='mutation must fail' where review_event_id=event_id;
  exception when sqlstate '55000' then blocked := true;
  end;
  if not blocked then raise exception 'review_events append-only trigger failed'; end if;
  select count(*) into n from l4_governance.audit_events
    where table_name in ('sources','claims','claim_sources','reviewers');
  if n < 4 then raise exception 'audit triggers failed; expected >=4 events, got %',n; end if;
  if not has_schema_privilege('anon','l4_governance','usage') then null;
  else raise exception 'anon unexpectedly has governance schema usage'; end if;
  if has_table_privilege('authenticated','l4_governance.claims','select') then
    raise exception 'authenticated unexpectedly has claims SELECT';
  end if;
  if not has_table_privilege('service_role','l4_governance.claims','insert') then
    raise exception 'service_role lacks claims INSERT';
  end if;
end $$;
rollback;
