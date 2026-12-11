begin;

drop function if exists public.admin_set_manual_service_state(uuid,bigint,uuid,text);
drop function if exists public.admin_list_manual_service_jobs();

commit;
