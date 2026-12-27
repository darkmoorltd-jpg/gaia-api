do $$
declare v_def text;
begin
  select pg_get_functiondef('public.admin_ndfr_metrics()'::regprocedure) into v_def;
  v_def := replace(
    v_def,
    '''with_consent'', (select count(*) from public.user_profiles where ndpa_consent = true),',
    '''with_consent'', (select count(*) from public.user_profiles where ndpa_notice_acknowledged = true),
    ''notice_acknowledged'', (select count(*) from public.user_profiles where ndpa_notice_acknowledged = true),'
  );
  execute v_def;
end $$;