-- Durable, append-only reviewer workflow events for evidence requests and escalations.
CREATE TABLE IF NOT EXISTS public.identity_onboarding_review_actions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id uuid NOT NULL REFERENCES public.identity_onboarding_cases(id) ON DELETE RESTRICT,
  actor_user_id uuid NOT NULL,
  actor_role text NOT NULL CHECK (actor_role IN ('reviewer','ministry','admin','applicant','system')),
  action_type text NOT NULL CHECK (action_type IN (
    'evidence_requested','evidence_response_submitted','escalated_to_admin',
    'admin_review_opened','admin_decision_recorded'
  )),
  reason_code text NOT NULL CHECK (reason_code ~ '^[A-Z0-9_.-]{3,64}$'),
  message text,
  requested_document_types text[] NOT NULL DEFAULT '{}',
  related_document_ids uuid[] NOT NULL DEFAULT '{}',
  correlation_id uuid NOT NULL DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT identity_review_action_message_length CHECK (message IS NULL OR length(message) <= 2000),
  CONSTRAINT identity_review_action_types_length CHECK (cardinality(requested_document_types) <= 20),
  CONSTRAINT identity_review_action_docs_length CHECK (cardinality(related_document_ids) <= 50)
);

CREATE INDEX IF NOT EXISTS idx_identity_review_actions_case_created
  ON public.identity_onboarding_review_actions(case_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_identity_review_actions_type_created
  ON public.identity_onboarding_review_actions(action_type, created_at DESC);

ALTER TABLE public.identity_onboarding_review_actions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.identity_onboarding_review_actions FROM PUBLIC, anon, authenticated;
REVOKE ALL ON public.identity_onboarding_review_actions FROM service_role;
GRANT SELECT, INSERT ON public.identity_onboarding_review_actions TO service_role;

CREATE OR REPLACE FUNCTION public.reject_identity_review_action_mutation()
RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
  RAISE EXCEPTION 'IDENTITY_REVIEW_ACTIONS_APPEND_ONLY' USING ERRCODE='42501';
END;
$$;

DROP TRIGGER IF EXISTS identity_review_actions_immutable ON public.identity_onboarding_review_actions;
CREATE TRIGGER identity_review_actions_immutable
BEFORE UPDATE OR DELETE ON public.identity_onboarding_review_actions
FOR EACH ROW EXECUTE FUNCTION public.reject_identity_review_action_mutation();

COMMENT ON TABLE public.identity_onboarding_review_actions IS
  'Append-only evidence request, applicant response, escalation and admin workflow events. Contains no raw identity numbers or document bytes.';

-- Final Country Admin decisions require a reviewer recommendation or explicit escalation,
-- and must satisfy the latest requested-evidence gate.
CREATE OR REPLACE FUNCTION public.admin_decide_identity_case(
  p_case_id uuid, p_decision text, p_reason_code text, p_notes text DEFAULT NULL
)
RETURNS public.identity_onboarding_cases
LANGUAGE plpgsql SECURITY DEFINER
SET search_path TO 'pg_catalog', 'public', 'auth'
AS $function$
DECLARE
  v_actor uuid := auth.uid();
  v_case public.identity_onboarding_cases;
  v_country char(2);
  v_from_status text;
  v_latest_request uuid;
  v_requested_types text[];
BEGIN
  IF v_actor IS NULL THEN RAISE EXCEPTION 'IDENTITY_ADMIN_AUTH_REQUIRED' USING errcode='42501'; END IF;
  IF p_decision NOT IN ('approved','rejected') THEN RAISE EXCEPTION 'IDENTITY_ADMIN_DECISION_INVALID' USING errcode='22023'; END IF;
  IF p_reason_code IS NULL OR p_reason_code !~ '^[A-Z0-9_.-]{3,64}$' THEN RAISE EXCEPTION 'IDENTITY_ADMIN_REASON_CODE_REQUIRED' USING errcode='22023'; END IF;
  IF p_notes IS NOT NULL AND length(p_notes)>2000 THEN RAISE EXCEPTION 'IDENTITY_ADMIN_NOTES_TOO_LONG' USING errcode='22023'; END IF;

  SELECT * INTO v_case FROM public.identity_onboarding_cases WHERE id=p_case_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'IDENTITY_CASE_NOT_FOUND' USING errcode='P0002'; END IF;
  v_from_status := v_case.status;
  v_country := coalesce(v_case.operating_country_code,v_case.residence_country_code);

  IF NOT EXISTS (SELECT 1 FROM public.identity_onboarding_admin_assignments a
    WHERE a.admin_user_id=v_actor AND a.country_code=v_country AND a.active=true AND a.revoked_at IS NULL)
    THEN RAISE EXCEPTION 'IDENTITY_COUNTRY_ADMIN_REQUIRED' USING errcode='42501'; END IF;
  IF v_case.user_id=v_actor THEN RAISE EXCEPTION 'IDENTITY_ADMIN_SELF_APPROVAL_FORBIDDEN' USING errcode='42501'; END IF;
  IF v_case.status NOT IN ('manual_review','ministry_review','verification_pending') THEN
    RAISE EXCEPTION 'IDENTITY_CASE_NOT_READY_FOR_ADMIN_DECISION' USING errcode='23514'; END IF;

  IF NOT EXISTS (SELECT 1 FROM public.identity_onboarding_recommendations r WHERE r.case_id=p_case_id)
     AND NOT EXISTS (SELECT 1 FROM public.identity_onboarding_review_actions a
       WHERE a.case_id=p_case_id AND a.action_type='escalated_to_admin') THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_RECOMMENDATION_OR_ESCALATION_REQUIRED' USING errcode='23514';
  END IF;

  SELECT id, requested_document_types INTO v_latest_request
  FROM public.identity_onboarding_review_actions
  WHERE case_id=p_case_id AND action_type='evidence_requested'
  ORDER BY created_at DESC LIMIT 1;

  IF v_latest_request IS NOT NULL THEN
    SELECT requested_document_types INTO v_requested_types
    FROM public.identity_onboarding_review_actions WHERE id=v_latest_request;
    IF EXISTS (
      SELECT 1 FROM unnest(v_requested_types) requested_type
      WHERE NOT EXISTS (
        SELECT 1 FROM public.identity_onboarding_documents d
        WHERE d.case_id=p_case_id AND d.document_type=requested_type
          AND d.status IN ('scan_clean','accepted')
      )
    ) THEN RAISE EXCEPTION 'IDENTITY_REQUESTED_EVIDENCE_NOT_CLEARED' USING errcode='23514'; END IF;
  END IF;

  IF p_decision='approved' AND EXISTS (
    SELECT 1 FROM public.identity_onboarding_documents d
    WHERE d.case_id=p_case_id AND d.status NOT IN ('scan_clean','accepted')
  ) THEN RAISE EXCEPTION 'IDENTITY_CASE_HAS_UNCLEARED_DOCUMENTS' USING errcode='23514'; END IF;

  IF p_decision='approved' AND NOT EXISTS (
    SELECT 1 FROM public.identity_verification_attempts a
    WHERE a.case_id=p_case_id AND a.subject_user_id=v_case.user_id
      AND a.country_code=v_country AND a.status='verified' AND a.completed_at IS NOT NULL
  ) THEN RAISE EXCEPTION 'IDENTITY_VERIFICATION_NOT_PASSED' USING errcode='23514'; END IF;

  UPDATE public.identity_onboarding_cases
  SET status=p_decision, decision_by=v_actor, decision_at=now(),
      decision_reason_code=p_reason_code, decision_notes=p_notes, updated_at=now()
  WHERE id=p_case_id RETURNING * INTO v_case;

  INSERT INTO public.identity_onboarding_audit
    (case_id,actor_user_id,actor_type,action,from_status,to_status,metadata)
  VALUES (p_case_id,v_actor,'admin','admin_final_decision',v_from_status,p_decision,
          jsonb_build_object('reason_code',p_reason_code));

  INSERT INTO public.identity_onboarding_review_actions
    (case_id,actor_user_id,actor_role,action_type,reason_code,message)
  VALUES (p_case_id,v_actor,'admin','admin_decision_recorded',p_reason_code,p_notes);
  RETURN v_case;
END;
$function$;

-- Caller-JWT reviewer RPCs enforce jurisdiction scope and write immutable review events atomically.
CREATE OR REPLACE FUNCTION public.identity_reviewer_record_workflow_action(
  p_case_id uuid, p_action_type text, p_reason_code text, p_message text,
  p_requested_document_types text[] DEFAULT '{}'
)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER
SET search_path TO 'pg_catalog','public','auth'
AS $function$
DECLARE
  v_actor uuid := auth.uid();
  v_case public.identity_onboarding_cases;
  v_country char(2);
  v_role text;
  v_action public.identity_onboarding_review_actions;
BEGIN
  IF v_actor IS NULL THEN RAISE EXCEPTION 'IDENTITY_REVIEW_AUTH_REQUIRED' USING errcode='42501'; END IF;
  IF p_action_type NOT IN ('evidence_requested','escalated_to_admin') THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_ACTION_INVALID' USING errcode='22023'; END IF;
  IF p_reason_code IS NULL OR p_reason_code !~ '^[A-Z0-9_.-]{3,64}$' THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_REASON_REQUIRED' USING errcode='22023'; END IF;
  IF p_message IS NULL OR length(p_message)<3 OR length(p_message)>2000 THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_MESSAGE_INVALID' USING errcode='22023'; END IF;
  IF p_action_type='evidence_requested' AND
    (coalesce(cardinality(p_requested_document_types),0)<1 OR cardinality(p_requested_document_types)>20) THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_DOCUMENT_TYPES_REQUIRED' USING errcode='22023'; END IF;
  IF p_action_type='escalated_to_admin' AND coalesce(cardinality(p_requested_document_types),0)>0 THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_ESCALATION_TYPES_NOT_ALLOWED' USING errcode='22023'; END IF;
  IF EXISTS (SELECT 1 FROM unnest(coalesce(p_requested_document_types,'{}')) x
    WHERE x NOT IN ('government_id_front','government_id_back','proof_of_address',
                    'business_registration','farmer_evidence','agent_credential','other')) THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_DOCUMENT_TYPE_INVALID' USING errcode='22023'; END IF;

  SELECT * INTO v_case FROM public.identity_onboarding_cases WHERE id=p_case_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'IDENTITY_CASE_NOT_FOUND' USING errcode='P0002'; END IF;
  v_country := coalesce(v_case.operating_country_code,v_case.residence_country_code);
  IF v_case.user_id=v_actor THEN RAISE EXCEPTION 'IDENTITY_REVIEW_SELF_REVIEW_FORBIDDEN' USING errcode='42501'; END IF;
  IF v_case.status NOT IN ('manual_review','ministry_review','verification_pending') THEN
    RAISE EXCEPTION 'IDENTITY_CASE_NOT_OPEN_FOR_REVIEW' USING errcode='23514'; END IF;
  SELECT a.reviewer_role INTO v_role FROM public.identity_onboarding_reviewer_assignments a
  WHERE a.reviewer_user_id=v_actor AND a.country_code=v_country
    AND a.active=true AND a.revoked_at IS NULL
    AND a.reviewer_role IN ('reviewer','ministry')
  ORDER BY CASE WHEN a.reviewer_role='ministry' THEN 0 ELSE 1 END LIMIT 1;
  IF v_role IS NULL THEN RAISE EXCEPTION 'IDENTITY_COUNTRY_REVIEWER_REQUIRED' USING errcode='42501'; END IF;

  INSERT INTO public.identity_onboarding_review_actions
    (case_id,actor_user_id,actor_role,action_type,reason_code,message,requested_document_types)
  VALUES (p_case_id,v_actor,v_role,p_action_type,p_reason_code,p_message,
          coalesce(p_requested_document_types,'{}')) RETURNING * INTO v_action;
  INSERT INTO public.identity_onboarding_audit
    (case_id,actor_user_id,actor_type,action,from_status,to_status,metadata)
  VALUES (p_case_id,v_actor,v_role,
    CASE WHEN p_action_type='evidence_requested' THEN 'identity_evidence_requested'
         ELSE 'identity_case_escalated_to_admin' END,
    v_case.status,v_case.status,
    jsonb_build_object('review_action_id',v_action.id,'reason_code',p_reason_code,
                       'requested_document_types',coalesce(p_requested_document_types,'{}')));
  RETURN to_jsonb(v_action);
END;
$function$;

CREATE OR REPLACE FUNCTION public.identity_reviewer_submit_recommendation(
  p_case_id uuid, p_recommendation text, p_reason_code text,
  p_notes text DEFAULT NULL, p_evidence_document_ids uuid[] DEFAULT '{}'
)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER
SET search_path TO 'pg_catalog','public','auth'
AS $function$
DECLARE
  v_actor uuid := auth.uid();
  v_case public.identity_onboarding_cases;
  v_country char(2);
  v_role text;
  v_recommendation public.identity_onboarding_recommendations;
BEGIN
  IF v_actor IS NULL THEN RAISE EXCEPTION 'IDENTITY_REVIEW_AUTH_REQUIRED' USING errcode='42501'; END IF;
  IF p_recommendation NOT IN ('recommend_approval','recommend_rejection') THEN
    RAISE EXCEPTION 'IDENTITY_RECOMMENDATION_INVALID' USING errcode='22023'; END IF;
  IF p_reason_code IS NULL OR p_reason_code !~ '^[A-Z0-9_.-]{3,64}$' THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_REASON_REQUIRED' USING errcode='22023'; END IF;
  IF p_notes IS NOT NULL AND length(p_notes)>2000 THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_NOTES_TOO_LONG' USING errcode='22023'; END IF;
  IF coalesce(cardinality(p_evidence_document_ids),0)>20 THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_TOO_MANY_EVIDENCE_DOCUMENTS' USING errcode='22023'; END IF;

  SELECT * INTO v_case FROM public.identity_onboarding_cases WHERE id=p_case_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'IDENTITY_CASE_NOT_FOUND' USING errcode='P0002'; END IF;
  v_country := coalesce(v_case.operating_country_code,v_case.residence_country_code);
  IF v_case.user_id=v_actor THEN RAISE EXCEPTION 'IDENTITY_REVIEW_SELF_REVIEW_FORBIDDEN' USING errcode='42501'; END IF;
  IF v_case.status NOT IN ('manual_review','ministry_review','verification_pending') THEN
    RAISE EXCEPTION 'IDENTITY_CASE_NOT_OPEN_FOR_REVIEW' USING errcode='23514'; END IF;
  SELECT a.reviewer_role INTO v_role FROM public.identity_onboarding_reviewer_assignments a
  WHERE a.reviewer_user_id=v_actor AND a.country_code=v_country
    AND a.active=true AND a.revoked_at IS NULL
    AND a.reviewer_role IN ('reviewer','ministry')
  ORDER BY CASE WHEN a.reviewer_role='ministry' THEN 0 ELSE 1 END LIMIT 1;
  IF v_role IS NULL THEN RAISE EXCEPTION 'IDENTITY_COUNTRY_REVIEWER_REQUIRED' USING errcode='42501'; END IF;

  IF cardinality(coalesce(p_evidence_document_ids,'{}'))>0 AND (
    SELECT count(*) FROM public.identity_onboarding_documents d
    WHERE d.case_id=p_case_id AND d.id=ANY(p_evidence_document_ids)
      AND d.status IN ('scan_clean','accepted')
  ) <> cardinality(p_evidence_document_ids) THEN
    RAISE EXCEPTION 'IDENTITY_REVIEW_EVIDENCE_NOT_CLEARED' USING errcode='23514'; END IF;

  INSERT INTO public.identity_onboarding_recommendations
    (case_id,reviewer_user_id,country_code,recommendation,reason_code,notes,evidence_document_ids)
  VALUES (p_case_id,v_actor,v_country,p_recommendation,p_reason_code,p_notes,
          coalesce(p_evidence_document_ids,'{}')) RETURNING * INTO v_recommendation;
  INSERT INTO public.identity_onboarding_audit
    (case_id,actor_user_id,actor_type,action,from_status,to_status,metadata)
  VALUES (p_case_id,v_actor,v_role,'reviewer_recommendation_submitted',
    v_case.status,v_case.status,
    jsonb_build_object('recommendation_id',v_recommendation.id,
                       'recommendation',p_recommendation,'reason_code',p_reason_code));
  RETURN to_jsonb(v_recommendation);
END;
$function$;

REVOKE ALL ON FUNCTION public.identity_reviewer_record_workflow_action(uuid,text,text,text,text[]) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.identity_reviewer_record_workflow_action(uuid,text,text,text,text[]) TO authenticated;
REVOKE ALL ON FUNCTION public.identity_reviewer_submit_recommendation(uuid,text,text,text,uuid[]) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.identity_reviewer_submit_recommendation(uuid,text,text,text,uuid[]) TO authenticated;
