begin;

-- Telegram uses the shared web-store order records. These test orders never
-- create payment intents, QR codes, or fulfillment jobs.
create table public.telegram_customer_profiles (
  chat_id bigint primary key check(chat_id>0),
  telegram_user_id bigint not null unique check(telegram_user_id>0),
  username text check(username is null or length(username) between 1 and 64),
  first_name text check(first_name is null or length(first_name) between 1 and 128),
  last_name text check(last_name is null or length(last_name) between 1 and 128),
  locale text not null default 'vi' check(locale in('vi','en')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check(chat_id=telegram_user_id)
);
alter table public.telegram_customer_profiles enable row level security;
revoke all on public.telegram_customer_profiles from public,anon,authenticated,service_role;
alter table public.web_store_orders drop constraint web_store_orders_state_check;
alter table public.web_store_orders add constraint web_store_orders_state_check
  check(state in('pending_payment','paid','fulfilling','fulfilled','expired','cancelled','review',
    'waiting_owner','owner_processing','awaiting_customer','manual_completed','manual_rejected'));
alter table public.web_store_orders add column channel text not null default 'WEB' check(channel in('WEB','TELEGRAM'));
alter table public.web_store_orders add column telegram_chat_id bigint references public.telegram_customer_profiles(chat_id);
alter table public.web_store_orders add column discount_vnd bigint not null default 0 check(discount_vnd>=0);
alter table public.web_store_orders add column coupon_code text;
alter table public.web_store_orders add constraint telegram_order_identity_check check((channel='TELEGRAM')=(telegram_chat_id is not null));
create index web_store_telegram_customer_orders on public.web_store_orders(telegram_chat_id,created_at desc) where channel='TELEGRAM';
alter table public.web_store_order_items add column source_type text not null default 'SUPPLIER_API'
  check(source_type in('SUPPLIER_API','MANUAL_SERVICE','LOCAL_INVENTORY'));

create table public.telegram_test_coupons(
  code text primary key check(code~'^[A-Z0-9_-]{3,32}$'),
  discount_type text not null check(discount_type in('percent','fixed')),
  discount_value bigint not null check(discount_value>0 and (discount_type<>'percent' or discount_value<=10000)),
  max_uses integer not null check(max_uses between 1 and 100000),
  uses integer not null default 0 check(uses between 0 and max_uses),
  product_ids uuid[] check(product_ids is null or cardinality(product_ids) between 1 and 100),
  active boolean not null default true,
  expires_at timestamptz,
  created_at timestamptz not null default now()
);
alter table public.telegram_test_coupons enable row level security;
revoke all on public.telegram_test_coupons from public,anon,authenticated,service_role;
create table public.telegram_test_coupon_orders(
  order_id uuid primary key references public.web_store_orders(id),
  code text not null references public.telegram_test_coupons(code),
  chat_id bigint not null references public.telegram_customer_profiles(chat_id)
);
alter table public.telegram_test_coupon_orders enable row level security;
revoke all on public.telegram_test_coupon_orders from public,anon,authenticated,service_role;

create or replace function public.telegram_order_error_reply(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_message text
) returns jsonb language plpgsql security definer set search_path='' as $$
begin
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,p_locale,p_message,
      jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(
      jsonb_build_object('text',case p_locale when 'vi' then '🏠 Trang chủ' else '🏠 Home' end,'callback_data','shop:home')))));
  return jsonb_build_object('status','queued');
end;
$$;

