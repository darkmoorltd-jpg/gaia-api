revoke all on function public.meet_admin_pending() from public, anon;
grant execute on function public.meet_admin_pending() to authenticated, service_role;
revoke all on function public.weedid_admin_stats() from public, anon;
grant execute on function public.weedid_admin_stats() to authenticated, service_role;