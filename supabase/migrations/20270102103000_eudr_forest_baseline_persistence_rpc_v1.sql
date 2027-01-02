alter table public.eudr_forest_baseline_assessments
  drop constraint if exists eudr_forest_baseline_assessments_status_check;
alter table public.eudr_forest_baseline_assessments
  add constraint eudr_forest_baseline_assessments_status_check
  check (status in ('screened','incomplete_coverage','no_valid_data','unclassified_values','failed'));

create or replace function public.persist_eudr_forest_baseline_assessment(
  p_batch_id uuid,
  p_farm_id uuid,
  p_owner_id uuid,
  p_dataset_version text,
  p_source_uri text,
  p_source_sha256_hex text,
  p_geometry_sha256_hex text,
  p_processing_version text,
  p_status text,
  p_result_payload jsonb,
  p_evidence_metadata jsonb
) returns uuid
language plpgsql
security invoker
set search_path = public, pg_temp
as $$
declare
  v_assessment_id uuid;
begin
  if p_status not in ('screened','incomplete_coverage','no_valid_data','unclassified_values','failed') then
    raise exception 'Unsupported EUDR baseline status';
  end if;
  if p_result_payload is null or jsonb_typeof(p_result_payload) <> 'object' then
    raise exception 'Baseline result payload must be a JSON object';
  end if;
  if p_evidence_metadata is null or jsonb_typeof(p_evidence_metadata) <> 'object' then
    raise exception 'Baseline evidence metadata must be a JSON object';
  end if;

  insert into public.eudr_forest_baseline_assessments (
    batch_id, farm_id, owner_id, dataset_name, dataset_version,
    source_uri, source_sha256_hex, geometry_sha256_hex,
    processing_version, status, legal_status, result_payload
  ) values (
    p_batch_id, p_farm_id, p_owner_id, 'JRC GFC2020', p_dataset_version,
    p_source_uri, p_source_sha256_hex, p_geometry_sha256_hex,
    p_processing_version, p_status, 'NOT_ASSESSED', p_result_payload
  )
  returning id into v_assessment_id;

  insert into public.eudr_forest_baseline_evidence (
    assessment_id, evidence_type, source_name, source_version, source_uri,
    source_sha256_hex, geometry_sha256_hex, metadata
  ) values (
    v_assessment_id, 'jrc_forest_cover_2020', 'European Commission Joint Research Centre',
    p_dataset_version, p_source_uri, p_source_sha256_hex, p_geometry_sha256_hex,
    p_evidence_metadata
  );

  return v_assessment_id;
end;
$$;

revoke all on function public.persist_eudr_forest_baseline_assessment(
  uuid,uuid,uuid,text,text,text,text,text,text,jsonb,jsonb
) from public, anon, authenticated;
grant execute on function public.persist_eudr_forest_baseline_assessment(
  uuid,uuid,uuid,text,text,text,text,text,text,jsonb,jsonb
) to service_role;
