CREATE OR REPLACE FUNCTION public.gaia_guard_specialist_observation_write()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO 'public', 'pg_temp'
AS $function$
DECLARE
  v_count integer;
BEGIN
  IF tg_op <> 'INSERT' THEN
    RAISE EXCEPTION 'Specialist observations are append-only' USING errcode='42501';
  END IF;

  -- Direct authenticated inserts remain owner-scoped. The trusted ingestion
  -- RPC is executable only by service_role after server-side receipt checks.
  IF COALESCE(auth.role(), '') <> 'service_role' THEN
    IF auth.uid() IS NULL OR new.owner_user_id <> auth.uid() THEN
      RAISE EXCEPTION 'Observation owner must be the authenticated user' USING errcode='42501';
    END IF;
  END IF;

  IF NOT (
    (new.domain = 'crop' AND new.specialist_id = 'CropID')
    OR
    (new.domain = 'weed' AND new.specialist_id = 'WeedID')
  ) THEN
    RAISE EXCEPTION 'Only currently verified CropID and WeedID observations may be persisted from field video'
      USING errcode='23514';
  END IF;

  SELECT count(*) INTO v_count
    FROM public.gaia_field_evidence e
    WHERE e.case_id = new.case_id
      AND e.owner_user_id = new.owner_user_id
      AND e.id = ANY(new.evidence_ids);

  IF v_count <> cardinality(new.evidence_ids) THEN
    RAISE EXCEPTION 'Every specialist observation must reference evidence in the same field case'
      USING errcode='23514';
  END IF;

  RETURN new;
END;
$function$;
