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
GRANT SELECT, INSERT ON public.identity_onboarding_review_actions TO service_role;
GRANT USAGE, SELECT ON SEQUENCE public.identity_onboarding_review_actions_id_seq TO service_role;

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
