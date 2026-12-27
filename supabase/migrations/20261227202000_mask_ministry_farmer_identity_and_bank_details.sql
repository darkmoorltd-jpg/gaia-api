do $$
declare v_def text;
begin
  select pg_get_functiondef('public.ministry_farmer_full_profile(uuid)'::regprocedure) into v_def;
  v_def := replace(v_def,
    '''nin'', v_farmer.nin,',
    '''nin'', case when v_farmer.nin is null then null else repeat(''*'', greatest(length(regexp_replace(v_farmer.nin, ''[^0-9]'', '''', ''g''))-4,0)) || right(regexp_replace(v_farmer.nin, ''[^0-9]'', '''', ''g''),4) end,');
  v_def := replace(v_def,
    '''bvn'', v_farmer.bvn,',
    '''bvn'', case when v_farmer.bvn is null then null else repeat(''*'', greatest(length(regexp_replace(v_farmer.bvn, ''[^0-9]'', '''', ''g''))-4,0)) || right(regexp_replace(v_farmer.bvn, ''[^0-9]'', '''', ''g''),4) end,');
  v_def := replace(v_def,
    '''account_number'', v_farmer.bank_account_number',
    '''account_number'', case when v_farmer.bank_account_number is null then null else repeat(''*'', greatest(length(regexp_replace(v_farmer.bank_account_number, ''[^0-9]'', '''', ''g''))-4,0)) || right(regexp_replace(v_farmer.bank_account_number, ''[^0-9]'', '''', ''g''),4) end');
  v_def := replace(v_def, '''id_image_url'', v_verification.id_image_url,', '''id_image_url'', null,');
  v_def := replace(v_def, '''selfie_url'', v_verification.selfie_url', '''selfie_url'', null');
  execute v_def;

  select pg_get_functiondef('public.ministry_lookup_farmer(text)'::regprocedure) into v_def;
  v_def := replace(v_def,
    'fr.nin, fr.nin_verified',
    'case when fr.nin is null then null else repeat(''*'', greatest(length(regexp_replace(fr.nin, ''[^0-9]'', '''', ''g''))-4,0)) || right(regexp_replace(fr.nin, ''[^0-9]'', '''', ''g''),4) end as nin, fr.nin_verified');
  execute v_def;
end $$;