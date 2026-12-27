-- Prevent the admin review RPC from returning full NIN/BVN values.
ALTER FUNCTION public.admin_farmer_verification_detail(uuid)
  RENAME TO _admin_farmer_verification_detail_raw;

REVOKE ALL ON FUNCTION public._admin_farmer_verification_detail_raw(uuid)
  FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.admin_farmer_verification_detail(p_farmer_id uuid)
RETURNS json
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_result jsonb;
  v_identity jsonb;
  v_verification jsonb;
  v_nin text;
  v_bvn text;
  v_id_number text;
  v_id_type text;
BEGIN
  IF NOT public.is_admin() THEN
    RAISE EXCEPTION 'admin only';
  END IF;

  v_result := public._admin_farmer_verification_detail_raw(p_farmer_id)::jsonb;
  IF v_result IS NULL THEN RETURN NULL; END IF;

  v_identity := COALESCE(v_result->'identity', '{}'::jsonb);
  v_nin := v_identity->>'nin';
  v_bvn := v_identity->>'bvn';

  IF v_nin IS NOT NULL THEN
    v_identity := jsonb_set(v_identity, '{nin}',
      to_jsonb(CASE WHEN length(v_nin) > 4 THEN repeat('*', length(v_nin)-4) || right(v_nin,4) ELSE repeat('*',length(v_nin)) END));
  END IF;
  IF v_bvn IS NOT NULL THEN
    v_identity := jsonb_set(v_identity, '{bvn}',
      to_jsonb(CASE WHEN length(v_bvn) > 4 THEN repeat('*', length(v_bvn)-4) || right(v_bvn,4) ELSE repeat('*',length(v_bvn)) END));
  END IF;
  v_result := jsonb_set(v_result, '{identity}', v_identity, true);

  v_verification := COALESCE(v_result->'verification', '{}'::jsonb);
  v_id_type := COALESCE(v_verification->>'id_type', '');
  v_id_number := v_verification->>'id_number';
  IF v_id_number IS NOT NULL AND v_id_type ~* '(nin|bvn|national.?id)' THEN
    v_verification := jsonb_set(v_verification, '{id_number}',
      to_jsonb(CASE WHEN length(v_id_number) > 4 THEN repeat('*', length(v_id_number)-4) || right(v_id_number,4) ELSE repeat('*',length(v_id_number)) END));
  END IF;
  v_result := jsonb_set(v_result, '{verification}', v_verification, true);
  RETURN v_result::json;
END;
$$;

REVOKE ALL ON FUNCTION public.admin_farmer_verification_detail(uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.admin_farmer_verification_detail(uuid) TO authenticated;