create or replace function public.telegram_order_action(
  p_update_id bigint,p_chat_id bigint,p_telegram_user_id bigint,p_locale text,p_action text,
  p_order_id uuid default null,p_coupon text default null,p_username text default null,
  p_first_name text default null,p_last_name text default null
) returns jsonb language plpgsql security definer set search_path='' as $$
declare inserted integer; o public.web_store_orders%rowtype; c public.telegram_test_coupons%rowtype;
  p public.web_store_products%rowtype; x record; total bigint:=0; subtotal bigint:=0; eligible bigint:=0;
  discount bigint:=0; body text; markup jsonb; rows_json jsonb; locale_value text; order_id_value uuid;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0
    or p_telegram_user_id is distinct from p_chat_id or p_locale is null or p_locale not in('vi','en')
    or p_action is null or p_action not in('checkout','orders','detail','cancel')
    or (p_action in('detail','cancel') and p_order_id is null)
    or (p_action not in('detail','cancel') and p_order_id is not null)
    or (p_coupon is not null and (p_action<>'checkout' or p_coupon !~* '^[A-Z0-9_-]{3,32}$')) then
    return jsonb_build_object('status','invalid_update');
  end if;
  perform pg_catalog.pg_advisory_xact_lock(p_chat_id);
  select locale into locale_value from public.telegram_user_preferences where chat_id=p_chat_id and expires_at>now();
  locale_value:=coalesce(locale_value,p_locale);
  insert into public.telegram_customer_profiles(chat_id,telegram_user_id,username,first_name,last_name,locale)
    values(p_chat_id,p_telegram_user_id,nullif(p_username,''),nullif(p_first_name,''),nullif(p_last_name,''),locale_value)
    on conflict(chat_id) do update set username=excluded.username,first_name=excluded.first_name,last_name=excluded.last_name,locale=excluded.locale,updated_at=now();
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;

  if p_action='checkout' then
    if not exists(select 1 from public.web_store_settings where singleton and mode='MOCK') then
      return public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,
        case locale_value when 'vi' then 'Đặt hàng thử nghiệm hiện không khả dụng.' else 'Test ordering is unavailable.' end);
    end if;
    if not exists(select 1 from public.telegram_mock_cart_items where chat_id=p_chat_id and expires_at>now()) then
      body:=case locale_value when 'vi' then 'Giỏ hàng trống.' else 'Your cart is empty.' end;
      markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(
        jsonb_build_object('text','🛍 Products','callback_data','shop:products'))));
    else
      for x in select ci.product_id,ci.quantity from public.telegram_mock_cart_items ci
        where ci.chat_id=p_chat_id and ci.expires_at>now() order by ci.product_id loop
        select * into p from public.web_store_products where id=x.product_id and active and show_telegram and source_mode='MOCK' for update;
        if not found or x.quantity>p.quantity_limit or x.quantity>p.stock_on_hand-p.stock_reserved
          or (p.source_type='LOCAL_INVENTORY' and (select count(*) from public.web_store_mock_inventory inv where inv.product_id=p.id and inv.state='available')<x.quantity) then
          return public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,
            case locale_value when 'vi' then 'Giá hoặc tồn kho đã thay đổi; hãy mở lại giỏ hàng.' else 'Price or stock changed; please reopen your cart.' end);
        end if;
        subtotal:=subtotal+p.price_vnd*x.quantity;
      end loop;
      if p_coupon is not null then
        select * into c from public.telegram_test_coupons where code=upper(p_coupon) for update;
        if not found or not c.active or c.uses>=c.max_uses or (c.expires_at is not null and c.expires_at<=now()) then
          return public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,
            case locale_value when 'vi' then 'Mã giảm giá không còn hiệu lực hoặc đã hết lượt.' else 'This coupon is invalid, expired, or fully used.' end);
        end if;
        select coalesce(sum(w.price_vnd*ci.quantity),0)::bigint into eligible from public.telegram_mock_cart_items ci
          join public.web_store_products w on w.id=ci.product_id
          where ci.chat_id=p_chat_id and ci.expires_at>now() and w.active and w.show_telegram and w.source_mode='MOCK'
            and (c.product_ids is null or w.id=any(c.product_ids));
        if eligible=0 then return public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,
          case locale_value when 'vi' then 'Mã giảm giá không áp dụng cho sản phẩm trong giỏ.' else 'This coupon does not apply to cart items.' end); end if;
        discount:=case c.discount_type when 'percent' then eligible*c.discount_value/10000 else least(eligible,c.discount_value) end;
        discount:=least(discount,greatest(subtotal-1,0));
      end if;
      total:=subtotal-discount;
      if total<=0 then return public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,
        case locale_value when 'vi' then 'Tổng đơn không hợp lệ.' else 'The order total is invalid.' end); end if;
      order_id_value:=gen_random_uuid();
      insert into public.web_store_orders(id,idempotency_key_hash,access_token_hash,locale,accepted_terms_version,terms_accepted_at,
        state,amount_vnd,created_at,expires_at,updated_at,channel,telegram_chat_id,discount_vnd,coupon_code)
        values(order_id_value,encode(extensions.digest(('tg:'||p_chat_id||':'||p_update_id),'sha256'),'hex'),
          encode(extensions.digest(encode(extensions.gen_random_bytes(32),'hex'),'sha256'),'hex'),locale_value,'mock-telegram-v1',now(),
          'pending_payment',total,now(),now()+interval '15 minutes',now(),'TELEGRAM',p_chat_id,discount,upper(p_coupon));
      for x in select ci.product_id,ci.quantity from public.telegram_mock_cart_items ci
        where ci.chat_id=p_chat_id and ci.expires_at>now() order by ci.product_id loop
        select * into p from public.web_store_products where id=x.product_id for update;
        update public.web_store_products set stock_reserved=stock_reserved+x.quantity,updated_at=now() where id=p.id;
        insert into public.web_store_order_items(order_id,product_id,sku_snapshot,title_snapshot,quantity,unit_price_vnd,unit_cost_vnd,source_type)
          values(order_id_value,p.id,p.sku,p.title,x.quantity,p.price_vnd,p.cost_vnd,p.source_type);
      end loop;
      if p_coupon is not null then
        update public.telegram_test_coupons set uses=uses+1 where code=upper(p_coupon);
        insert into public.telegram_test_coupon_orders(order_id,code,chat_id) values(order_id_value,upper(p_coupon),p_chat_id);
      end if;
      delete from public.telegram_mock_cart_items where chat_id=p_chat_id;
      body:=case locale_value when 'vi' then 'Đơn MOCK ' else 'MOCK order ' end||order_id_value::text
        ||E'\n'||case locale_value when 'vi' then 'Tổng: ' else 'Total: ' end||total::text||' VND'
        ||E'\n'||case locale_value when 'vi' then 'Giảm: ' else 'Discount: ' end||discount::text||' VND'
        ||E'\n'||case locale_value when 'vi' then 'Hết hạn sau 15 phút. Thanh toán đang tắt; không có QR hay giao hàng.' else 'Expires in 15 minutes. Payment is disabled; no QR or fulfillment is available.' end;
      markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
        jsonb_build_array(jsonb_build_object('text','Order details','callback_data','shop:order:'||order_id_value::text)),
        jsonb_build_array(jsonb_build_object('text','My orders','callback_data','shop:orders'))));
    end if;
  elsif p_action='orders' then
    select coalesce(jsonb_agg(jsonb_build_array(jsonb_build_object('text',left(ord.id::text,12)||' · '||ord.amount_vnd::text||' VND · '||ord.state,
      'callback_data','shop:order:'||ord.id::text)) order by ord.created_at desc),'[]'::jsonb) into rows_json
      from (select id,amount_vnd,state,created_at from public.web_store_orders where channel='TELEGRAM' and telegram_chat_id=p_chat_id order by created_at desc limit 10) ord;
    body:=case when jsonb_array_length(rows_json)=0 then case locale_value when 'vi' then 'Bạn chưa có đơn hàng.' else 'You have no orders yet.' end
      else case locale_value when 'vi' then '10 đơn gần nhất của bạn:' else 'Your 10 most recent orders:' end end;
    markup:=jsonb_build_object('inline_keyboard',rows_json||jsonb_build_array(jsonb_build_array(jsonb_build_object('text','🏠 Home','callback_data','shop:home'))));
  elsif p_action='detail' then
    select * into o from public.web_store_orders where id=p_order_id and channel='TELEGRAM' and telegram_chat_id=p_chat_id;
    if not found then return public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,
      case locale_value when 'vi' then 'Không tìm thấy đơn hàng.' else 'Order not found.' end); end if;
    body:=case locale_value when 'vi' then 'Đơn ' else 'Order ' end||o.id::text||E'\n'||o.state||E'\n'
      ||case locale_value when 'vi' then 'Tổng: ' else 'Total: ' end||o.amount_vnd::text||' VND'||E'\n'
      ||coalesce((select string_agg(title_snapshot||' ×'||quantity,E'\n' order by id) from public.web_store_order_items where order_id=o.id),'')
      ||E'\n'||case locale_value when 'vi' then 'Hết hạn: ' else 'Expires: ' end||to_char(o.expires_at,'YYYY-MM-DD HH24:MI UTC');
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      case when o.state='pending_payment' then jsonb_build_array(jsonb_build_object('text','Cancel test order','callback_data','shop:order:cancel:'||o.id::text)) else jsonb_build_array() end,
      jsonb_build_array(jsonb_build_object('text','My orders','callback_data','shop:orders'))));
  else
    select * into o from public.web_store_orders where id=p_order_id and channel='TELEGRAM' and telegram_chat_id=p_chat_id for update;
    if not found then return public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,
      case locale_value when 'vi' then 'Không tìm thấy đơn hàng.' else 'Order not found.' end); end if;
    if o.state<>'pending_payment' or exists(select 1 from public.web_store_payment_intents where order_id=o.id) then
      return public.telegram_order_error_reply(p_update_id,p_chat_id,locale_value,
        case locale_value when 'vi' then 'Đơn này không thể hủy.' else 'This order cannot be cancelled.' end);
    end if;
    update public.web_store_products w set stock_reserved=greatest(0,w.stock_reserved-itemrow.qty),updated_at=now()
      from (select product_id,sum(quantity)::integer qty from public.web_store_order_items where order_id=o.id group by product_id) itemrow where w.id=itemrow.product_id;
    update public.web_store_orders ord set state='cancelled',updated_at=now() where ord.id=o.id;
    if o.coupon_code is not null then delete from public.telegram_test_coupon_orders where order_id=o.id; update public.telegram_test_coupons set uses=greatest(uses-1,0) where code=o.coupon_code; end if;
    body:=case locale_value when 'vi' then 'Đã hủy đơn MOCK.' else 'MOCK order cancelled.' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','My orders','callback_data','shop:orders'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup) values(p_update_id,p_chat_id,locale_value,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

