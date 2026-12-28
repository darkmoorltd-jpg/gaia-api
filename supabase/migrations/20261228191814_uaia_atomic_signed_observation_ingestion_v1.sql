CREATE OR REPLACE FUNCTION public.uaia_ingest_signed_specialist_observation(
  p_receipt_id uuid,
  p_user_id uuid,
  p_case_id uuid,
  p_evidence_id uuid,
  p_specialist_id text,
  p_expires_at timestamptz,
  p_observation jsonb
) RETURNS jsonb
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = public, pg_temp
AS $$
DECLARE v_row public.gaia_specialist_observations%ROWTYPE;
BEGIN
  IF p_specialist_id NOT IN ('CropID', 'WeedID') THEN RAISE EXCEPTION 'Unsupported UAIA specialist'; END IF;
  IF (p_observation->>'case_id')::uuid <> p_case_id
     OR (p_observation->>'owner_user_id')::uuid <> p_user_id
     OR p_observation->>'specialist_id' <> p_specialist_id
     OR NOT (p_observation->'evidence_ids' @> jsonb_build_array(p_evidence_id::text)) THEN
    RAISE EXCEPTION 'Observation payload does not match signed receipt claims';
  END IF;
  INSERT INTO public.gaia_inference_receipts(receipt_id,user_id,case_id,evidence_id,specialist_id,expires_at)
  VALUES(p_receipt_id,p_user_id,p_case_id,p_evidence_id,p_specialist_id,p_expires_at);
  INSERT INTO public.gaia_specialist_observations(
    case_id,owner_user_id,domain,specialist_id,specialist_version,model_provenance,status,
    predictions,evidence_ids,confirmation,limitations,provider_metadata,observed_at
  ) VALUES (
    p_case_id,p_user_id,p_observation->>'domain',p_specialist_id,
    NULLIF(p_observation->>'specialist_version',''),
    COALESCE(p_observation->'model_provenance','{}'::jsonb),p_observation->>'status',
    COALESCE(p_observation->'predictions','[]'::jsonb),COALESCE(p_observation->'evidence_ids','[]'::jsonb),
    COALESCE(p_observation->>'confirmation','specialist_model_candidate'),
    COALESCE(p_observation->'limitations','[]'::jsonb),COALESCE(p_observation->'provider_metadata','{}'::jsonb),
    COALESCE(NULLIF(p_observation->>'observed_at','')::timestamptz,now())
  ) RETURNING * INTO v_row;
  RETURN to_jsonb(v_row);
END;
$$;
REVOKE ALL ON FUNCTION public.uaia_ingest_signed_specialist_observation(uuid,uuid,uuid,uuid,text,timestamptz,jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.uaia_ingest_signed_specialist_observation(uuid,uuid,uuid,uuid,text,timestamptz,jsonb) TO service_role;
