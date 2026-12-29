-- Link verification evidence to the exact onboarding case it evaluates.
-- Existing rows remain unlinked; no historical association is guessed.
ALTER TABLE public.identity_verification_attempts
  ADD COLUMN IF NOT EXISTS case_id uuid;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'identity_verification_attempts_case_id_fkey'
      AND conrelid = 'public.identity_verification_attempts'::regclass
  ) THEN
    ALTER TABLE public.identity_verification_attempts
      ADD CONSTRAINT identity_verification_attempts_case_id_fkey
      FOREIGN KEY (case_id)
      REFERENCES public.identity_onboarding_cases(id)
      ON DELETE RESTRICT;
  END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_identity_verification_attempts_case_status
  ON public.identity_verification_attempts(case_id, status, completed_at DESC)
  WHERE case_id IS NOT NULL;

CREATE OR REPLACE FUNCTION public.admin_decide_identity_case(
  p_case_id uuid,
  p_decision text,
  p_reason_code text,
  p_notes text DEFAULT NULL
)
RETURNS public.identity_onboarding_cases
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO 'pg_catalog', 'public', 'auth'
AS $function$
DECLARE
  v_actor uuid := auth.uid();
  v_case public.identity_onboarding_cases;
  v_country char(2);
  v_from_status text;
BEGIN
  IF v_actor IS NULL THEN
    RAISE EXCEPTION 'IDENTITY_ADMIN_AUTH_REQUIRED' USING errcode='42501';
  END IF;
  IF p_decision NOT IN ('approved','rejected') THEN
    RAISE EXCEPTION 'IDENTITY_ADMIN_DECISION_INVALID' USING errcode='22023';
  END IF;
  IF p_reason_code IS NULL OR p_reason_code !~ '^[A-Z0-9_.-]{3,64}$' THEN
    RAISE EXCEPTION 'IDENTITY_ADMIN_REASON_CODE_REQUIRED' USING errcode='22023';
  END IF;
  IF p_notes IS NOT NULL AND length(p_notes)>2000 THEN
    RAISE EXCEPTION 'IDENTITY_ADMIN_NOTES_TOO_LONG' USING errcode='22023';
  END IF;

  SELECT * INTO v_case FROM public.identity_onboarding_cases
  WHERE id=p_case_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'IDENTITY_CASE_NOT_FOUND' USING errcode='P0002';
  END IF;

  v_from_status := v_case.status;
  v_country := coalesce(v_case.operating_country_code,v_case.residence_country_code);

  IF NOT EXISTS (
    SELECT 1 FROM public.identity_onboarding_admin_assignments a
    WHERE a.admin_user_id=v_actor AND a.country_code=v_country
      AND a.active=true AND a.revoked_at IS NULL
  ) THEN
    RAISE EXCEPTION 'IDENTITY_COUNTRY_ADMIN_REQUIRED' USING errcode='42501';
  END IF;
  IF v_case.user_id=v_actor THEN
    RAISE EXCEPTION 'IDENTITY_ADMIN_SELF_APPROVAL_FORBIDDEN' USING errcode='42501';
  END IF;
  IF v_case.status NOT IN ('manual_review','ministry_review','verification_pending') THEN
    RAISE EXCEPTION 'IDENTITY_CASE_NOT_READY_FOR_ADMIN_DECISION' USING errcode='23514';
  END IF;

  IF p_decision='approved' AND EXISTS (
    SELECT 1 FROM public.identity_onboarding_documents d
    WHERE d.case_id=p_case_id AND d.status NOT IN ('scan_clean','accepted')
  ) THEN
    RAISE EXCEPTION 'IDENTITY_CASE_HAS_UNCLEARED_DOCUMENTS' USING errcode='23514';
  END IF;

  IF p_decision='approved' AND NOT EXISTS (
    SELECT 1 FROM public.identity_verification_attempts a
    WHERE a.case_id=p_case_id
      AND a.subject_user_id=v_case.user_id
      AND a.country_code=v_country
      AND a.status='verified'
      AND a.completed_at IS NOT NULL
  ) THEN
    RAISE EXCEPTION 'IDENTITY_VERIFICATION_NOT_PASSED' USING errcode='23514';
  END IF;

  UPDATE public.identity_onboarding_cases
  SET status=p_decision, decision_by=v_actor, decision_at=now(),
      decision_reason_code=p_reason_code, decision_notes=p_notes,
      updated_at=now()
  WHERE id=p_case_id RETURNING * INTO v_case;

  INSERT INTO public.identity_onboarding_audit
    (case_id,actor_user_id,actor_type,action,from_status,to_status,metadata)
  VALUES
    (p_case_id,v_actor,'admin','admin_final_decision',v_from_status,p_decision,
     jsonb_build_object('reason_code',p_reason_code));
  RETURN v_case;
END;
$function$;

COMMENT ON COLUMN public.identity_verification_attempts.case_id IS
  'Exact identity onboarding case evaluated by this attempt; null only for non-onboarding verification flows.';
