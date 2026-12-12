begin;

-- Stars prices are explicit XTR amounts. There is no VND-to-Stars conversion.
alter table public.web_store_financial_ledger
  add column amount_xtr bigint,
  alter column amount_vnd drop not null,
  drop constraint web_store_financial_ledger_amount_vnd_check,
  drop constraint web_store_financial_ledger_currency_check,
  add constraint web_store_financial_ledger_currency_amount_check check (
    (currency='VND' and amount_vnd is not null and amount_vnd>0 and amount_xtr is null)
    or (currency='XTR' and amount_vnd is null and amount_xtr is not null and amount_xtr>0)
  );

create table public.telegram_stars_product_prices (
  product_id uuid primary key references public.web_store_products(id),
  amount_stars bigint not null check (amount_stars between 1 and 1000000000),
  updated_by bigint not null check (updated_by>0),
  updated_at timestamptz not null default now()
);
create table public.telegram_stars_price_audit (
  id bigint generated always as identity primary key,
  product_id uuid not null references public.web_store_products(id),
  actor_telegram_id bigint not null check (actor_telegram_id>0),
  old_amount_stars bigint,
  new_amount_stars bigint,
  created_at timestamptz not null default now()
);

create table public.telegram_stars_payment_intents (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null unique references public.web_store_orders(id),
  customer_chat_id bigint not null check (customer_chat_id>0),
  invoice_payload text not null unique check (invoice_payload ~ '^[A-Za-z0-9_-]{16,128}$'),
  amount_stars bigint not null check (amount_stars between 1 and 1000000000),
  currency text not null default 'XTR' check (currency='XTR'),
  status text not null default 'pending' check (status in ('pending','approved','paid','expired','review')),
  invoice_delivery_state text not null default 'pending' check (invoice_delivery_state in ('pending','sending','sent','needs_review')),
  approved_query_id text unique,
  approved_at timestamptz,
  expires_at timestamptz not null,
  charge_id text unique,
  created_at timestamptz not null default now(),
  paid_at timestamptz
);

create table public.telegram_stars_payment_events (
  id uuid primary key default gen_random_uuid(),
  payment_intent_id uuid references public.telegram_stars_payment_intents(id),
  order_id uuid references public.web_store_orders(id),
  customer_telegram_id bigint not null check (customer_telegram_id>0),
  chat_id bigint not null,
  update_id bigint not null unique check (update_id>=0),
  invoice_payload text not null check (length(invoice_payload) between 1 and 128),
  telegram_payment_charge_id text not null unique check (length(telegram_payment_charge_id) between 1 and 256),
  currency text not null check (currency ~ '^[A-Z]{3}$'),
  amount bigint not null check (amount>0),
  message_at timestamptz not null,
  payload_sha256 text not null check (payload_sha256 ~ '^[0-9a-f]{64}$'),
  idempotency_key text not null unique,
  outcome text not null check (outcome in ('paid','review')),
  reason text,
  created_at timestamptz not null default now()
);
create index telegram_stars_payment_customer_history
  on public.telegram_stars_payment_events(customer_telegram_id,created_at desc);

create table public.telegram_stars_payment_reviews (
  id bigint generated always as identity primary key,
  telegram_payment_charge_id text not null,
  update_id bigint not null check (update_id>=0),
  reason text not null check (reason in ('charge_id_payload_conflict')),
  payload_sha256 text not null check (payload_sha256 ~ '^[0-9a-f]{64}$'),
  created_at timestamptz not null default now(),
  unique (telegram_payment_charge_id,payload_sha256)
);

create table public.telegram_stars_refund_requests (
  id uuid primary key default gen_random_uuid(),
  payment_event_id uuid not null unique references public.telegram_stars_payment_events(id),
  customer_telegram_id bigint not null check (customer_telegram_id>0),
  state text not null default 'requested' check (state in ('requested','approved','declined','sending','refunded','needs_review')),
  customer_reason text not null default '' check (length(customer_reason)<=500),
  requested_at timestamptz not null default now(),
  approved_by bigint,
  approved_at timestamptz,
  refunded_at timestamptz
);
create table public.telegram_stars_refund_audit (
  id bigint generated always as identity primary key,
  request_id uuid not null references public.telegram_stars_refund_requests(id),
  request_key uuid not null unique,
  actor_telegram_id bigint not null check (actor_telegram_id>0),
  action text not null check (action in ('requested','approved','declined','refunded','needs_review')),
  note text not null default '' check (length(note)<=500),
  created_at timestamptz not null default now()
);
create table public.telegram_stars_owner_notifications (
  id uuid primary key default gen_random_uuid(),
  payment_event_id uuid not null unique references public.telegram_stars_payment_events(id),
  status text not null default 'queued' check (status in ('queued','sending','sent','review')),
  attempts integer not null default 0 check (attempts between 0 and 1),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  sent_at timestamptz
);

