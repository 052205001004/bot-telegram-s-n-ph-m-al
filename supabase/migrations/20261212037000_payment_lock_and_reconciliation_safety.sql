begin;

-- Keep Telegram payment operations in the same lock order as invoice
-- preparation and order expiry: order, Stars intent, then product rows.
create or replace function public.telegram_stars_order_capacity(p_order_id uuid,p_order_state text)
returns boolean language plpgsql security definer set search_path='' as $$
declare x record; product_row public.web_store_products%rowtype; active_orders integer; capacity_ok boolean:=true;
begin
  if p_order_id is null or p_order_state not in ('pending_payment','expired') then return false; end if;
  for x in select product_id,sum(quantity)::integer as quantity,min(source_type) as source_type,
      count(distinct source_type)::integer as source_type_count
    from public.web_store_order_items where order_id=p_order_id group by product_id order by product_id
  loop
    select * into product_row from public.web_store_products where id=x.product_id for update;
    if not found then capacity_ok:=false; continue; end if;
    if x.source_type_count<>1 or not product_row.active or not product_row.show_telegram
       or product_row.publication_state<>'published' or product_row.source_type is distinct from x.source_type
       or x.quantity>product_row.quantity_limit then capacity_ok:=false; end if;
    if p_order_state='pending_payment' and product_row.stock_reserved<x.quantity then capacity_ok:=false; end if;
    if p_order_state='expired' and product_row.stock_on_hand-product_row.stock_reserved<x.quantity then capacity_ok:=false; end if;
    if product_row.source_type='LOCAL_INVENTORY' and
       (select count(*) from public.web_store_mock_inventory inv where inv.product_id=product_row.id and inv.state='available')
         < product_row.stock_reserved+(case when p_order_state='expired' then x.quantity else 0 end) then capacity_ok:=false; end if;
    if product_row.source_type='MANUAL_SERVICE' and product_row.manual_concurrency_limit is not null then
      select count(distinct active_order.id)::integer into active_orders
        from public.web_store_order_items active_item
        join public.web_store_orders active_order on active_order.id=active_item.order_id
        where active_item.product_id=product_row.id
          and active_order.state in ('pending_payment','paid','fulfilling','waiting_owner','owner_processing','awaiting_customer','review');
      if active_orders+(case when p_order_state='expired' then 1 else 0 end)>product_row.manual_concurrency_limit
        then capacity_ok:=false; end if;
    end if;
  end loop;
  return capacity_ok;
end;
$$;

create or replace function public.validate_telegram_stars_precheckout(
  p_customer_telegram_id bigint,p_query_id text,p_invoice_payload text,p_currency text,p_amount bigint
) returns jsonb language plpgsql security definer set search_path='' as $$
declare i public.telegram_stars_payment_intents%rowtype; o public.web_store_orders%rowtype; intent_id uuid;
begin
  if p_customer_telegram_id is null or p_customer_telegram_id<=0 or p_query_id is null or length(p_query_id) not between 1 and 256
     or p_invoice_payload is null or length(p_invoice_payload) not between 1 and 128 or p_currency is null
     or p_amount is null or p_amount<1 then return jsonb_build_object('status','invalid'); end if;
  if not exists(select 1 from public.web_store_settings where singleton and checkout_enabled) then
    return jsonb_build_object('status','disabled'); end if;
  select id into intent_id from public.telegram_stars_payment_intents where invoice_payload=p_invoice_payload;
  if not found then return jsonb_build_object('status','unknown_invoice'); end if;
  select * into o from public.web_store_orders where id=(select order_id from public.telegram_stars_payment_intents where id=intent_id)
    and channel='TELEGRAM' and telegram_chat_id=p_customer_telegram_id for update;
  if not found then return jsonb_build_object('status','wrong_owner'); end if;
  select * into i from public.telegram_stars_payment_intents where id=intent_id and invoice_payload=p_invoice_payload for update;
  if not found or i.customer_chat_id<>p_customer_telegram_id then return jsonb_build_object('status','wrong_owner'); end if;
  if p_currency<>'XTR' then return jsonb_build_object('status','wrong_currency'); end if;
  if p_amount<>i.amount_stars then return jsonb_build_object('status','wrong_amount'); end if;
  if i.status='approved' and i.approved_query_id=p_query_id then return jsonb_build_object('status','approved'); end if;
  if i.status<>'pending' or i.expires_at<=now() or o.state<>'pending_payment' then
    return jsonb_build_object('status','expired_or_paid'); end if;
  if not public.telegram_stars_order_capacity(o.id,o.state) then
    return jsonb_build_object('status','capacity_unavailable'); end if;
  update public.telegram_stars_payment_intents set status='approved',approved_query_id=p_query_id,
    approved_at=now(),expires_at=greatest(expires_at,now()+interval '10 minutes') where id=i.id;
  update public.web_store_orders set expires_at=greatest(expires_at,now()+interval '10 minutes'),updated_at=now() where id=o.id;
  return jsonb_build_object('status','approved');
