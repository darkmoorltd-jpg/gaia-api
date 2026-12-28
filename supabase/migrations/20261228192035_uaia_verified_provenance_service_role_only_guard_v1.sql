CREATE OR REPLACE FUNCTION public.uaia_reject_client_verified_observation()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v_request_role text;
BEGIN
  v_request_role := current_setting('request.jwt.claim.role', true);
  IF NEW.model_provenance->>'status' = 'verified'
     AND COALESCE(v_request_role, current_user) <> 'service_role' THEN
    RAISE EXCEPTION 'Verified specialist provenance must be ingested through the trusted UAIA API';
  END IF;
  RETURN NEW;
END;
$$;