alter table public.telegram_stars_product_prices enable row level security;
alter table public.telegram_stars_price_audit enable row level security;
alter table public.telegram_stars_payment_intents enable row level security;
alter table public.telegram_stars_payment_events enable row level security;
alter table public.telegram_stars_payment_reviews enable row level security;
alter table public.telegram_stars_refund_requests enable row level security;
alter table public.telegram_stars_refund_audit enable row level security;
alter table public.telegram_stars_owner_notifications enable row level security;
revoke all on public.telegram_stars_product_prices, public.telegram_stars_price_audit,
  public.telegram_stars_payment_intents, public.telegram_stars_payment_events,
  public.telegram_stars_payment_reviews, public.telegram_stars_refund_requests,
  public.telegram_stars_refund_audit, public.telegram_stars_owner_notifications
  from public, anon, authenticated, service_role;

create function public.admin_list_telegram_stars_prices()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'product_id',p.id,'sku',p.sku,'title',p.title,'title_en',p.title_en,
    'active',p.active,'show_telegram',p.show_telegram,'publication_state',p.publication_state,
    'amount_stars',s.amount_stars,'updated_at',s.updated_at
  ) order by p.sort_order,p.sku),'[]'::jsonb)
  from (select * from public.web_store_products where show_telegram order by sort_order,sku limit 500) p
  left join public.telegram_stars_product_prices s on s.product_id=p.id;
$$;

create function public.admin_set_telegram_stars_price(
  p_request_key uuid,p_actor_telegram_id bigint,p_product_id uuid,p_amount_stars bigint
) returns jsonb language plpgsql security definer set search_path='' as $$
declare old_amount bigint; request_hash text; prior public.web_store_admin_mutations%rowtype; result_value jsonb;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0 or p_product_id is null
     or (p_amount_stars is not null and p_amount_stars not between 1 and 1000000000) then
    return jsonb_build_object('status','invalid_request');
  end if;
  request_hash:=encode(extensions.digest(jsonb_build_object('action','stars_price','product_id',p_product_id,
    'amount_stars',p_amount_stars)::text,'sha256'),'hex');
  select * into prior from public.web_store_admin_mutations where request_key=p_request_key;
  if found then return case when prior.request_hash=request_hash then prior.result
    else jsonb_build_object('status','idempotency_conflict') end; end if;
  if not exists(select 1 from public.web_store_products where id=p_product_id and show_telegram) then
    return jsonb_build_object('status','not_found');
  end if;
  select amount_stars into old_amount from public.telegram_stars_product_prices where product_id=p_product_id for update;
  if p_amount_stars is null then
    delete from public.telegram_stars_product_prices where product_id=p_product_id;
  else
    insert into public.telegram_stars_product_prices(product_id,amount_stars,updated_by,updated_at)
      values(p_product_id,p_amount_stars,p_actor_telegram_id,now())
      on conflict(product_id) do update set amount_stars=excluded.amount_stars,updated_by=excluded.updated_by,updated_at=now();
  end if;
  insert into public.telegram_stars_price_audit(product_id,actor_telegram_id,old_amount_stars,new_amount_stars)
    values(p_product_id,p_actor_telegram_id,old_amount,p_amount_stars);
  result_value:=jsonb_build_object('status','saved','product_id',p_product_id,'amount_stars',p_amount_stars);
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,request_hash,result_value);
  return result_value;
end;
$$;

