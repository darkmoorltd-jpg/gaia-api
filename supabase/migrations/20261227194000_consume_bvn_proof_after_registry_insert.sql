create or replace function public.enforce_farmer_registry_bvn_proof()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare proof public.farmer_bvn_verification_proofs%rowtype;
begin
  if new.bvn is null or new.bvn !~ '^[0-9]{11}$' then
    raise exception 'A valid 11-digit BVN is required for farmer registration';
  end if;
  select * into proof
  from public.farmer_bvn_verification_proofs p
  where p.bvn = new.bvn
    and p.agent_id = new.registered_by_agent
    and p.expires_at > now()
    and p.verified_at <= now()
  order by p.verified_at desc
  limit 1;
  if not found then
    raise exception 'BVN verification proof missing or expired';
  end if;
  new.bvn_verified := true;
  new.bvn_verified_at := proof.verified_at;
  new.bvn_verification_provider := proof.provider;
  delete from public.farmer_bvn_verification_proofs where id = proof.id;
  return new;
end;
$$;
revoke all on function public.enforce_farmer_registry_bvn_proof() from public, anon, authenticated, service_role;