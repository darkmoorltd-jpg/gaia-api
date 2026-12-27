create or replace function public.enforce_verified_farmer_nin()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare v_proof_id uuid;
begin
  if new.nin is null or length(regexp_replace(new.nin, '[^0-9]', '', 'g')) <> 11 then
    raise exception 'A valid 11-digit NIN is required before farmer registration' using errcode='23514';
  end if;
  if new.bvn is null or length(regexp_replace(new.bvn, '[^0-9]', '', 'g')) <> 11 then
    raise exception 'A valid 11-digit BVN is mandatory before farmer registration' using errcode='23514';
  end if;
  if new.nin_verified is distinct from true then
    raise exception 'NIN verification is mandatory before farmer registration' using errcode='23514';
  end if;
  select p.id into v_proof_id
  from public.farmer_nin_verification_proofs p
  where p.nin = regexp_replace(new.nin, '[^0-9]', '', 'g')
    and p.agent_id = new.registered_by_agent
    and p.verified_at <= now() and p.expires_at > now()
  order by p.verified_at desc
  limit 1;
  if v_proof_id is null then
    raise exception 'No current server-verified NIN proof exists for this agent and farmer' using errcode='23514';
  end if;
  delete from public.farmer_nin_verification_proofs where id = v_proof_id;
  return new;
end;
$$;
revoke all on function public.enforce_verified_farmer_nin() from public, anon, authenticated, service_role;