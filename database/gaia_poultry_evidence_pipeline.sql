-- GAIA Poultry Scientific Evidence Pipeline
-- Service-role-only source-scoped queue claiming. Does not approve extracted claims.

create or replace function public.claim_gaia_evidence_jobs_for_sources(
  p_source_ids uuid[],
  p_limit integer default 10
)
returns setof gaia_validation.evidence_extraction_jobs
language sql
security definer
set search_path = pg_catalog, public, gaia_validation
as $$
  with candidates as (
    select id
    from gaia_validation.evidence_extraction_jobs
    where status = 'queued'
      and source_id = any(coalesce(p_source_ids, array[]::uuid[]))
    order by created_at asc
    for update skip locked
    limit greatest(1, least(coalesce(p_limit, 10), 50))
  )
  update gaia_validation.evidence_extraction_jobs j
  set status = 'processing', error_message = null
  from candidates c
  where j.id = c.id
  returning j.*;
$$;

revoke all on function public.claim_gaia_evidence_jobs_for_sources(uuid[], integer)
  from public, anon, authenticated;
grant execute on function public.claim_gaia_evidence_jobs_for_sources(uuid[], integer)
  to service_role;
