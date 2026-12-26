-- GAIA verified-source governance policy.
-- Apply to the GAIA Supabase project before running evidence extraction.

alter table gaia_knowledge.sources
  add column if not exists verification_status text not null default 'unverified',
  add column if not exists verification_method text,
  add column if not exists verification_notes text,
  add column if not exists verified_at timestamptz,
  add column if not exists verified_by uuid;

do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conrelid='gaia_knowledge.sources'::regclass
      and conname='sources_verification_status_check'
  ) then
    alter table gaia_knowledge.sources
      add constraint sources_verification_status_check
      check (verification_status in ('unverified','pending_review','verified','rejected','needs_reverification'));
  end if;
end $$;

create table if not exists gaia_knowledge.source_admissibility_policy (
  policy_key text primary key,
  policy_version text not null,
  source_tier text not null,
  accepted_source_types text[] not null default '{}',
  mandatory_checks jsonb not null default '[]'::jsonb,
  exclusions jsonb not null default '[]'::jsonb,
  operational_rule text not null,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

insert into gaia_knowledge.source_admissibility_policy
(policy_key,policy_version,source_tier,accepted_source_types,mandatory_checks,exclusions,operational_rule)
values
('international_animal_health_authority','1.0','tier_1',array['veterinary_manual','government_guideline','technical_report','reference'],
 '["Confirm official issuing body and official domain","Confirm exact document title and current edition/version","Confirm relevance to species, disease and jurisdiction","Capture page/section and exact supporting passage"]'::jsonb,
 '["Unverified mirrors","Superseded guidance without historical context","Claims outside document scope"]'::jsonb,
 'Prefer WOAH and equivalent official animal-health authorities for standards; not a substitute for study-specific evidence.'),
('intergovernmental_food_agriculture_authority','1.0','tier_1',array['technical_report','government_guideline','reference'],
 '["Confirm official FAO or equivalent institutional record","Confirm title, edition, date and document identity","Confirm relevance and preserve page/section provenance"]'::jsonb,
 '["Unverified copies","Undated extracts without a traceable publication record"]'::jsonb,
 'Use FAO and equivalent intergovernmental publications for husbandry, production and animal-health guidance within stated scope.'),
('government_veterinary_authority','1.0','tier_1',array['government_guideline','technical_report','veterinary_manual','reference'],
 '["Confirm government veterinary authority ownership","Confirm jurisdiction, publication date and current validity","Record jurisdiction-specific applicability"]'::jsonb,
 '["Unofficial reposts","Guidance applied outside jurisdiction without qualification"]'::jsonb,
 'Use national and regional veterinary authorities for surveillance, notification, laboratory and jurisdiction-specific guidance.'),
('peer_reviewed_primary_research','1.0','tier_2',array['peer_reviewed_paper'],
 '["Resolve DOI or PMID to publisher or bibliographic registry","Confirm title, authors, journal, year and publication status","Check retraction/correction status where available","Capture study design, sample size, host species, sample matrix and limitations","Preserve exact quotation and page/section"]'::jsonb,
 '["Retracted papers","Preprints presented as peer-reviewed","Unverifiable bibliographic metadata","Overgeneralisation beyond studied population"]'::jsonb,
 'Use peer-reviewed research for study-specific findings; distinguish in-vitro, experimental challenge and field evidence.'),
('established_veterinary_reference','1.0','tier_2',array['veterinary_manual','reference'],
 '["Confirm publisher identity and canonical article URL","Confirm article title, author/reviewer and last-reviewed or updated date where available","Check stated host species and scope","Preserve section-level provenance"]'::jsonb,
 '["Search snippets without article text","Unattributed copied text","Content with unclear veterinary editorial oversight"]'::jsonb,
 'Use established veterinary references as secondary synthesis, not sole support for novel diagnostic performance claims.')
on conflict (policy_key) do update set
 policy_version=excluded.policy_version, source_tier=excluded.source_tier,
 accepted_source_types=excluded.accepted_source_types, mandatory_checks=excluded.mandatory_checks,
 exclusions=excluded.exclusions, operational_rule=excluded.operational_rule,
 active=true, updated_at=now();

create or replace function gaia_knowledge.enforce_verified_source_for_claim()
returns trigger language plpgsql
set search_path = pg_catalog, gaia_knowledge
as $$
declare v_status text;
begin
  select verification_status into v_status
  from gaia_knowledge.sources where id = new.source_id;
  if v_status is distinct from 'verified' then
    raise exception 'Evidence claim rejected: source % is not verified (status=%)',
      new.source_id, coalesce(v_status,'missing');
  end if;
  return new;
end;
$$;

drop trigger if exists trg_evidence_claim_requires_verified_source on gaia_validation.evidence_claims;
create trigger trg_evidence_claim_requires_verified_source
before insert or update of source_id on gaia_validation.evidence_claims
for each row execute function gaia_knowledge.enforce_verified_source_for_claim();

revoke all on gaia_knowledge.source_admissibility_policy from public, anon, authenticated;
revoke all on function gaia_knowledge.enforce_verified_source_for_claim() from public, anon, authenticated;