-- Add checkout to the existing cart render only when the server-side cart has
-- lines. Catalog amounts still come from the database at order creation.
create or replace function public.accept_telegram_cart_action(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_action text,p_product_id uuid default null
) returns jsonb language plpgsql security definer set search_path='' as $$
declare locale_value text:=p_locale; outcome jsonb;
begin
  select pref.locale into locale_value from public.telegram_user_preferences pref
    where pref.chat_id=p_chat_id and pref.expires_at>now();
  locale_value:=coalesce(locale_value,p_locale);
  outcome:=public.accept_telegram_cart_action_core(p_update_id,p_chat_id,locale_value,p_action,p_product_id);
  if p_action='view' and outcome->>'status'='queued'
    and exists(select 1 from public.telegram_mock_cart_items where chat_id=p_chat_id and expires_at>now()) then
    update public.telegram_outbox set reply_markup=jsonb_set(reply_markup,'{inline_keyboard}',
      coalesce(reply_markup->'inline_keyboard','[]'::jsonb)||jsonb_build_array(jsonb_build_array(
        jsonb_build_object('text',case locale_value when 'vi' then '✅ Tạo đơn MOCK' else '✅ Create MOCK order' end,
          'callback_data','shop:checkout'))),true)
      where update_id=p_update_id and reply_markup is not null;
  end if;
  return outcome;
