-- UAIA Gate 3.5.4: immutable model provenance for field specialist observations.
-- Legacy rows retain '{}' provenance and their old aliases, but are not eligible
-- for strict longitudinal comparisons in the mobile comparison engine.

ALTER TABLE public.gaia_specialist_observations
  ADD COLUMN IF NOT EXISTS model_provenance jsonb NOT NULL DEFAULT '{}'::jsonb;

ALTER TABLE public.gaia_specialist_observations
  ADD CONSTRAINT gaia_specialist_observations_model_provenance_object_chk
  CHECK (jsonb_typeof(model_provenance) = 'object');

ALTER TABLE public.gaia_specialist_observations
  ADD CONSTRAINT gaia_specialist_observations_model_provenance_integrity_chk
  CHECK (
    model_provenance = '{}'::jsonb
    OR (
      model_provenance->>'status' = 'verified'
      AND specialist_version ~ '^sha256:[0-9a-f]{64}$'
      AND model_provenance->>'fingerprint' = specialist_version
      AND model_provenance->>'artifact_sha256' ~ '^[0-9a-f]{64}$'
      AND NULLIF(model_provenance->>'config_version', '') IS NOT NULL
      AND NULLIF(model_provenance->>'provider', '') IS NOT NULL
      AND NULLIF(model_provenance->>'model_id', '') IS NOT NULL
    )
    OR (
      model_provenance->>'status' = 'unverifiable'
      AND specialist_version IS NULL
    )
  );

CREATE INDEX IF NOT EXISTS gaia_specialist_observations_model_fingerprint_idx
  ON public.gaia_specialist_observations (specialist_version)
  WHERE specialist_version IS NOT NULL;
