-- Bootstrap the explicitly designated initial Global Identity Platform Super Admin.
-- The target is resolved by verified Auth email; no UUID is hardcoded.
do $$
declare
  v_user_id uuid;
begin
  select id into v_user_id
  from auth.users
  where lower(email) = lower('darkmoorltd@gmail.com')
  order by created_at asc
  limit 1;

  if v_user_id is null then
    raise exception 'Designated Platform Super Admin account darkmoorltd@gmail.com does not exist';
  end if;

  insert into public.user_roles (
    user_id, role, granted_by, granted_at, expires_at, is_active, notes
  )
  values (
    v_user_id, 'super_admin', null, now(), null, true,
    'Initial Platform Super Admin bootstrap explicitly designated by the platform owner.'
  )
  on conflict (user_id, role) do nothing;
end $$;