create function public.prepare_telegram_stars_invoice(p_update_id bigint,p_chat_id bigint,p_order_id uuid)
returns jsonb language plpgsql security definer set search_path='' as $$
declare inserted integer; o public.web_store_orders%rowtype; i public.telegram_stars_payment_intents%rowtype;
  locale_value text; total_stars bigint; missing_prices integer; body text;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0 or p_order_id is null then
    return jsonb_build_object('status','invalid_request');
  end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  select * into o from public.web_store_orders where id=p_order_id and channel='TELEGRAM'
    and telegram_chat_id=p_chat_id for update;
  select coalesce(pref.locale,profile.locale,'vi') into locale_value
    from (select p_chat_id as chat_id) x
    left join public.telegram_user_preferences pref on pref.chat_id=x.chat_id and pref.expires_at>now()
    left join public.telegram_customer_profiles profile on profile.chat_id=x.chat_id;
  if not found or o.id is null then return jsonb_build_object('status','not_found'); end if;
  if not exists(select 1 from public.web_store_settings where singleton and checkout_enabled) then
    body:=case locale_value when 'vi' then 'Thanh toán Telegram Stars đang tắt.' else 'Telegram Stars checkout is disabled.' end;
    perform public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,body);
    return jsonb_build_object('status','checkout_disabled');
  end if;
  if o.state<>'pending_payment' or o.expires_at<=now()+interval '30 seconds'
     or o.discount_vnd>0 or o.coupon_code is not null then
    body:=case locale_value when 'vi' then 'Đơn không còn đủ điều kiện thanh toán Stars. Hãy tạo đơn mới hoặc liên hệ hỗ trợ.'
      else 'This order is not eligible for Stars payment. Create a new order or contact support.' end;
    perform public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,body);
    return jsonb_build_object('status','order_unavailable');
  end if;
  select coalesce(sum(price.amount_stars*item.quantity),0)::bigint,
    count(*) filter(where price.amount_stars is null)::integer
  into total_stars,missing_prices
  from public.web_store_order_items item
  left join public.telegram_stars_product_prices price on price.product_id=item.product_id
  where item.order_id=o.id;
  if total_stars<1 or total_stars>1000000000 or missing_prices>0 then
    body:=case locale_value when 'vi' then 'Sản phẩm chưa được owner cấu hình giá Stars riêng.'
      else 'The owner has not configured an explicit Stars price for every item.' end;
    perform public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,body);
    return jsonb_build_object('status','price_unavailable');
  end if;
  if exists(
    select 1 from public.web_store_order_items item
    join public.web_store_products product on product.id=item.product_id
    where item.order_id=o.id and (not product.active or not product.show_telegram
      or product.publication_state<>'published' or item.quantity>product.quantity_limit
      or product.source_type is distinct from item.source_type
      or (item.source_type='LOCAL_INVENTORY' and
        (select count(*) from public.web_store_mock_inventory inv where inv.product_id=product.id and inv.state='available')<product.stock_reserved)
      or (item.source_type='MANUAL_SERVICE' and product.manual_concurrency_limit is not null and
        (select count(*) from public.web_store_order_items active_item join public.web_store_orders active_order on active_order.id=active_item.order_id
          where active_item.product_id=product.id and active_order.state in ('pending_payment','paid','fulfilling','waiting_owner','owner_processing','awaiting_customer','review'))>product.manual_concurrency_limit)
       or (product.source_type<>'MANUAL_SERVICE' and
         (product.stock_reserved<item.quantity or product.stock_on_hand<product.stock_reserved)))
  ) then
    body:=case locale_value when 'vi' then 'Tồn kho hoặc capacity đã thay đổi; đơn chưa thể thanh toán.'
      else 'Inventory or capacity changed; this order cannot be paid.' end;
    perform public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,body);
    return jsonb_build_object('status','capacity_unavailable');
  end if;
  select * into i from public.telegram_stars_payment_intents where order_id=o.id for update;
  if found then
    if i.status not in ('pending','approved') or i.expires_at<=now() then
      return jsonb_build_object('status','intent_expired');
    elsif i.invoice_delivery_state='sent' then
      return jsonb_build_object('status','already_sent');
    elsif i.invoice_delivery_state='sending' then
      return jsonb_build_object('status','send_in_progress');
    elsif i.invoice_delivery_state='needs_review' then
      return jsonb_build_object('status','needs_review');
    end if;
    update public.telegram_stars_payment_intents set invoice_delivery_state='sending' where id=i.id;
  else
    insert into public.telegram_stars_payment_intents(order_id,customer_chat_id,invoice_payload,amount_stars,expires_at,invoice_delivery_state)
      values(o.id,p_chat_id,'tgxtr_'||encode(extensions.gen_random_bytes(32),'hex'),total_stars,
        least(o.expires_at,now()+interval '15 minutes'),'sending') returning * into i;
  end if;
  return jsonb_build_object('status','ready','order_id',o.id,'customer_chat_id',p_chat_id,
    'invoice_payload',i.invoice_payload,'amount_stars',i.amount_stars,'currency','XTR',
    'title','LHB Premium order','description','Telegram order '||substr(o.id::text,1,8),
    'start_parameter','tgstars-'||substr(o.id::text,1,12),'expires_at',i.expires_at,'locale',locale_value);
end;
$$;

create function public.finish_telegram_stars_invoice(p_order_id uuid,p_chat_id bigint,p_sent boolean)
returns jsonb language plpgsql security definer set search_path='' as $$
declare changed integer;
begin
  update public.telegram_stars_payment_intents set invoice_delivery_state=case when p_sent then 'sent' else 'needs_review' end
    where order_id=p_order_id and customer_chat_id=p_chat_id and invoice_delivery_state='sending'
      and status in ('pending','approved');
  get diagnostics changed=row_count;
  return jsonb_build_object('status',case when changed=1 then 'updated' else 'unchanged' end);
