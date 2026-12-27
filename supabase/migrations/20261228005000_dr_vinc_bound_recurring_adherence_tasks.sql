-- Require an explicit end date for recurring schedules to prevent indefinite tasks.
alter table public.clinical_adherence_tasks add constraint clinical_adherence_recurring_end_date_required check (cadence = 'once' or ends_on is not null);