end;
$$;

create or replace function public.record_telegram_stars_successful_payment(
  p_update_id bigint,p_customer_telegram_id bigint,p_chat_id bigint,p_invoice_payload text,
  p_charge_id text,p_currency text,p_amount bigint,p_message_at timestamptz,p_payload_sha256 text
) returns jsonb language plpgsql security definer set search_path='' as $$
declare inserted integer; i public.telegram_stars_payment_intents%rowtype; o public.web_store_orders%rowtype;
  prior public.telegram_stars_payment_events%rowtype; reason_value text; event_id uuid; linked_order uuid; intent_id uuid;
  locale_value text:='vi'; capacity_ok boolean:=true; customer_notice text;
begin
  if p_update_id is null or p_update_id<0 or p_customer_telegram_id is null or p_customer_telegram_id<=0
     or p_chat_id is null or p_invoice_payload is null or length(p_invoice_payload) not between 1 and 128
     or p_charge_id is null or length(p_charge_id) not between 1 and 256 or p_currency is null or p_currency !~ '^[A-Z]{3}$'
     or p_amount is null or p_amount<1 or p_message_at is null or p_payload_sha256 is null or p_payload_sha256 !~ '^[0-9a-f]{64}$' then
    return jsonb_build_object('status','invalid_payment'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate_update'); end if;
  -- Serialize all distinct webhook updates carrying the same Telegram charge.
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_charge_id,0));
  select * into prior from public.telegram_stars_payment_events where telegram_payment_charge_id=p_charge_id;
  if found then
    if prior.payload_sha256<>p_payload_sha256 then
      insert into public.telegram_stars_payment_reviews(telegram_payment_charge_id,update_id,reason,payload_sha256)
        values(p_charge_id,p_update_id,'charge_id_payload_conflict',p_payload_sha256) on conflict do nothing;
      return jsonb_build_object('status','conflicting_duplicate');
    end if;
    return jsonb_build_object('status','duplicate_payment');
  end if;
  select id,order_id into intent_id,linked_order from public.telegram_stars_payment_intents where invoice_payload=p_invoice_payload;
  if found then
    -- This order matches invoice preparation, precheckout and expiry. Re-read
    -- the intent only after the order lock to avoid order↔intent deadlocks.
    select * into o from public.web_store_orders where id=linked_order for update;
    select * into i from public.telegram_stars_payment_intents where id=intent_id for update;
    select coalesce(pref.locale,profile.locale,'vi') into locale_value
      from (select p_customer_telegram_id as chat_id) q
      left join public.telegram_user_preferences pref on pref.chat_id=q.chat_id and pref.expires_at>now()
      left join public.telegram_customer_profiles profile on profile.chat_id=q.chat_id;
  end if;
  if p_currency<>'XTR' then reason_value:='currency_mismatch';
  elsif i.id is null then reason_value:='unknown_invoice_payload';
  elsif i.customer_chat_id<>p_customer_telegram_id or p_chat_id<>p_customer_telegram_id then reason_value:='order_ownership_mismatch';
  elsif i.amount_stars<>p_amount then reason_value:='amount_mismatch';
  elsif i.status<>'approved' or i.approved_query_id is null then reason_value:='precheckout_not_approved';
  elsif p_message_at<i.created_at then reason_value:='payment_before_invoice';
  elsif p_message_at>i.expires_at then reason_value:='payment_after_expiry';
  elsif o.id is null or o.state not in ('pending_payment','expired') then reason_value:='order_state_mismatch';
  end if;
  if reason_value is null then
    capacity_ok:=public.telegram_stars_order_capacity(o.id,o.state);
    if not capacity_ok then reason_value:='capacity_unavailable'; end if;
  end if;
  if reason_value is null then
    if o.state='expired' then
      update public.web_store_products product set stock_reserved=product.stock_reserved+item.quantity,updated_at=now()
        from (select product_id,sum(quantity)::integer quantity from public.web_store_order_items where order_id=o.id group by product_id) item
        where product.id=item.product_id;
      update public.web_store_orders set state='pending_payment',updated_at=now() where id=o.id and state='expired';
    end if;
    update public.telegram_stars_payment_intents set status='paid',charge_id=p_charge_id,paid_at=p_message_at where id=i.id;
    update public.web_store_orders set state='paid',paid_at=p_message_at,updated_at=now() where id=o.id and state='pending_payment';
    insert into public.web_store_fulfillment_jobs(order_id,state,mode) values(o.id,'pending','MOCK') on conflict(order_id) do nothing;
  else
    if i.id is not null and i.customer_chat_id=p_customer_telegram_id and i.amount_stars=p_amount and p_currency='XTR' then
      update public.telegram_stars_payment_intents set status='review',charge_id=p_charge_id,paid_at=p_message_at where id=i.id and status in ('pending','approved');
      if o.id is not null and o.state in ('pending_payment','expired') and reason_value in ('payment_after_expiry','capacity_unavailable','order_state_mismatch') then
        update public.web_store_orders set state='review',updated_at=now() where id=o.id and state in ('pending_payment','expired');
      end if;
    end if;
  end if;
  insert into public.telegram_stars_payment_events(payment_intent_id,order_id,customer_telegram_id,chat_id,update_id,
    invoice_payload,telegram_payment_charge_id,currency,amount,message_at,payload_sha256,idempotency_key,outcome,reason)
    values(i.id,case when i.customer_chat_id=p_customer_telegram_id and p_currency='XTR' then linked_order else null end,
      p_customer_telegram_id,p_chat_id,p_update_id,p_invoice_payload,p_charge_id,p_currency,p_amount,p_message_at,
      p_payload_sha256,'telegram-stars:'||p_charge_id,case when reason_value is null then 'paid' else 'review' end,reason_value)
    returning id into event_id;
  if p_currency='XTR' then
    insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,amount_xtr,currency,idempotency_key)
      values(case when i.customer_chat_id=p_customer_telegram_id and i.amount_stars=p_amount then linked_order else null end,
        'customer_payment',null,p_amount,'XTR','telegram-stars:'||p_charge_id) on conflict(idempotency_key) do nothing;
  end if;
  insert into public.telegram_stars_owner_notifications(payment_event_id) values(event_id) on conflict(payment_event_id) do nothing;
  if p_chat_id=p_customer_telegram_id then
    customer_notice:=case when reason_value is null
      then case locale_value when 'vi' then 'Đã xác nhận thanh toán Telegram Stars. Đơn hàng đang được xử lý.' else 'Telegram Stars payment confirmed. Your order is processing.' end
      else case locale_value when 'vi' then 'Telegram đã báo khoản thanh toán Stars; đơn đang được owner đối soát. Chưa tự mua hàng hoặc hoàn tiền. Dùng /paysupport để xem hỗ trợ.'
        else 'Telegram reported a Stars payment; the order is under owner reconciliation. No supplier purchase or refund was started. Use /paysupport for help.' end end;
    insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
      values(p_update_id,p_chat_id,locale_value,customer_notice,jsonb_build_object('inline_keyboard',jsonb_build_array(
        jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then 'Lịch sử thanh toán' else 'Payment history' end,'callback_data','shop:stars:history')))))
      on conflict(update_id) do nothing;
  end if;
  return jsonb_build_object('status',case when reason_value is null then 'paid' else 'review' end,'payment_id',event_id,'reason',reason_value);
