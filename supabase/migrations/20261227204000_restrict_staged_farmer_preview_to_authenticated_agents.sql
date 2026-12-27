revoke all on function public.preview_staged_farmer(text) from public, anon;
grant execute on function public.preview_staged_farmer(text) to authenticated, service_role;