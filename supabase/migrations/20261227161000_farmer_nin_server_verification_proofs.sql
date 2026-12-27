create table if not exists public.farmer_nin_verification_proofs (
  id uuid primary key default gen_random_uuid(),
  nin text not null check (nin ~ '^[0-9]{11}$'),
  agent_id uuid not null,
  verified_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '15 minutes'),
  provider text not null default 'NIN verification provider'
);
alter table public.farmer_nin_verification_proofs enable row level security;
revoke all on public.farmer_nin_verification_proofs from anon, authenticated;
grant all on public.farmer_nin_verification_proofs to service_role;

create or replace function public.enforce_verified_farmer_nin()
returns trigger language plpgsql security definer set search_path=public as $$
begin
  if new.nin is null or length(regexp_replace(new.nin,'[^0-9]','','g')) <> 11 then
    raise exception 'A valid 11-digit NIN is required before farmer registration' using errcode='23514';
  end if;
  if new.nin_verified is distinct from true then
    raise exception 'NIN verification is mandatory before farmer registration' using errcode='23514';
  end if;
  if not exists (
    select 1 from public.farmer_nin_verification_proofs p
    where p.nin=regexp_replace(new.nin,'[^0-9]','','g')
      and p.agent_id=new.registered_by_agent
      and p.verified_at <= now() and p.expires_at > now()
  ) then
    raise exception 'No current server-verified NIN proof exists for this agent and farmer' using errcode='23514';
  end if;
  return new;
end; $$;