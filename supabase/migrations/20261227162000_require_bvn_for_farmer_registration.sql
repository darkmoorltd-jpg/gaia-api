create or replace function public.enforce_verified_farmer_nin()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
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
  if not exists (
    select 1 from public.farmer_nin_verification_proofs p
    where p.nin = regexp_replace(new.nin, '[^0-9]', '', 'g')
      and p.agent_id = new.registered_by_agent
      and p.verified_at <= now() and p.expires_at > now()
  ) then
    raise exception 'No current server-verified NIN proof exists for this agent and farmer' using errcode='23514';
  end if;
  return new;
end;
$$;

create or replace function public.require_farmer_profile_bvn()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  if lower(coalesce(new.role, '')) = 'farmer'
     and (new.bvn is null or length(regexp_replace(new.bvn, '[^0-9]', '', 'g')) <> 11) then
    raise exception 'A valid 11-digit BVN is mandatory for farmer accounts' using errcode='23514';
  end if;
  return new;
end;
$$;

drop trigger if exists trg_require_farmer_profile_bvn on public.user_profiles;
create trigger trg_require_farmer_profile_bvn
before insert or update of role, bvn on public.user_profiles
for each row execute function public.require_farmer_profile_bvn();
