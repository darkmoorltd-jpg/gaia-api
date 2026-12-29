-- Harden the existing identity document bucket and support scanner queue lookups.
UPDATE storage.buckets
SET public = false,
    file_size_limit = 10485760,
    allowed_mime_types = ARRAY['application/pdf','image/jpeg','image/png','image/webp']::text[]
WHERE id = 'identity-onboarding-documents';

CREATE INDEX IF NOT EXISTS idx_identity_documents_quarantine_created
  ON public.identity_onboarding_documents(status, created_at)
  WHERE status IN ('quarantined','scan_pending');

COMMENT ON COLUMN public.identity_onboarding_documents.scan_engine IS
  'Scanner engine that produced the recorded malware scan outcome; null while quarantined.';
COMMENT ON COLUMN public.identity_onboarding_documents.scan_signature IS
  'Scanner protocol/signature version used for the malware scan; not a document signature.';
