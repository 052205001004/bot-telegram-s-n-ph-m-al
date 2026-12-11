begin;

-- Owner-only, redacted queue for services the shop fulfils manually.
create function public.admin_list_manual_service_jobs()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'order_id', j.order_id,
    'state', j.state,
    'order_state', o.state,
    'sales_channel', o.sales_channel,
    'amount_vnd', o.amount_vnd,
    'created_at', j.created_at,
    'updated_at', j.updated_at,
    'items', (select coalesce(jsonb_agg(jsonb_build_object(
      'sku', i.sku_snapshot, 'title', i.title_snapshot, 'quantity', i.quantity
    ) order by i.sku_snapshot), '[]'::jsonb)
    from public.web_store_order_items i where i.order_id = j.order_id)
  ) order by j.created_at desc), '[]'::jsonb)
  from (
    select order_id,state,created_at,updated_at
    from public.web_store_manual_service_jobs
    order by created_at desc limit 100
  ) j join public.web_store_orders o on o.id = j.order_id;
$$;

create function public.admin_set_manual_service_state(
  p_request_key uuid,p_actor_telegram_id bigint,p_order_id uuid,p_state text
)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  job public.web_store_manual_service_jobs%rowtype;
  current_order_state text;
  new_order_state text;
  fulfillment_state_value text;
  hash_value text;
  old_hash text;
  old_result jsonb;
  result_value jsonb;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id <= 0
     or p_order_id is null or p_state is null or p_state not in
       ('owner_processing','awaiting_customer','completed','rejected','review') then
    return jsonb_build_object('status','invalid_request');
  end if;

  perform pg_advisory_xact_lock(hashtextextended(p_request_key::text,0));
  hash_value := encode(extensions.digest(jsonb_build_object('order_id',p_order_id,'state',p_state)::text,'sha256'),'hex');
  select request_hash,result into old_hash,old_result
    from public.web_store_admin_mutations where request_key=p_request_key for update;
  if found then
    if old_hash <> hash_value then return jsonb_build_object('status','idempotency_conflict'); end if;
    return old_result || jsonb_build_object('status','replayed');
  end if;

  select * into job from public.web_store_manual_service_jobs where order_id=p_order_id for update;
  if not found then return jsonb_build_object('status','not_found'); end if;
  select state into current_order_state from public.web_store_orders where id=p_order_id for update;
  if not found or current_order_state not in ('waiting_owner','owner_processing','awaiting_customer','review') then
    return jsonb_build_object('status','invalid_transition');
  end if;
  if job.state in ('completed','rejected') then
    if job.state <> p_state then return jsonb_build_object('status','invalid_transition'); end if;
    result_value := jsonb_build_object('status','unchanged','order_id',p_order_id,'state',job.state);
  else
    if (job.state='waiting_owner' and p_state not in ('owner_processing','rejected','review'))
       or (job.state='owner_processing' and p_state not in ('awaiting_customer','completed','rejected','review'))
       or (job.state='awaiting_customer' and p_state not in ('owner_processing','completed','rejected','review'))
       or (job.state='review' and p_state not in ('owner_processing','rejected')) then
      return jsonb_build_object('status','invalid_transition');
    end if;
    new_order_state := case p_state
      when 'completed' then 'manual_completed'
      when 'rejected' then 'manual_rejected'
      else p_state end;
    fulfillment_state_value := case p_state
      when 'completed' then 'manual_completed'
      when 'rejected' then 'manual_rejected'
      when 'review' then 'review'
      else 'waiting_owner' end;

    update public.web_store_manual_service_jobs
      set state=p_state,updated_at=now(),completed_at=case when p_state='completed' then now() else null end
      where order_id=p_order_id;
    update public.web_store_orders
      set state=new_order_state,updated_at=now(),fulfilled_at=case when p_state='completed' then now() else fulfilled_at end
      where id=p_order_id;
    update public.web_store_fulfillment_jobs set state=fulfillment_state_value,updated_at=now()
      where order_id=p_order_id and mode='MOCK';
    result_value := jsonb_build_object('status','updated','order_id',p_order_id,'state',p_state,'order_state',new_order_state);
  end if;

  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,hash_value,result_value);
  return result_value;
end;
$$;

revoke all on function public.admin_list_manual_service_jobs(),
  public.admin_set_manual_service_state(uuid,bigint,uuid,text) from public,anon,authenticated;
grant execute on function public.admin_list_manual_service_jobs(),
  public.admin_set_manual_service_state(uuid,bigint,uuid,text) to service_role;

commit;
