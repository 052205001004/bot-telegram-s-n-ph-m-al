begin;

-- Private Telegram cart for MOCK catalog products only. No checkout, payment,
-- stock reservation, supplier calls, or order creation are implemented here.
create table public.telegram_mock_cart_items (
  chat_id bigint not null check (chat_id > 0),
  product_id uuid not null references public.web_store_products(id) on delete cascade,
  quantity integer not null check (quantity between 1 and 10),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '7 days'),
  primary key (chat_id, product_id),
  check (expires_at > updated_at)
);
alter table public.telegram_mock_cart_items enable row level security;
revoke all on table public.telegram_mock_cart_items from public, anon, authenticated, service_role;

create or replace function public.accept_telegram_cart_action(
  p_update_id bigint, p_chat_id bigint, p_locale text, p_action text, p_product_id uuid default null
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  inserted integer;
  product_row public.web_store_products%rowtype;
  current_quantity integer;
  body text;
  markup jsonb;
  rows_json jsonb;
  total bigint;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
     or p_locale is null or p_locale not in ('vi','en')
     or p_action is null or p_action not in ('view','add','remove','clear','clear_confirm','clear_cancel')
     or (p_action in ('add','remove') and p_product_id is null)
     or (p_action not in ('add','remove') and p_product_id is not null) then
    return jsonb_build_object('status','invalid_update');
  end if;

  -- Serialize actions per private chat, then discard expired cart state.
  perform pg_catalog.pg_advisory_xact_lock(p_chat_id);
  insert into public.telegram_update_receipts(update_id) values (p_update_id) on conflict do nothing;
  get diagnostics inserted = row_count;
  if inserted = 0 then return jsonb_build_object('status','duplicate'); end if;
  delete from public.telegram_mock_cart_items where chat_id = p_chat_id and expires_at <= now();

  if p_action = 'add' then
    select * into product_row from public.web_store_products
      where id = p_product_id and active and show_telegram and source_mode = 'MOCK'
        and (source_type <> 'SUPPLIER_API' or source_product_key is not null)
      for share;
    if not found then
      body := case p_locale when 'vi' then 'Sản phẩm không còn được hiển thị trong cửa hàng thử nghiệm.' else 'This product is no longer available in the mock storefront.' end;
      markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(
        jsonb_build_object('text',case p_locale when 'vi' then '🛒 Giỏ hàng' else '🛒 Cart' end,'callback_data','shop:cart'),
        jsonb_build_object('text',case p_locale when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products'))));
      insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup) values(p_update_id,p_chat_id,p_locale,body,markup);
      return jsonb_build_object('status','queued');
    end if;
    select quantity into current_quantity from public.telegram_mock_cart_items
      where chat_id = p_chat_id and product_id = p_product_id for update;
    current_quantity := coalesce(current_quantity, 0);
    if current_quantity >= 10 or product_row.stock_on_hand - product_row.stock_reserved < current_quantity + 1
       or (current_quantity=0 and (select count(*) from public.telegram_mock_cart_items where chat_id=p_chat_id)>=10) then
      body := case when current_quantity>=10 then
        case p_locale when 'vi' then 'Đã đạt giới hạn 10 sản phẩm cho mặt hàng này.' else 'The 10-item limit for this product has been reached.' end
        when (select count(*) from public.telegram_mock_cart_items where chat_id=p_chat_id)>=10 and current_quantity=0 then
        case p_locale when 'vi' then 'Giỏ hàng chỉ hỗ trợ tối đa 10 mặt hàng khác nhau.' else 'The cart supports up to 10 distinct products.' end
        else case p_locale when 'vi' then 'Tồn kho thử nghiệm không đủ để thêm sản phẩm này.' else 'Mock stock is insufficient for this item.' end end;
      markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(
        jsonb_build_object('text',case p_locale when 'vi' then '🛒 Giỏ hàng' else '🛒 Cart' end,'callback_data','shop:cart'),
        jsonb_build_object('text',case p_locale when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products'))));
      insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup) values(p_update_id,p_chat_id,p_locale,body,markup);
      return jsonb_build_object('status','queued');
    end if;
    insert into public.telegram_mock_cart_items(chat_id,product_id,quantity,updated_at,expires_at)
      values(p_chat_id,p_product_id,1,now(),now()+interval '7 days')
      on conflict(chat_id,product_id) do update set quantity=excluded.quantity+public.telegram_mock_cart_items.quantity,
        updated_at=now(),expires_at=now()+interval '7 days';
  elsif p_action = 'remove' then
    delete from public.telegram_mock_cart_items where chat_id=p_chat_id and product_id=p_product_id;
  elsif p_action = 'clear_confirm' then
    delete from public.telegram_mock_cart_items where chat_id=p_chat_id;
  end if;

  if p_action = 'clear' then
    body := case p_locale when 'vi' then 'Xóa toàn bộ giỏ hàng thử nghiệm?' else 'Clear the entire mock cart?' end;
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then 'Xóa giỏ hàng' else 'Confirm clear' end,'callback_data','shop:cart:clear:yes'),
                        jsonb_build_object('text',case p_locale when 'vi' then 'Hủy' else 'Cancel' end,'callback_data','shop:cart:clear:no')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu chính' else '↩️ Main menu' end,'callback_data','shop:home'))));
  else
    select coalesce(jsonb_agg(jsonb_build_array(
      jsonb_build_object('text',left(case when p_locale='vi' then p.title else coalesce(nullif(p.title_en,''),p.title) end,42)
        ||' ×'||c.quantity||' · '||(p.price_vnd*c.quantity)::text||'đ',
        'callback_data','shop:cart:remove:'||p.id::text)) order by p.title,p.sku),'[]'::jsonb),
      coalesce(sum(p.price_vnd*c.quantity),0)::bigint
      into rows_json,total
    from public.telegram_mock_cart_items c join public.web_store_products p on p.id=c.product_id
    where c.chat_id=p_chat_id and c.expires_at>now() and p.active and p.show_telegram and p.source_mode='MOCK';
    if jsonb_array_length(rows_json)=0 then
      body := case p_locale when 'vi' then 'Giỏ hàng đang trống. Đặt hàng và thanh toán hiện vẫn tắt.' else 'Your cart is empty. Ordering and payment are disabled.' end;
    else
      select left(coalesce(string_agg((case when p_locale='vi' then p.title else coalesce(nullif(p.title_en,''),p.title) end)
        ||' ×'||c.quantity||' — '||(p.price_vnd*c.quantity)::text||' VND',E'\n' order by p.title,p.sku),''),3500)
        into body from public.telegram_mock_cart_items c join public.web_store_products p on p.id=c.product_id
        where c.chat_id=p_chat_id and c.expires_at>now() and p.active and p.show_telegram and p.source_mode='MOCK';
      body := body || E'\n\n' || case p_locale when 'vi' then 'Tạm tính: ' else 'Subtotal: ' end || total::text || ' VND'
        || E'\n' || case p_locale when 'vi' then 'Đây chỉ là giỏ MOCK; đặt hàng và thanh toán đang tắt.' else 'This is a MOCK cart; ordering and payment are disabled.' end;
      rows_json := rows_json || jsonb_build_array(jsonb_build_array(jsonb_build_object(
        'text',case p_locale when 'vi' then '🧹 Xóa giỏ hàng' else '🧹 Clear cart' end,'callback_data','shop:cart:clear')));
    end if;
    markup := jsonb_build_object('inline_keyboard',rows_json || jsonb_build_array(jsonb_build_array(
      jsonb_build_object('text',case p_locale when 'vi' then '🛍 Tiếp tục xem' else '🛍 Continue browsing' end,'callback_data','shop:products'),
      jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu chính' else '↩️ Main menu' end,'callback_data','shop:home'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,p_locale,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

-- Product detail exposes add-to-cart and view-cart buttons. Cart actions never
-- create orders or invoke payment or supplier APIs.
create or replace function public.telegram_queue_product_query(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_action text,p_query text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare inserted integer; query_value text:=btrim(coalesce(p_query,'')); body text; markup jsonb; rows_json jsonb; product_id_value uuid;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0
     or p_locale is null or p_locale not in ('vi','en')
     or p_action is null or p_action not in ('search','product','category') or length(query_value)<1 or length(query_value)>80
     or (p_action='product' and query_value !~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$')
     or (p_action='category' and query_value !~ '^[a-z0-9][a-z0-9_-]{0,45}$') then
    return jsonb_build_object('status','invalid_update'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  if p_action in ('search','category') then
    select coalesce(jsonb_agg(jsonb_build_array(jsonb_build_object(
      'text',left(case when p_locale='vi' then title else coalesce(nullif(title_en,''),title) end,60)
        ||' · '||price_vnd::text||'đ','callback_data','shop:product:'||id::text)) order by featured desc,sort_order,sku),'[]'::jsonb)
      into rows_json from (select id,sku,title,title_en,price_vnd,featured,sort_order from public.web_store_products
        where active and show_telegram and source_mode='MOCK'
          and (source_type<>'SUPPLIER_API' or source_product_key is not null)
          and (p_action<>'category' or exists(select 1 from public.web_store_categories c where c.category_key=query_value and c.active))
          and ((p_action='category' and category_key=query_value) or (p_action='search' and position(lower(query_value) in lower(concat_ws(' ',sku,title,title_en,description,description_en)))>0))
        order by featured desc,sort_order,sku limit 8) p;
    markup:=jsonb_build_object('inline_keyboard',rows_json||jsonb_build_array(jsonb_build_array(
      jsonb_build_object('text',case p_locale when 'vi' then '🛒 Giỏ hàng' else '🛒 Cart' end,'callback_data','shop:cart'),
      jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu chính' else '↩️ Main menu' end,'callback_data','shop:home'))));
    select left(coalesce(string_agg((case when p_locale='vi' then title else coalesce(nullif(title_en,''),title) end)
      ||E'\nSKU: '||sku||E'\n'||price_vnd::text||' VND',E'\n\n' order by featured desc,sort_order,sku),
      case p_locale when 'vi' then 'Không tìm thấy sản phẩm phù hợp.' else 'No matching products found.' end),3700)
      into body from (select sku,title,title_en,price_vnd,featured,sort_order from public.web_store_products
        where active and show_telegram and source_mode='MOCK'
          and (source_type<>'SUPPLIER_API' or source_product_key is not null)
          and (p_action<>'category' or exists(select 1 from public.web_store_categories c where c.category_key=query_value and c.active))
          and ((p_action='category' and category_key=query_value) or (p_action='search' and position(lower(query_value) in lower(concat_ws(' ',sku,title,title_en,description,description_en)))>0))
        order by featured desc,sort_order,sku limit 8) p;
  else
    select id into product_id_value from public.web_store_products where upper(sku)=upper(query_value)
      and active and show_telegram and source_mode='MOCK'
      and (source_type<>'SUPPLIER_API' or source_product_key is not null);
    select left((case when p_locale='vi' then title else coalesce(nullif(title_en,''),title) end)||E'\nSKU: '||sku
      ||E'\n'||case when p_locale='vi' then 'Giá: ' else 'Price: ' end||price_vnd::text||' VND'
      ||E'\n'||case when stock_on_hand>stock_reserved then case when p_locale='vi' then 'Còn hàng: ' else 'Available: ' end||(stock_on_hand-stock_reserved)::text
        else case when p_locale='vi' then 'Hết hàng' else 'Out of stock' end end
      ||case when coalesce(description,'')='' and coalesce(description_en,'')='' then '' else E'\n'||case when p_locale='vi' then coalesce(nullif(description,''),description_en) else coalesce(nullif(description_en,''),description) end end
      ||case when coalesce(duration_label,'')='' then '' else E'\n'||case when p_locale='vi' then 'Thời hạn: ' else 'Duration: ' end||duration_label end
      ||case when coalesce(warranty_policy,'')='' then '' else E'\n'||case when p_locale='vi' then 'Bảo hành: ' else 'Warranty: ' end||warranty_policy end,3700)
      into body from public.web_store_products where id=product_id_value;
    if body is null then body:=case p_locale when 'vi' then 'Không tìm thấy sản phẩm hoặc sản phẩm chưa được đăng.' else 'Product not found or not published.' end; end if;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(case when product_id_value is null then jsonb_build_object('text',case p_locale when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products')
        else jsonb_build_object('text',case p_locale when 'vi' then '➕ Thêm vào giỏ' else '➕ Add to cart' end,'callback_data','shop:cart:add:'||product_id_value::text) end),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🛒 Giỏ hàng' else '🛒 Cart' end,'callback_data','shop:cart')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu chính' else '↩️ Main menu' end,'callback_data','shop:home'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup) values(p_update_id,p_chat_id,p_locale,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

revoke all on function public.accept_telegram_cart_action(bigint,bigint,text,text,uuid),
  public.telegram_queue_product_query(bigint,bigint,text,text,text) from public,anon,authenticated;
grant execute on function public.accept_telegram_cart_action(bigint,bigint,text,text,uuid),
  public.telegram_queue_product_query(bigint,bigint,text,text,text) to service_role;

commit;