end;
$$;

create or replace function public.admin_reconcile_sepay_payment(
  p_request_key uuid,p_actor_telegram_id bigint,p_transaction_id bigint,p_order_id uuid,p_note text
) returns jsonb language plpgsql security definer set search_path='' as $$
declare request_hash text; prior public.web_store_admin_mutations%rowtype;
  e public.web_store_payment_events%rowtype; i public.web_store_payment_intents%rowtype;
  o public.web_store_orders%rowtype; x record; product_row public.web_store_products%rowtype;
  result_value jsonb; capacity_ok boolean:=true; active_orders integer;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0 or p_transaction_id is null
     or p_transaction_id<=0 or p_order_id is null or p_note is null or length(p_note) not between 1 and 500 then
    return jsonb_build_object('status','invalid_request'); end if;
  if not exists(select 1 from public.web_store_settings where singleton and mode='MOCK') then
    return jsonb_build_object('status','reconciliation_disabled'); end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_request_key::text,1));
  request_hash:=encode(extensions.digest(jsonb_build_object('action','sepay_reconcile','transaction_id',p_transaction_id,
    'order_id',p_order_id,'note',p_note)::text,'sha256'),'hex');
  select * into prior from public.web_store_admin_mutations where request_key=p_request_key;
  if found then return case when prior.request_hash=request_hash then prior.result
    else jsonb_build_object('status','idempotency_conflict') end; end if;
  select * into e from public.web_store_payment_events where transaction_id=p_transaction_id for update;
  if not found then return jsonb_build_object('status','not_found'); end if;
  if e.outcome<>'review' or e.reason not in ('missing_reference','unknown_reference')
     or e.gateway<>'OCB' or lower(e.transfer_type)<>'in' or e.transaction_at is null then return jsonb_build_object('status','not_eligible'); end if;
  select * into o from public.web_store_orders where id=p_order_id for update;
  if not found then return jsonb_build_object('status','order_not_found'); end if;
  if o.state not in ('pending_payment','expired') then return jsonb_build_object('status','order_not_payable'); end if;
  select * into i from public.web_store_payment_intents where order_id=p_order_id for update;
  if not found then return jsonb_build_object('status','order_not_found'); end if;
  if i.status not in ('pending','expired') then return jsonb_build_object('status','order_not_payable'); end if;
  if e.amount_vnd<>i.amount_vnd then return jsonb_build_object('status','amount_mismatch'); end if;
  if e.transaction_at<i.created_at then return jsonb_build_object('status','transaction_before_intent'); end if;
  if exists(select 1 from public.web_store_financial_ledger where order_id=o.id and entry_type='customer_payment') then
    return jsonb_build_object('status','already_paid'); end if;
  for x in select item.product_id,sum(item.quantity)::integer as quantity,min(item.source_type) as source_type,
      count(distinct item.source_type)::integer as source_type_count
    from public.web_store_order_items item where item.order_id=o.id group by item.product_id order by item.product_id
  loop
    select * into product_row from public.web_store_products where id=x.product_id for update;
    if not found then capacity_ok:=false; continue; end if;
    if x.source_type_count<>1 or product_row.source_type is distinct from x.source_type or not product_row.active
       or (o.channel='TELEGRAM' and not product_row.show_telegram) or (o.channel='WEB' and not product_row.show_website)
       or x.quantity>product_row.quantity_limit then capacity_ok:=false; end if;
    if (o.state='pending_payment' and product_row.stock_reserved<x.quantity)
       or (o.state='expired' and product_row.stock_on_hand-product_row.stock_reserved<x.quantity) then capacity_ok:=false; end if;
    if product_row.source_type='LOCAL_INVENTORY' and
       (select count(*) from public.web_store_mock_inventory inv where inv.product_id=product_row.id and inv.state='available')
         <product_row.stock_reserved+(case when o.state='expired' then x.quantity else 0 end) then capacity_ok:=false; end if;
    if product_row.source_type='MANUAL_SERVICE' and product_row.manual_concurrency_limit is not null then
      select count(distinct active_order.id)::integer into active_orders
        from public.web_store_order_items active_item
        join public.web_store_orders active_order on active_order.id=active_item.order_id
        where active_item.product_id=product_row.id
          and active_order.state in ('pending_payment','paid','fulfilling','waiting_owner','owner_processing','awaiting_customer','review');
      if active_orders+(case when o.state='expired' then 1 else 0 end)>product_row.manual_concurrency_limit
        then capacity_ok:=false; end if;
    end if;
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