end;
$$;

create function public.validate_telegram_stars_precheckout(
  p_customer_telegram_id bigint,p_query_id text,p_invoice_payload text,p_currency text,p_amount bigint
) returns jsonb language plpgsql security definer set search_path='' as $$
declare i public.telegram_stars_payment_intents%rowtype; o public.web_store_orders%rowtype; changed integer;
begin
  if p_customer_telegram_id is null or p_customer_telegram_id<=0 or p_query_id is null or length(p_query_id) not between 1 and 256
     or p_invoice_payload is null or length(p_invoice_payload) not between 1 and 128 or p_currency is null
     or p_amount is null or p_amount<1 then return jsonb_build_object('status','invalid'); end if;
  if not exists(select 1 from public.web_store_settings where singleton and checkout_enabled) then
    return jsonb_build_object('status','disabled'); end if;
  select * into i from public.telegram_stars_payment_intents where invoice_payload=p_invoice_payload for update;
  if not found then return jsonb_build_object('status','unknown_invoice'); end if;
  select * into o from public.web_store_orders where id=i.order_id and channel='TELEGRAM'
    and telegram_chat_id=p_customer_telegram_id for update;
  if not found or i.customer_chat_id<>p_customer_telegram_id then return jsonb_build_object('status','wrong_owner'); end if;
  if p_currency<>'XTR' then return jsonb_build_object('status','wrong_currency'); end if;
  if p_amount<>i.amount_stars then return jsonb_build_object('status','wrong_amount'); end if;
  if i.status='approved' and i.approved_query_id=p_query_id then return jsonb_build_object('status','approved'); end if;
  if i.status<>'pending' or i.expires_at<=now() or o.state<>'pending_payment' then
    return jsonb_build_object('status','expired_or_paid'); end if;
  if exists(
    select 1 from public.web_store_order_items item join public.web_store_products product on product.id=item.product_id
    where item.order_id=o.id and (not product.active or not product.show_telegram or product.publication_state<>'published'
      or product.source_type is distinct from item.source_type or item.quantity>product.quantity_limit
      or (product.source_type<>'MANUAL_SERVICE' and
        (product.stock_reserved<item.quantity or product.stock_on_hand<product.stock_reserved))
      or (item.source_type='LOCAL_INVENTORY' and
        (select count(*) from public.web_store_mock_inventory inv where inv.product_id=product.id and inv.state='available')<product.stock_reserved)
      or (item.source_type='MANUAL_SERVICE' and product.manual_concurrency_limit is not null and
        (select count(*) from public.web_store_order_items active_item join public.web_store_orders active_order on active_order.id=active_item.order_id
          where active_item.product_id=product.id and active_order.state in ('pending_payment','paid','fulfilling','waiting_owner','owner_processing','awaiting_customer','review'))>product.manual_concurrency_limit))
  ) then return jsonb_build_object('status','capacity_unavailable'); end if;
  update public.telegram_stars_payment_intents set status='approved',approved_query_id=p_query_id,
    approved_at=now(),expires_at=greatest(expires_at,now()+interval '10 minutes') where id=i.id;
  update public.web_store_orders set expires_at=greatest(expires_at,now()+interval '10 minutes'),updated_at=now() where id=o.id;
  return jsonb_build_object('status','approved');
end;
$$;

create function public.record_telegram_stars_successful_payment(
  p_update_id bigint,p_customer_telegram_id bigint,p_chat_id bigint,p_invoice_payload text,
  p_charge_id text,p_currency text,p_amount bigint,p_message_at timestamptz,p_payload_sha256 text
) returns jsonb language plpgsql security definer set search_path='' as $$
declare inserted integer; i public.telegram_stars_payment_intents%rowtype; o public.web_store_orders%rowtype;
  prior public.telegram_stars_payment_events%rowtype; reason_value text; event_id uuid; linked_order uuid;
  locale_value text:='vi'; x record; capacity_ok boolean:=true; customer_notice text;
