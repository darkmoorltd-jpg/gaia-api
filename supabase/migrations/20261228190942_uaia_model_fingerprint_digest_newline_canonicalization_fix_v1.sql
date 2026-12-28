ALTER TABLE public.gaia_specialist_observations
  DROP CONSTRAINT gaia_specialist_observations_model_fingerprint_digest_chk;

ALTER TABLE public.gaia_specialist_observations
  ADD CONSTRAINT gaia_specialist_observations_model_fingerprint_digest_chk
  CHECK (
    model_provenance = '{}'::jsonb
    OR model_provenance->>'status' = 'unverifiable'
    OR (
      model_provenance->>'status' = 'verified'
      AND model_provenance->>'fingerprint_algorithm' = 'sha256-canonical-lines-v1'
      AND specialist_version = 'sha256:' || encode(
        digest(
          convert_to(
            concat_ws(
              chr(10),
              model_provenance->>'provider',
              model_provenance->>'model_id',
              model_provenance->>'artifact_sha256',
              model_provenance->>'config_version'
            ),
            'UTF8'
          ),
          'sha256'
        ),
        'hex'
      )
    )
  );