end;
$$;
alter function public.accept_telegram_store_screen(bigint,bigint,text,text,integer,text)
  rename to accept_telegram_store_screen_core;
revoke all on function public.accept_telegram_store_screen_core(bigint,bigint,text,text,integer,text)
  from public,anon,authenticated,service_role;
create or replace function public.accept_telegram_store_screen(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_screen text,p_page integer,p_category_key text default null
) returns jsonb language plpgsql security definer set search_path='' as $$
declare outcome jsonb;
begin
  outcome:=public.accept_telegram_store_screen_core(p_update_id,p_chat_id,p_locale,p_screen,p_page,p_category_key);
  if p_screen='home' and outcome->>'status'='queued' then
    update public.telegram_outbox set reply_markup=jsonb_set(reply_markup,'{inline_keyboard}',
      coalesce(reply_markup->'inline_keyboard','[]'::jsonb)||jsonb_build_array(jsonb_build_array(
        jsonb_build_object('text',case p_locale when 'vi' then '📦 Đơn hàng của tôi' else '📦 My orders' end,
          'callback_data','shop:orders'))),true)
      where update_id=p_update_id and reply_markup is not null;
  end if;
  return outcome;
end;
$$;

create or replace function public.expire_telegram_mock_orders() returns integer
language plpgsql security definer set search_path='' as $$
declare n integer:=0; o record;
begin
  for o in select id,coupon_code from public.web_store_orders where channel='TELEGRAM' and state='pending_payment' and expires_at<=now() for update skip locked loop
    update public.web_store_products w set stock_reserved=greatest(0,w.stock_reserved-itemrow.qty),updated_at=now()
      from (select product_id,sum(quantity)::integer qty from public.web_store_order_items where order_id=o.id group by product_id) itemrow where w.id=itemrow.product_id;
    update public.web_store_orders ord set state='expired',updated_at=now() where ord.id=o.id;
    if o.coupon_code is not null then delete from public.telegram_test_coupon_orders where order_id=o.id; update public.telegram_test_coupons set uses=greatest(uses-1,0) where code=o.coupon_code; end if;
    n:=n+1;
  end loop;
  return n;
end;
$$;
revoke all on function public.telegram_order_action(bigint,bigint,bigint,text,text,uuid,text,text,text,text),public.expire_telegram_mock_orders() from public,anon,authenticated;
grant execute on function public.telegram_order_action(bigint,bigint,bigint,text,text,uuid,text,text,text,text),public.expire_telegram_mock_orders() to service_role;
revoke all on function public.telegram_order_error_reply(bigint,bigint,text,text) from public,anon,authenticated;
grant execute on function public.telegram_order_error_reply(bigint,bigint,text,text) to service_role;
revoke all on function public.accept_telegram_cart_action(bigint,bigint,text,text,uuid) from public,anon,authenticated;
grant execute on function public.accept_telegram_cart_action(bigint,bigint,text,text,uuid) to service_role;
revoke all on function public.accept_telegram_store_screen(bigint,bigint,text,text,integer,text) from public,anon,authenticated;
grant execute on function public.accept_telegram_store_screen(bigint,bigint,text,text,integer,text) to service_role;
commit;