create or replace function public.admin_reconcile_telegram_stars_refund(
  p_request_key uuid,p_actor_telegram_id bigint,p_request_id uuid,p_decision text,p_note text
) returns jsonb language plpgsql security definer set search_path='' as $$
declare request_hash text; prior public.web_store_admin_mutations%rowtype;
  r public.telegram_stars_refund_requests%rowtype; e public.telegram_stars_payment_events%rowtype;
  result_value jsonb; next_state text; audit_action text;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0 or p_request_id is null
     or p_decision is null or p_decision not in ('confirmed_refunded','unresolved')
     or p_note is null or length(p_note) not between 1 and 500 then
    return jsonb_build_object('status','invalid_request'); end if;
  if not exists(select 1 from public.web_store_settings where singleton and mode='MOCK' and not checkout_enabled) then
    return jsonb_build_object('status','reconciliation_disabled'); end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_request_key::text,2));
  request_hash:=encode(extensions.digest(jsonb_build_object('action','stars_refund_reconcile','request_id',p_request_id,
    'decision',p_decision,'note',p_note)::text,'sha256'),'hex');
  select * into prior from public.web_store_admin_mutations where request_key=p_request_key;
  if found then return case when prior.request_hash=request_hash then prior.result
    else jsonb_build_object('status','idempotency_conflict') end; end if;
  select * into r from public.telegram_stars_refund_requests where id=p_request_id for update;
  if not found then return jsonb_build_object('status','not_found'); end if;
  if r.state not in ('sending','needs_review') then return jsonb_build_object('status','already_final'); end if;
  select * into e from public.telegram_stars_payment_events where id=r.payment_event_id for update;
  if not found then return jsonb_build_object('status','not_found'); end if;
  if p_decision='confirmed_refunded' then
    next_state:='refunded'; audit_action:='refunded';
    update public.telegram_stars_refund_requests set state='refunded',refunded_at=coalesce(refunded_at,now()) where id=r.id;
    insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,amount_xtr,currency,idempotency_key)
      values(e.order_id,'refund',null,e.amount,'XTR','telegram-stars-refund:'||e.id::text) on conflict(idempotency_key) do nothing;
  else
    next_state:='needs_review'; audit_action:='needs_review';
    update public.telegram_stars_refund_requests set state='needs_review' where id=r.id;
  end if;
  insert into public.telegram_stars_refund_audit(request_id,request_key,actor_telegram_id,action,note)
    values(r.id,p_request_key,p_actor_telegram_id,audit_action,p_note);
  result_value:=jsonb_build_object('status',next_state,'request_id',r.id);
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,request_hash,result_value);
  return result_value;
end;
$$;

revoke all on function public.telegram_stars_order_capacity(uuid,text),
  public.validate_telegram_stars_precheckout(bigint,text,text,text,bigint),
  public.record_telegram_stars_successful_payment(bigint,bigint,bigint,text,text,text,bigint,timestamptz,text),
  public.admin_reconcile_sepay_payment(uuid,bigint,bigint,uuid,text),
  public.admin_reconcile_telegram_stars_refund(uuid,bigint,uuid,text,text) from public,anon,authenticated;
grant execute on function public.telegram_stars_order_capacity(uuid,text),
  public.validate_telegram_stars_precheckout(bigint,text,text,text,bigint),
  public.record_telegram_stars_successful_payment(bigint,bigint,bigint,text,text,text,bigint,timestamptz,text),
  public.admin_reconcile_sepay_payment(uuid,bigint,bigint,uuid,text),
  public.admin_reconcile_telegram_stars_refund(uuid,bigint,uuid,text,text) to service_role;

commit;
