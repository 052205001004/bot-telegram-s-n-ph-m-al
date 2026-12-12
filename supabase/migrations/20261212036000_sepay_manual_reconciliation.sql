begin;

-- The legacy WEB checkout RPC predates the hybrid source column and relies on
-- its SUPPLIER_API default. Capture the current catalog source for every new
-- order line so shared WEB/Telegram payment handlers see a truthful snapshot.
create function public.set_web_store_order_item_source_snapshot()
returns trigger language plpgsql security definer set search_path='' as $$
declare current_source text;
begin
  select source_type into current_source from public.web_store_products where id=new.product_id for share;
  if not found then raise exception 'web_store_order_item_product_missing'; end if;
  new.source_type:=current_source;
  return new;
end;
$$;
create trigger web_store_order_item_source_snapshot
before insert on public.web_store_order_items
for each row execute function public.set_web_store_order_item_source_snapshot();
revoke all on function public.set_web_store_order_item_source_snapshot() from public,anon,authenticated;

create function public.admin_list_sepay_reconciliation()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'transaction_id',e.transaction_id,'reference',e.reference,'amount_vnd',e.amount_vnd,
    'gateway',e.gateway,'transfer_type',e.transfer_type,'transaction_at',e.transaction_at,
    'account_last4',e.account_last4,'bank_reference',e.bank_reference,'reason',e.reason,
    'order_id',i.order_id,'manual_match_allowed',e.reason in ('missing_reference','unknown_reference'),
    'created_at',e.created_at
  ) order by e.created_at desc),'[]'::jsonb)
  from (select * from public.web_store_payment_events where outcome='review' order by created_at desc limit 100) e
  left join public.web_store_payment_intents i on i.reference=e.reference;
$$;

create function public.admin_reconcile_sepay_payment(
  p_request_key uuid,p_actor_telegram_id bigint,p_transaction_id bigint,p_order_id uuid,p_note text
) returns jsonb language plpgsql security definer set search_path='' as $$
declare request_hash text; prior public.web_store_admin_mutations%rowtype;
  e public.web_store_payment_events%rowtype; i public.web_store_payment_intents%rowtype;
  o public.web_store_orders%rowtype; x record; result_value jsonb; capacity_ok boolean:=true;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0 or p_transaction_id is null
     or p_transaction_id<=0 or p_order_id is null or p_note is null or length(p_note) not between 1 and 500 then
    return jsonb_build_object('status','invalid_request'); end if;
  if not exists(select 1 from public.web_store_settings where singleton and checkout_enabled) then
    return jsonb_build_object('status','checkout_disabled'); end if;
  request_hash:=encode(extensions.digest(jsonb_build_object('action','sepay_reconcile','transaction_id',p_transaction_id,
    'order_id',p_order_id,'note',p_note)::text,'sha256'),'hex');
  select * into prior from public.web_store_admin_mutations where request_key=p_request_key;
  if found then return case when prior.request_hash=request_hash then prior.result
    else jsonb_build_object('status','idempotency_conflict') end; end if;
  select * into e from public.web_store_payment_events where transaction_id=p_transaction_id for update;
  if not found then return jsonb_build_object('status','not_found'); end if;
  if e.outcome<>'review' or e.reason not in ('missing_reference','unknown_reference')
     or e.gateway<>'OCB' or lower(e.transfer_type)<>'in' or e.transaction_at is null then return jsonb_build_object('status','not_eligible'); end if;
  select * into i from public.web_store_payment_intents where order_id=p_order_id for update;
  if not found then return jsonb_build_object('status','order_not_found'); end if;
  if i.status not in ('pending','expired') then return jsonb_build_object('status','order_not_payable'); end if;
  select * into o from public.web_store_orders where id=p_order_id for update;
  if o.state not in ('pending_payment','expired') then return jsonb_build_object('status','order_not_payable'); end if;
  if e.amount_vnd<>i.amount_vnd then return jsonb_build_object('status','amount_mismatch'); end if;
  if e.transaction_at<i.created_at then return jsonb_build_object('status','transaction_before_intent'); end if;
  if exists(select 1 from public.web_store_financial_ledger where order_id=o.id and entry_type='customer_payment') then
    return jsonb_build_object('status','already_paid'); end if;
  for x in select item.product_id,sum(item.quantity)::integer as quantity,item.source_type,product.source_type as current_source_type,
      product.stock_on_hand,product.stock_reserved,product.active,product.show_website,product.show_telegram,product.quantity_limit
    from public.web_store_order_items item join public.web_store_products product on product.id=item.product_id
    where item.order_id=o.id group by item.product_id,item.source_type,product.source_type,product.stock_on_hand,
      product.stock_reserved,product.active,product.show_website,product.show_telegram,product.quantity_limit order by item.product_id
  loop
    perform 1 from public.web_store_products where id=x.product_id for update;
    if not x.active or x.source_type is distinct from x.current_source_type
       or (o.channel='TELEGRAM' and not x.show_telegram) or (o.channel='WEB' and not x.show_website)
       or x.quantity>x.quantity_limit or (x.source_type<>'MANUAL_SERVICE' and (
         (o.state='pending_payment' and x.stock_reserved<x.quantity)
         or (o.state='expired' and x.stock_on_hand-x.stock_reserved<x.quantity))) then capacity_ok:=false; end if;
    if x.source_type='LOCAL_INVENTORY' and
       (select count(*) from public.web_store_mock_inventory inv where inv.product_id=x.product_id and inv.state='available')
         <x.stock_reserved+(case when o.state='expired' then x.quantity else 0 end) then capacity_ok:=false; end if;
  end loop;
  if not capacity_ok then return jsonb_build_object('status','capacity_unavailable'); end if;
  if o.state='expired' then
    update public.web_store_products product set stock_reserved=product.stock_reserved+item.quantity,updated_at=now()
      from (select product_id,sum(quantity)::integer quantity from public.web_store_order_items where order_id=o.id group by product_id) item
      where product.id=item.product_id;
    update public.web_store_orders set state='pending_payment',updated_at=now() where id=o.id and state='expired';
  end if;
  update public.web_store_orders set state='paid',paid_at=e.transaction_at,updated_at=now() where id=o.id and state='pending_payment';
  update public.web_store_payment_intents set status='confirmed',confirmed_at=now() where id=i.id and status in ('pending','expired');
  update public.web_store_payment_events set outcome='confirmed',reason='manual_reconciled' where id=e.id and outcome='review';
  insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,currency,idempotency_key)
    values(o.id,'customer_payment',e.amount_vnd,'VND','sepay:'||e.transaction_id::text) on conflict(idempotency_key) do nothing;
  insert into public.web_store_fulfillment_jobs(order_id,state,mode) values(o.id,'pending','MOCK') on conflict(order_id) do nothing;
  insert into public.web_store_review_events(order_id,payment_event_id,reason,details)
    values(o.id,e.id,'manual_reconciliation_accepted',jsonb_build_object('actor_telegram_id',p_actor_telegram_id,'note',p_note));
  result_value:=jsonb_build_object('status','reconciled','transaction_id',p_transaction_id,'order_id',o.id);
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,request_hash,result_value);
  return result_value;
end;
$$;

revoke all on function public.admin_list_sepay_reconciliation(),
  public.admin_reconcile_sepay_payment(uuid,bigint,bigint,uuid,text) from public,anon,authenticated;
grant execute on function public.admin_list_sepay_reconciliation(),
  public.admin_reconcile_sepay_payment(uuid,bigint,bigint,uuid,text) to service_role;

commit;