begin
  if p_update_id is null or p_update_id<0 or p_customer_telegram_id is null or p_customer_telegram_id<=0
     or p_chat_id is null or p_invoice_payload is null or length(p_invoice_payload) not between 1 and 128
     or p_charge_id is null or length(p_charge_id) not between 1 and 256 or p_currency is null or p_currency !~ '^[A-Z]{3}$'
     or p_amount is null or p_amount<1 or p_message_at is null or p_payload_sha256 is null or p_payload_sha256 !~ '^[0-9a-f]{64}$' then
    return jsonb_build_object('status','invalid_payment'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate_update'); end if;
  select * into prior from public.telegram_stars_payment_events where telegram_payment_charge_id=p_charge_id;
  if found then
    if prior.payload_sha256<>p_payload_sha256 then
      insert into public.telegram_stars_payment_reviews(telegram_payment_charge_id,update_id,reason,payload_sha256)
        values(p_charge_id,p_update_id,'charge_id_payload_conflict',p_payload_sha256) on conflict do nothing;
      return jsonb_build_object('status','conflicting_duplicate');
    end if;
    return jsonb_build_object('status','duplicate_payment');
  end if;
  select * into i from public.telegram_stars_payment_intents where invoice_payload=p_invoice_payload for update;
  if found then
    linked_order:=i.order_id;
    select * into o from public.web_store_orders where id=i.order_id for update;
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
    for x in select item.product_id,sum(item.quantity)::integer as quantity,item.source_type,product.stock_on_hand,
        product.stock_reserved,product.quantity_limit,product.active,product.show_telegram,product.publication_state,
        product.source_type as current_source_type,product.manual_concurrency_limit
      from public.web_store_order_items item join public.web_store_products product on product.id=item.product_id
      where item.order_id=o.id group by item.product_id,item.source_type,product.stock_on_hand,product.stock_reserved,
        product.quantity_limit,product.active,product.show_telegram,product.publication_state,product.source_type,product.manual_concurrency_limit
      order by item.product_id
    loop
      perform 1 from public.web_store_products where id=x.product_id for update;
      if not x.active or not x.show_telegram or x.publication_state<>'published'
         or x.source_type is distinct from x.current_source_type or x.quantity>x.quantity_limit then capacity_ok:=false; end if;
      if x.source_type<>'MANUAL_SERVICE' and o.state='pending_payment' and x.stock_reserved<x.quantity then capacity_ok:=false; end if;
      if x.source_type<>'MANUAL_SERVICE' and o.state='expired' and x.stock_on_hand-x.stock_reserved<x.quantity then capacity_ok:=false; end if;
      if x.source_type='LOCAL_INVENTORY' and
        (select count(*) from public.web_store_mock_inventory inv where inv.product_id=x.product_id and inv.state='available')
          < x.stock_reserved + (case when o.state='expired' then x.quantity else 0 end) then capacity_ok:=false; end if;
      if x.source_type='MANUAL_SERVICE' and x.manual_concurrency_limit is not null and
        (select count(*) from public.web_store_order_items active_item join public.web_store_orders active_order on active_order.id=active_item.order_id
          where active_item.product_id=x.product_id and active_order.state in ('pending_payment','paid','fulfilling','waiting_owner','owner_processing','awaiting_customer','review'))
          >x.manual_concurrency_limit then capacity_ok:=false; end if;
    end loop;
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

create function public.telegram_stars_payment_history(p_update_id bigint,p_chat_id bigint,p_locale text)
returns jsonb language plpgsql security definer set search_path='' as $$
declare inserted integer; locale_value text; body text; buttons jsonb:='[]'::jsonb; item record;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0 or p_locale is null or p_locale not in ('vi','en') then
    return jsonb_build_object('status','invalid_request'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  select coalesce(pref.locale,profile.locale,p_locale) into locale_value from (select p_chat_id as chat_id) q
    left join public.telegram_user_preferences pref on pref.chat_id=q.chat_id and pref.expires_at>now()
    left join public.telegram_customer_profiles profile on profile.chat_id=q.chat_id;
  body:=case locale_value when 'vi' then 'Lịch sử thanh toán Telegram Stars:' else 'Telegram Stars payment history:' end;
  for item in select e.id,e.order_id,e.amount,e.outcome,coalesce(r.state,'') as refund_state,e.created_at
    from public.telegram_stars_payment_events e left join public.telegram_stars_refund_requests r on r.payment_event_id=e.id
    where e.customer_telegram_id=p_chat_id order by e.created_at desc limit 10
  loop
    body:=left(body||E'\n'||coalesce('Đơn '||substr(item.order_id::text,1,8),'Khoản chưa ghép')||' · '
      ||item.amount::text||' XTR · '||coalesce(item.refund_state,item.outcome),3900);
    if item.outcome='paid' and item.refund_state not in ('requested','approved','sending','refunded') then
      buttons:=buttons||jsonb_build_array(jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then 'Yêu cầu hoàn tiền' else 'Request refund' end,
        'callback_data','shop:stars:refund:'||item.id::text)));
    end if;
  end loop;
  if body=(case locale_value when 'vi' then 'Lịch sử thanh toán Telegram Stars:' else 'Telegram Stars payment history:' end) then
    body:=case locale_value when 'vi' then 'Chưa có thanh toán Stars.' else 'No Stars payments yet.' end;
  end if;
  buttons:=buttons||jsonb_build_array(jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then 'Hỗ trợ thanh toán' else 'Payment support' end,'callback_data','shop:support')));
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,locale_value,body,jsonb_build_object('inline_keyboard',buttons));
  return jsonb_build_object('status','queued');
