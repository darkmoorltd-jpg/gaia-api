-- Require the production Google Play licensing verdict at the database boundary.
create or replace function public.bioid_record_android_attestation(
  p_session_id uuid, p_farmer_id uuid, p_nonce_hash_hex text,
  p_token_digest_hex text, p_request_hash text, p_package_name text,
  p_certificate_sha256_digest text, p_app_recognition_verdict text,
  p_device_recognition_verdict text[], p_app_licensing_verdict text,
  p_provider_timestamp_ms bigint
)
returns table(attestation_id uuid, session_id uuid, verified_at timestamptz)
language plpgsql security definer set search_path = ''
as $$
declare
  v_session bioid_private.liveness_sessions%rowtype;
  v_id uuid;
  v_verified_at timestamptz;
begin
  if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-f]{64}$'
     or p_token_digest_hex is null or p_token_digest_hex !~ '^[0-9a-f]{64}$'
     or p_request_hash is null or length(p_request_hash) <> 43
     or p_package_name is null or p_certificate_sha256_digest is null
     or p_app_recognition_verdict is distinct from 'PLAY_RECOGNIZED'
     or p_app_licensing_verdict is distinct from 'LICENSED'
     or not ('MEETS_DEVICE_INTEGRITY' = any(coalesce(p_device_recognition_verdict, array[]::text[]))) then
    return;
  end if;
  select * into v_session from bioid_private.liveness_sessions s
  where s.id = p_session_id and s.farmer_id = p_farmer_id
    and s.nonce_hash = decode(p_nonce_hash_hex, 'hex')
    and s.status = 'issued' and s.expires_at > now()
  for update;
  if not found then return; end if;
  insert into bioid_private.android_attestations (
    session_id, farmer_id, token_digest, request_hash, package_name,
    certificate_sha256_digest, app_recognition_verdict,
    device_recognition_verdict, app_licensing_verdict, provider_timestamp_ms
  ) values (
    p_session_id, p_farmer_id, decode(p_token_digest_hex, 'hex'), p_request_hash,
    p_package_name, p_certificate_sha256_digest, p_app_recognition_verdict,
    coalesce(p_device_recognition_verdict, array[]::text[]), p_app_licensing_verdict,
    p_provider_timestamp_ms
  ) on conflict do nothing
  returning id, bioid_private.android_attestations.verified_at into v_id, v_verified_at;
  if v_id is null then return; end if;
  return query select v_id, p_session_id, v_verified_at;
end;
$$;
revoke all on function public.bioid_record_android_attestation(uuid,uuid,text,text,text,text,text,text,text[],text,bigint) from public, anon, authenticated;
grant execute on function public.bioid_record_android_attestation(uuid,uuid,text,text,text,text,text,text,text[],text,bigint) to service_role;
