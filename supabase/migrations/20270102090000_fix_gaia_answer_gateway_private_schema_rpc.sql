-- Repair GAIAGPT answer-governance access to the private gaia_intelligence schema.
-- Keep the schema unexposed; allow only the backend service_role to execute this narrowly scoped RPC.

create or replace function public.gaia_gateway_evaluate_and_record(
  p_actor_id uuid,
  p_session_id text,
  p_message_id text,
  p_channel text,
  p_domain text,
  p_risk text,
  p_signals jsonb,
  p_question text,
  p_answer text,
  p_candidates jsonb,
  p_processing_version text
) returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_eligible_count integer := 0;
  v_expert_hold boolean;
  v_evidence_hold boolean;
  v_gate_action text;
  v_gate_reason text;
  v_consent boolean := false;
  v_event jsonb := null;
begin
  if p_actor_id is null or p_channel not in ('text','voice')
     or p_domain not in ('aquaculture','veterinary','climate','agriculture','agricultural_economics','general')
     or p_risk not in ('low','moderate','high','critical') then
    raise exception 'invalid gateway input';
  end if;

  if p_domain <> 'general' then
    select count(distinct c.knowledge_release_id)::integer into v_eligible_count
    from gaia_intelligence.gaia_brain_knowledge_chunks c
    join gaia_intelligence.gaia_brain_knowledge_releases r
      on r.id = c.knowledge_release_id
    where r.farmer_guidance_eligible = true
      and r.retired_at is null
      and c.farmer_guidance_eligible = true
      and c.claim_domain = p_domain;
  end if;

  v_expert_hold := p_risk in ('high','critical');
  v_evidence_hold := p_domain <> 'general' and v_eligible_count = 0;
  v_gate_action := case when v_expert_hold then 'hold_for_expert_review'
    when v_evidence_hold then 'hold_for_evidence_review'
    else 'allow_unverified_draft' end;
  v_gate_reason := case when v_expert_hold then
    'High-risk or critical advice is withheld pending independent expert review; the generated draft is retained only in the restricted intake record.'
    when v_evidence_hold then
    'Domain-specific agricultural guidance is withheld because no active farmer-guidance-eligible knowledge release was found for the classified domain.'
    when v_eligible_count > 0 then
    'The answer may be shown only as unverified information. Eligible knowledge exists in this domain, but no claim-level support check has been performed.'
    else 'This general-information answer is explicitly unverified; no eligible domain knowledge was identified.' end;

  select coalesce(c.research_training,false) and coalesce(c.voice_research,false)
    and c.consented_at is not null and c.withdrawn_at is null
    into v_consent
  from public.gaia_data_consent c where c.user_id = p_actor_id;

  if coalesce(v_consent,false) then
    insert into gaia_intelligence.gaia_answer_intake_events(
      actor_id, session_id, message_id, channel, domain, risk_level, risk_signals,
      question_text, original_answer, candidate_claims, eligible_release_count,
      gate_action, gate_reason, processing_version
    ) values (
      p_actor_id, p_session_id, p_message_id, p_channel, p_domain, p_risk, p_signals,
      p_question, p_answer, p_candidates, v_eligible_count,
      v_gate_action, v_gate_reason, p_processing_version
    ) returning jsonb_build_object('id',id,'created_at',created_at,'expires_at',expires_at)
      into v_event;
  end if;

  return jsonb_build_object(
    'eligible_release_count',v_eligible_count,
    'gate_action',v_gate_action,
    'gate_reason',v_gate_reason,
    'research_consent',coalesce(v_consent,false),
    'event',v_event
  );
end;
$function$;

revoke all on function public.gaia_gateway_evaluate_and_record(uuid,text,text,text,text,text,jsonb,text,text,jsonb,text) from public;
revoke all on function public.gaia_gateway_evaluate_and_record(uuid,text,text,text,text,text,jsonb,text,text,jsonb,text) from anon;
revoke all on function public.gaia_gateway_evaluate_and_record(uuid,text,text,text,text,text,jsonb,text,text,jsonb,text) from authenticated;
grant execute on function public.gaia_gateway_evaluate_and_record(uuid,text,text,text,text,text,jsonb,text,text,jsonb,text) to service_role;
