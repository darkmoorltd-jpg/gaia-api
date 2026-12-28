CREATE TABLE IF NOT EXISTS public.gaia_inference_receipts (
  receipt_id uuid PRIMARY KEY,
  user_id uuid NOT NULL,
  case_id uuid NOT NULL REFERENCES public.gaia_field_cases(id) ON DELETE CASCADE,
  evidence_id uuid NOT NULL REFERENCES public.gaia_field_evidence(id) ON DELETE CASCADE,
  specialist_id text NOT NULL CHECK (specialist_id IN ('CropID', 'WeedID')),
  expires_at timestamptz NOT NULL,
  consumed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS gaia_inference_receipts_case_idx ON public.gaia_inference_receipts(case_id, consumed_at DESC);
ALTER TABLE public.gaia_inference_receipts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.gaia_inference_receipts FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.gaia_inference_receipts TO service_role;
CREATE OR REPLACE FUNCTION public.uaia_reject_client_verified_observation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF auth.uid() IS NOT NULL AND NEW.model_provenance->>'status' = 'verified' THEN
    RAISE EXCEPTION 'Verified specialist provenance must be ingested through the trusted UAIA API';
  END IF;
  RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS uaia_reject_client_verified_observation ON public.gaia_specialist_observations;
CREATE TRIGGER uaia_reject_client_verified_observation
BEFORE INSERT OR UPDATE ON public.gaia_specialist_observations
FOR EACH ROW EXECUTE FUNCTION public.uaia_reject_client_verified_observation();
