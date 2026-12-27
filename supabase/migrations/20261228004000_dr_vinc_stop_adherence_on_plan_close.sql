-- Stop recurring adherence schedules when the linked care plan closes.
create or replace function public.stop_adherence_tasks_when_care_plan_closes()
returns trigger language plpgsql security invoker set search_path = ''
as $$
declare v_task record;
declare v_actor_role text;
begin
 if new.status in ('completed','cancelled') and old.status is distinct from new.status then
  v_actor_role := case when new.updated_by_role in ('clinician','clinical_admin') then new.updated_by_role else 'system' end;
  for v_task in
   update public.clinical_adherence_tasks set status='cancelled',updated_at=now()
   where care_plan_id=new.id and status='active' returning id
  loop
   insert into public.clinical_adherence_audit(task_id,actor_user_id,actor_role,action,details)
   values(v_task.id,coalesce(new.updated_by,new.clinician_user_id),v_actor_role,'task_cancelled',
    jsonb_build_object('reason','linked_care_plan_'||new.status));
  end loop;
 end if;
 return new;
end; $$;
drop trigger if exists trg_stop_adherence_tasks_on_plan_close on public.clinical_care_plans;
create trigger trg_stop_adherence_tasks_on_plan_close after update of status on public.clinical_care_plans
for each row execute function public.stop_adherence_tasks_when_care_plan_closes();
revoke all on function public.stop_adherence_tasks_when_care_plan_closes() from public,anon,authenticated;
grant execute on function public.stop_adherence_tasks_when_care_plan_closes() to service_role;