end;
$$;

create function public.telegram_stars_request_refund(p_update_id bigint,p_chat_id bigint,p_locale text,p_payment_id uuid,p_reason text default '')
returns jsonb language plpgsql security definer set search_path='' as $$
declare inserted integer; locale_value text; event_value public.telegram_stars_payment_events%rowtype; request_value uuid; message_value text;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0 or p_locale is null or p_locale not in ('vi','en')
     or p_payment_id is null or p_reason is null or length(p_reason)>500 then return jsonb_build_object('status','invalid_request'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  select coalesce(pref.locale,profile.locale,p_locale) into locale_value from (select p_chat_id as chat_id) q
    left join public.telegram_user_preferences pref on pref.chat_id=q.chat_id and pref.expires_at>now()
    left join public.telegram_customer_profiles profile on profile.chat_id=q.chat_id;
  select * into event_value from public.telegram_stars_payment_events where id=p_payment_id
    and customer_telegram_id=p_chat_id and outcome='paid' for update;
  if not found then
    message_value:=case locale_value when 'vi' then 'Không tìm thấy khoản thanh toán đủ điều kiện.' else 'No eligible payment was found.' end;
  else
    insert into public.telegram_stars_refund_requests(payment_event_id,customer_telegram_id,customer_reason)
      values(event_value.id,p_chat_id,p_reason) on conflict(payment_event_id) do update
        set state=case when telegram_stars_refund_requests.state='declined' then 'requested' else telegram_stars_refund_requests.state end,
            approved_by=case when telegram_stars_refund_requests.state='declined' then null else telegram_stars_refund_requests.approved_by end,
            approved_at=case when telegram_stars_refund_requests.state='declined' then null else telegram_stars_refund_requests.approved_at end,
            customer_reason=case when telegram_stars_refund_requests.state='declined' then excluded.customer_reason else telegram_stars_refund_requests.customer_reason end
      returning id into request_value;
    if request_value is null then select id into request_value from public.telegram_stars_refund_requests where payment_event_id=event_value.id; end if;
    message_value:=case locale_value when 'vi' then 'Đã gửi yêu cầu hoàn tiền cho owner xem xét. Chưa có hoàn tiền nào được thực hiện.'
      else 'Your refund request was sent to the owner. No refund has been issued.' end;
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,locale_value,message_value,jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then 'Lịch sử thanh toán' else 'Payment history' end,'callback_data','shop:stars:history')))));
  if event_value.id is not null then
    insert into public.telegram_stars_refund_audit(request_id,request_key,actor_telegram_id,action,note)
      values(request_value,gen_random_uuid(),p_chat_id,'requested',p_reason) on conflict do nothing;
  end if;
  return jsonb_build_object('status','queued');
end;
$$;

create function public.admin_list_telegram_stars_refunds()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object('id',r.id,'payment_id',e.id,'order_id',e.order_id,
    'amount',e.amount,'currency',e.currency,'state',r.state,'reason',r.customer_reason,'requested_at',r.requested_at)
    order by r.requested_at desc),'[]'::jsonb)
  from (select * from public.telegram_stars_refund_requests order by requested_at desc limit 100) r
  join public.telegram_stars_payment_events e on e.id=r.payment_event_id;
$$;

create function public.admin_review_telegram_stars_refund(
  p_request_key uuid,p_actor_telegram_id bigint,p_request_id uuid,p_decision text,p_note text
) returns jsonb language plpgsql security definer set search_path='' as $$
declare request_hash text; prior public.web_store_admin_mutations%rowtype; r public.telegram_stars_refund_requests%rowtype; result_value jsonb;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0 or p_request_id is null
    or p_decision is null or p_decision not in ('approve','decline') or p_note is null or length(p_note) not between 1 and 500 then
    return jsonb_build_object('status','invalid_request'); end if;
  request_hash:=encode(extensions.digest(jsonb_build_object('action','stars_refund','id',p_request_id,'decision',p_decision,'note',p_note)::text,'sha256'),'hex');
  select * into prior from public.web_store_admin_mutations where request_key=p_request_key;
  if found then return case when prior.request_hash=request_hash then prior.result else jsonb_build_object('status','idempotency_conflict') end; end if;
  select * into r from public.telegram_stars_refund_requests where id=p_request_id for update;
  if not found then return jsonb_build_object('status','not_found'); end if;
  if r.state<>'requested' then return jsonb_build_object('status','invalid_transition'); end if;
  update public.telegram_stars_refund_requests set state=case when p_decision='approve' then 'approved' else 'declined' end,
    approved_by=case when p_decision='approve' then p_actor_telegram_id else null end,
    approved_at=case when p_decision='approve' then now() else null end where id=r.id;
  insert into public.telegram_stars_refund_audit(request_id,request_key,actor_telegram_id,action,note)
    values(r.id,p_request_key,p_actor_telegram_id,case when p_decision='approve' then 'approved' else 'declined' end,p_note);
  result_value:=jsonb_build_object('status',case when p_decision='approve' then 'approved' else 'declined' end,'request_id',r.id);
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,request_hash,result_value);
  return result_value;
