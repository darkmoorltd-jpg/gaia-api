create or replace function public.bioid_create_liveness_session(p_farmer_id uuid,p_challenge_sequence jsonb,p_nonce_hash_hex text,p_issued_at timestamptz,p_expires_at timestamptz,p_consent_version text,p_consented_at timestamptz)
returns table(id uuid,status text,expires_at timestamptz,request_id uuid)
language plpgsql security definer set search_path = '' as $$
declare recent_sessions integer;
begin
 if p_farmer_id is null then raise exception 'farmer required'; end if;
 if p_consent_version is null or length(trim(p_consent_version))=0 or length(p_consent_version)>80 then raise exception 'valid consent version required'; end if;
 if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-fA-F]{64}$' then raise exception 'nonce hash must be 32-byte SHA-256 hex'; end if;
 if p_expires_at<=p_issued_at or p_expires_at>p_issued_at+interval '2 minutes' or p_issued_at>now()+interval '30 seconds' or p_expires_at<=now() then raise exception 'invalid session expiry'; end if;
 if jsonb_typeof(p_challenge_sequence)<>'array' or jsonb_array_length(p_challenge_sequence) not between 2 and 4
 or exists(select 1 from jsonb_array_elements_text(p_challenge_sequence) v where v not in ('turn_head_left','turn_head_right','blink')) then raise exception 'invalid challenge sequence'; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_farmer_id::text,731904));
 select count(*)::integer into recent_sessions from bioid_private.liveness_sessions s where s.farmer_id=p_farmer_id and s.issued_at>now()-interval '10 minutes';
 if recent_sessions>=5 then raise exception 'liveness session issuance rate limit exceeded'; end if;
 return query insert into bioid_private.liveness_sessions(farmer_id,status,challenge_sequence,nonce_hash,attempt_count,max_attempts,issued_at,expires_at,consent_version,consented_at)
 values(p_farmer_id,'issued',p_challenge_sequence,decode(p_nonce_hash_hex,'hex'),0,3,p_issued_at,p_expires_at,p_consent_version,p_consented_at)
 returning bioid_private.liveness_sessions.id,bioid_private.liveness_sessions.status,bioid_private.liveness_sessions.expires_at,bioid_private.liveness_sessions.request_id;
end; $$;
create or replace function public.bioid_consume_liveness_attempt(p_session_id uuid,p_farmer_id uuid,p_now timestamptz)
returns table(allowed boolean,session_status text,attempts_remaining integer,expires_at timestamptz)
language plpgsql security definer set search_path = '' as $$
declare s bioid_private.liveness_sessions%rowtype;
begin
 select * into s from bioid_private.liveness_sessions where id=p_session_id and farmer_id=p_farmer_id for update;
 if not found then return query select false,'not_found'::text,0,null::timestamptz; return; end if;
 if s.status<>'issued' or s.expires_at<=p_now then
  if s.status='issued' and s.expires_at<=p_now then update bioid_private.liveness_sessions set status='expired' where id=s.id; end if;
  return query select false,case when s.expires_at<=p_now and s.status='issued' then 'expired' else s.status end,greatest(0,s.max_attempts-s.attempt_count)::integer,s.expires_at; return;
 end if;
 if s.attempt_count>=s.max_attempts then update bioid_private.liveness_sessions set status='failed' where id=s.id; return query select false,'failed'::text,0,s.expires_at; return; end if;
 update bioid_private.liveness_sessions set attempt_count=attempt_count+1 where id=s.id returning * into s;
 return query select true,s.status,greatest(0,s.max_attempts-s.attempt_count)::integer,s.expires_at;
end; $$;
revoke all on function public.bioid_create_liveness_session(uuid,jsonb,text,timestamptz,timestamptz,text,timestamptz) from public,anon,authenticated;
grant execute on function public.bioid_create_liveness_session(uuid,jsonb,text,timestamptz,timestamptz,text,timestamptz) to service_role;
revoke all on function public.bioid_consume_liveness_attempt(uuid,uuid,timestamptz) from public,anon,authenticated;
grant execute on function public.bioid_consume_liveness_attempt(uuid,uuid,timestamptz) to service_role;