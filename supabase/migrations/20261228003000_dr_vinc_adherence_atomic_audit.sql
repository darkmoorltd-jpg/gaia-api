-- Atomic write + audit RPCs for Dr. Vinc adherence records.
create or replace function public.create_clinical_adherence_task(p_task jsonb,p_actor_uid uuid,p_actor_role text)
returns jsonb language plpgsql security invoker set search_path = ''
as $$
declare v_row public.clinical_adherence_tasks;
begin
 insert into public.clinical_adherence_tasks(care_plan_id,patient_user_id,clinician_user_id,intervention_index,title,instruction,cadence,weekday,starts_on,ends_on,status)
 values((p_task->>'care_plan_id')::uuid,(p_task->>'patient_user_id')::uuid,(p_task->>'clinician_user_id')::uuid,(p_task->>'intervention_index')::integer,p_task->>'title',p_task->>'instruction',p_task->>'cadence',nullif(p_task->>'weekday','')::smallint,(p_task->>'starts_on')::date,nullif(p_task->>'ends_on','')::date,'active') returning * into v_row;
 insert into public.clinical_adherence_audit(task_id,actor_user_id,actor_role,action,details)
 values(v_row.id,p_actor_uid,p_actor_role,'task_created',jsonb_build_object('care_plan_id',v_row.care_plan_id,'intervention_index',v_row.intervention_index,'cadence',v_row.cadence,'starts_on',v_row.starts_on,'ends_on',v_row.ends_on));
 return to_jsonb(v_row);
end; $$;
create or replace function public.record_clinical_adherence_entry(p_task_id uuid,p_patient_uid uuid,p_entry_date date,p_status text,p_note text)
returns jsonb language plpgsql security invoker set search_path = ''
as $$
declare v_row public.clinical_adherence_entries;
begin
 insert into public.clinical_adherence_entries(task_id,patient_user_id,entry_date,status,patient_note)
 values(p_task_id,p_patient_uid,p_entry_date,p_status,left(coalesce(p_note,''),1000)) returning * into v_row;
 insert into public.clinical_adherence_audit(task_id,entry_id,actor_user_id,actor_role,action,details)
 values(p_task_id,v_row.id,p_patient_uid,'patient',case when p_status='completed' then 'entry_completed' else 'entry_skipped' end,jsonb_build_object('entry_date',p_entry_date));
 return to_jsonb(v_row);
end; $$;
revoke all on function public.create_clinical_adherence_task(jsonb,uuid,text) from public,anon,authenticated;
revoke all on function public.record_clinical_adherence_entry(uuid,uuid,date,text,text) from public,anon,authenticated;
grant execute on function public.create_clinical_adherence_task(jsonb,uuid,text) to service_role;
grant execute on function public.record_clinical_adherence_entry(uuid,uuid,date,text,text) to service_role;