end;
$$;

create function public.claim_telegram_stars_refund(p_request_id uuid)
returns jsonb language plpgsql security definer set search_path='' as $$
declare r public.telegram_stars_refund_requests%rowtype; e public.telegram_stars_payment_events%rowtype;
begin
  select * into r from public.telegram_stars_refund_requests where id=p_request_id and state='approved' for update skip locked;
  if not found then return jsonb_build_object('status','not_ready'); end if;
  select * into e from public.telegram_stars_payment_events where id=r.payment_event_id for update;
  update public.telegram_stars_refund_requests set state='sending' where id=r.id and state='approved';
  return jsonb_build_object('status','sending','request_id',r.id,'customer_telegram_id',r.customer_telegram_id,
    'telegram_payment_charge_id',e.telegram_payment_charge_id);
end;
$$;

create function public.finish_telegram_stars_refund(p_request_id uuid,p_refunded boolean)
returns jsonb language plpgsql security definer set search_path='' as $$
declare r public.telegram_stars_refund_requests%rowtype; e public.telegram_stars_payment_events%rowtype; changed integer;
begin
  select * into r from public.telegram_stars_refund_requests where id=p_request_id for update;
  if not found then return jsonb_build_object('status','not_found'); end if;
  if r.state='refunded' then return jsonb_build_object('status','refunded'); end if;
  if r.state<>'sending' then return jsonb_build_object('status','invalid_transition'); end if;
  select * into e from public.telegram_stars_payment_events where id=r.payment_event_id for update;
  if p_refunded then
    update public.telegram_stars_refund_requests set state='refunded',refunded_at=now() where id=r.id and state='sending';
    insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,amount_xtr,currency,idempotency_key)
      values(e.order_id,'refund',null,e.amount,'XTR','telegram-stars-refund:'||e.id::text) on conflict(idempotency_key) do nothing;
    insert into public.telegram_stars_refund_audit(request_id,request_key,actor_telegram_id,action,note)
      values(r.id,gen_random_uuid(),coalesce(r.approved_by,r.customer_telegram_id),'refunded','Telegram confirmed refundStarPayment');
    return jsonb_build_object('status','refunded');
  end if;
  update public.telegram_stars_refund_requests set state='needs_review' where id=r.id and state='sending';
  insert into public.telegram_stars_refund_audit(request_id,request_key,actor_telegram_id,action,note)
    values(r.id,gen_random_uuid(),coalesce(r.approved_by,r.customer_telegram_id),'needs_review','Provider outcome requires manual reconciliation');
  return jsonb_build_object('status','needs_review');
end;
$$;

create function public.telegram_stars_owner_notification_claim(p_owner_chat_id bigint)
returns jsonb language plpgsql security definer set search_path='' as $$
declare n public.telegram_stars_owner_notifications%rowtype; e public.telegram_stars_payment_events%rowtype;
begin
  if p_owner_chat_id is null or p_owner_chat_id<=0 then return null; end if;
  select * into n from public.telegram_stars_owner_notifications where status='queued' order by created_at for update skip locked limit 1;
  if not found then return null; end if;
  update public.telegram_stars_owner_notifications set status='sending',attempts=1,updated_at=now() where id=n.id;
  select * into e from public.telegram_stars_payment_events where id=n.payment_event_id;
  return jsonb_build_object('id',n.id,'chat_id',p_owner_chat_id,
    'text','Telegram Stars payment '||e.outcome||E'\nOrder: '||coalesce(e.order_id::text,'unmatched')
      ||E'\nAmount: '||e.amount::text||' '||e.currency||E'\nReason: '||coalesce(e.reason,'none'));
end;
$$;

create function public.telegram_stars_owner_notification_finish(p_id uuid,p_sent boolean)
returns jsonb language plpgsql security definer set search_path='' as $$
declare changed integer;
begin
  update public.telegram_stars_owner_notifications set status=case when p_sent then 'sent' else 'review' end,
    sent_at=case when p_sent then now() else null end,updated_at=now() where id=p_id and status='sending';
  get diagnostics changed=row_count;
  return jsonb_build_object('updated',changed=1);
end;
$$;

-- Do not expire reservations while a recently approved Stars query is being completed.
create or replace function public.expire_telegram_mock_orders() returns integer
language plpgsql security definer set search_path='' as $$
declare n integer:=0; o record;
begin
  for o in select id,coupon_code from public.web_store_orders ord where channel='TELEGRAM' and state='pending_payment'
    and expires_at<=now() and not exists(select 1 from public.telegram_stars_payment_intents i
      where i.order_id=ord.id and i.status='approved' and i.approved_at>now()-interval '10 minutes')
    for update skip locked loop
    update public.web_store_products w set stock_reserved=greatest(0,w.stock_reserved-itemrow.qty),updated_at=now()
      from (select product_id,sum(quantity)::integer qty from public.web_store_order_items where order_id=o.id group by product_id) itemrow where w.id=itemrow.product_id;
    update public.web_store_orders ord set state='expired',updated_at=now() where ord.id=o.id;
    update public.telegram_stars_payment_intents set status='expired' where order_id=o.id and status in ('pending','approved') and expires_at<=now();
    if o.coupon_code is not null then delete from public.telegram_test_coupon_orders where order_id=o.id; update public.telegram_test_coupons set uses=greatest(uses-1,0) where code=o.coupon_code; end if;
    n:=n+1;
  end loop;
  return n;
end;
$$;

-- Keep the existing bounded ledger surface while exposing the native XTR amount.
create or replace function public.admin_list_financial_ledger()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object('id',entry_id,'order_id',order_id,'entry_type',entry_type,
    'amount_vnd',amount_vnd,'amount_xtr',amount_xtr,'currency',currency,'created_at',created_at)
    order by created_at desc,entry_id desc),'[]'::jsonb)
  from (select id as entry_id,order_id,entry_type,amount_vnd,amount_xtr,currency,created_at
    from public.web_store_financial_ledger order by created_at desc,id desc limit 100) recent;
$$;

revoke all on function public.admin_list_telegram_stars_prices(),
  public.admin_set_telegram_stars_price(uuid,bigint,uuid,bigint),
  public.prepare_telegram_stars_invoice(bigint,bigint,uuid),public.finish_telegram_stars_invoice(uuid,bigint,boolean),
  public.validate_telegram_stars_precheckout(bigint,text,text,text,bigint),
  public.record_telegram_stars_successful_payment(bigint,bigint,bigint,text,text,text,bigint,timestamptz,text),
  public.telegram_stars_payment_history(bigint,bigint,text),public.telegram_stars_request_refund(bigint,bigint,text,uuid,text),
  public.admin_list_telegram_stars_refunds(),public.admin_review_telegram_stars_refund(uuid,bigint,uuid,text,text),
  public.claim_telegram_stars_refund(uuid),public.finish_telegram_stars_refund(uuid,boolean),
  public.telegram_stars_owner_notification_claim(bigint),public.telegram_stars_owner_notification_finish(uuid,boolean)
  from public,anon,authenticated;
grant execute on function public.admin_list_telegram_stars_prices(),
  public.admin_set_telegram_stars_price(uuid,bigint,uuid,bigint),
  public.prepare_telegram_stars_invoice(bigint,bigint,uuid),public.finish_telegram_stars_invoice(uuid,bigint,boolean),
  public.validate_telegram_stars_precheckout(bigint,text,text,text,bigint),
  public.record_telegram_stars_successful_payment(bigint,bigint,bigint,text,text,text,bigint,timestamptz,text),
  public.telegram_stars_payment_history(bigint,bigint,text),public.telegram_stars_request_refund(bigint,bigint,text,uuid,text),
  public.admin_list_telegram_stars_refunds(),public.admin_review_telegram_stars_refund(uuid,bigint,uuid,text,text),
  public.claim_telegram_stars_refund(uuid),public.finish_telegram_stars_refund(uuid,boolean),
  public.telegram_stars_owner_notification_claim(bigint),public.telegram_stars_owner_notification_finish(uuid,boolean)
  to service_role;
revoke all on function public.expire_telegram_mock_orders() from public,anon,authenticated;
grant execute on function public.expire_telegram_mock_orders() to service_role;
revoke all on function public.admin_list_financial_ledger() from public,anon,authenticated;
grant execute on function public.admin_list_financial_ledger() to service_role;

commit;
