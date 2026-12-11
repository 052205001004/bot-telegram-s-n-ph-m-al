begin;

-- Paginated, branded Telegram storefront screens and explicit mock-cart quantity
-- selection. Customer identity, orders, warranty and stock alerts are deliberately
-- not represented here because the current schema cannot safely scope them.

create or replace function public.accept_telegram_store_screen(
  p_update_id bigint, p_chat_id bigint, p_locale text, p_screen text,
  p_page integer default 1, p_category_key text default null
) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  inserted integer;
  body text;
  markup jsonb;
  rows_json jsonb := '[]'::jsonb;
  nav_json jsonb := '[]'::jsonb;
  page_value integer := greatest(1, coalesce(p_page, 1));
  page_count integer := 1;
  total_count integer := 0;
  screen_title text;
  locale_value text := p_locale;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
     or p_locale is null or p_locale not in ('vi','en') or p_screen is null or p_screen not in ('home','products','featured','categories','category','search')
     or page_value > 10000
     or (p_screen = 'category' and (p_category_key is null or p_category_key !~ '^[a-z0-9][a-z0-9_-]{0,45}$'))
     or (p_screen <> 'category' and p_category_key is not null) then
    return jsonb_build_object('status','invalid_update');
  end if;
  insert into public.telegram_update_receipts(update_id) values (p_update_id) on conflict do nothing;
  get diagnostics inserted = row_count;
  if inserted = 0 then return jsonb_build_object('status','duplicate'); end if;

  select pref.locale into locale_value from public.telegram_user_preferences pref
    where pref.chat_id = p_chat_id and pref.expires_at > now();
  locale_value := coalesce(locale_value, p_locale);
  if p_screen <> 'search' then
    delete from public.telegram_pending_actions where chat_id = p_chat_id;
  end if;

  if p_screen = 'home' then
    body := case locale_value when 'vi' then
      'LHBAppPremiumAI Shop | Tài khoản AI & App Premium' || E'\nMọi ứng dụng Premium – Một nơi duy nhất.'
      || E'\n\nChọn mục bạn cần. Danh mục hiện là dữ liệu MOCK; đặt hàng và thanh toán đang tắt.'
      else 'LHBAppPremiumAI Shop | AI & Premium Apps' || E'\nAll Your Premium Apps in One Place.'
      || E'\n\nChoose what you need. Catalog data is MOCK; ordering and payment are disabled.' end;
    markup := jsonb_build_object('inline_keyboard', jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products'), jsonb_build_object('text',case locale_value when 'vi' then '⭐ Nổi bật' else '⭐ Featured' end,'callback_data','shop:featured')),
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '📂 Danh mục' else '📂 Categories' end,'callback_data','shop:categories'), jsonb_build_object('text',case locale_value when 'vi' then '🔎 Tìm kiếm' else '🔎 Search' end,'callback_data','shop:search')),
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🛒 Giỏ hàng' else '🛒 Cart' end,'callback_data','shop:cart'), jsonb_build_object('text',case locale_value when 'vi' then '🌐 Ngôn ngữ' else '🌐 Language' end,'callback_data','shop:language')),
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🛟 Hỗ trợ' else '🛟 Support' end,'url','https://t.me/Lehoaibao09'))));
  elsif p_screen = 'search' then
    delete from public.telegram_pending_actions where expires_at<=now();
    insert into public.telegram_pending_actions(chat_id,action,expires_at)
      values(p_chat_id,'search',now()+interval '5 minutes')
      on conflict(chat_id) do update set action='search',expires_at=excluded.expires_at,created_at=now();
    body := case locale_value when 'vi' then '🔎 Tìm kiếm sản phẩm' || E'\nNhập tên hoặc SKU trong vòng 5 phút.'
      else '🔎 Search products' || E'\nEnter a product name or SKU within 5 minutes.' end;
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products')),
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🏠 Trang chủ' else '🏠 Home' end,'callback_data','shop:home'))));
  else
    if p_screen = 'categories' then
      screen_title := case locale_value when 'vi' then '📂 Danh mục sản phẩm' else '📂 Product categories' end;
      select count(*) into total_count from public.web_store_categories c
        where c.active and exists (select 1 from public.web_store_products p where p.category_key=c.category_key and p.active and p.show_telegram and p.source_mode='MOCK');
      page_count := greatest(1, ceil(total_count::numeric / 6)::integer);
      page_value := least(page_value, page_count);
      select coalesce(jsonb_agg(jsonb_build_array(jsonb_build_object(
          'text',left(case when locale_value='vi' then title_vi else coalesce(nullif(title_en,''),title_vi) end,55),
          'callback_data','shop:category:'||category_key||':1')) order by sort_order,category_key),'[]'::jsonb)
        into rows_json from (select c.category_key,c.title_vi,c.title_en,c.sort_order from public.web_store_categories c
          where c.active and exists (select 1 from public.web_store_products p where p.category_key=c.category_key and p.active and p.show_telegram and p.source_mode='MOCK')
          order by c.sort_order,c.category_key offset ((page_value-1)*6) limit 6) c;
      body := screen_title || case when page_count>1 then E'\n' || page_value::text || '/' || page_count::text else '' end;
    else
      if p_screen = 'featured' then screen_title := case locale_value when 'vi' then '⭐ Sản phẩm nổi bật' else '⭐ Featured products' end;
      elsif p_screen = 'category' then
        select case when locale_value='vi' then c.title_vi else coalesce(nullif(c.title_en,''),c.title_vi) end into screen_title
          from public.web_store_categories c where c.category_key=p_category_key and c.active;
        if screen_title is null then screen_title := case locale_value when 'vi' then 'Danh mục không còn khả dụng' else 'Category is no longer available' end; end if;
        screen_title := (case locale_value when 'vi' then '📂 Danh mục: ' else '📂 Category: ' end) || screen_title;
      else screen_title := case locale_value when 'vi' then '🛍 Tất cả sản phẩm' else '🛍 All products' end;
      end if;
      select count(*) into total_count from public.web_store_products p
        where p.active and p.show_telegram and p.source_mode='MOCK'
          and (p.source_type<>'SUPPLIER_API' or p.source_product_key is not null)
          and (p_screen<>'featured' or p.featured)
          and (p_screen<>'category' or p.category_key=p_category_key);
      page_count := greatest(1, ceil(total_count::numeric / 6)::integer);
      page_value := least(page_value,page_count);
      select coalesce(jsonb_agg(jsonb_build_array(jsonb_build_object(
        'text',left(case when locale_value='vi' then title else coalesce(nullif(title_en,''),title) end,42)
          ||' · '||price_vnd::text||'đ','callback_data','shop:product:'||id::text)) order by featured desc,sort_order,sku),'[]'::jsonb)
        into rows_json from (select p.id,p.sku,p.title,p.title_en,p.price_vnd,p.featured,p.sort_order from public.web_store_products p
          where p.active and p.show_telegram and p.source_mode='MOCK'
            and (p.source_type<>'SUPPLIER_API' or p.source_product_key is not null)
            and (p_screen<>'featured' or p.featured)
            and (p_screen<>'category' or p.category_key=p_category_key)
          order by p.featured desc,p.sort_order,p.sku offset ((page_value-1)*6) limit 6) p;
      select coalesce(string_agg((case when locale_value='vi' then title else coalesce(nullif(title_en,''),title) end)
        ||E'\n'||case when stock_on_hand>stock_reserved then case when locale_value='vi' then 'Còn hàng: ' else 'Available: ' end||(stock_on_hand-stock_reserved)::text
          else case when locale_value='vi' then 'Hết hàng' else 'Out of stock' end end
        ||case when coalesce(duration_label,'')='' then '' else E' · '||case when locale_value='vi' then 'Thời hạn ' else 'Duration ' end||duration_label end
        ||E' · '||price_vnd::text||' VND',E'\n\n' order by featured desc,sort_order,sku),
        case locale_value when 'vi' then 'Chưa có sản phẩm trong mục này.' else 'No products are available in this section.' end)
        into body from (select p.sku,p.title,p.title_en,p.price_vnd,p.stock_on_hand,p.stock_reserved,p.duration_label,p.featured,p.sort_order
          from public.web_store_products p where p.active and p.show_telegram and p.source_mode='MOCK'
            and (p.source_type<>'SUPPLIER_API' or p.source_product_key is not null)
            and (p_screen<>'featured' or p.featured) and (p_screen<>'category' or p.category_key=p_category_key)
          order by p.featured desc,p.sort_order,p.sku offset ((page_value-1)*6) limit 6) p;
      body := screen_title || case when page_count>1 then E'\n' || page_value::text || '/' || page_count::text else '' end || E'\n\n' || body;
    end if;
    if page_count > 1 then
      nav_json := jsonb_build_array(
        case when page_value>1 then jsonb_build_object('text','‹','callback_data',case when p_screen='category' then 'shop:c:'||p_category_key||':'||(page_value-1)::text else 'shop:page:'||p_screen||':'||(page_value-1)::text end) else null end,
        jsonb_build_object('text',page_value::text||'/'||page_count::text,'callback_data',case when p_screen='category' then 'shop:c:'||p_category_key||':'||page_value::text else 'shop:page:'||p_screen||':'||page_value::text end),
        case when page_value<page_count then jsonb_build_object('text','›','callback_data',case when p_screen='category' then 'shop:c:'||p_category_key||':'||(page_value+1)::text else 'shop:page:'||p_screen||':'||(page_value+1)::text end) else null end);
      select coalesce(jsonb_agg(x),'[]'::jsonb) into nav_json from jsonb_array_elements(nav_json) x where x <> 'null'::jsonb;
      rows_json := rows_json || jsonb_build_array(nav_json);
    end if;
    if p_screen='categories' then
      rows_json := rows_json || jsonb_build_array(jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '⭐ Nổi bật' else '⭐ Featured' end,'callback_data','shop:featured')));
    else
      rows_json := rows_json || jsonb_build_array(jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '📂 Danh mục' else '📂 Categories' end,'callback_data','shop:categories'),jsonb_build_object('text',case locale_value when 'vi' then '🛒 Giỏ hàng' else '🛒 Cart' end,'callback_data','shop:cart')));
    end if;
    rows_json := rows_json || jsonb_build_array(jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🔎 Tìm kiếm' else '🔎 Search' end,'callback_data','shop:search'),jsonb_build_object('text',case locale_value when 'vi' then '🏠 Trang chủ' else '🏠 Home' end,'callback_data','shop:home')));
    markup := jsonb_build_object('inline_keyboard',rows_json);
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,locale_value,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

create or replace function public.accept_telegram_cart_quantity(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_product_id uuid,p_quantity integer
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  inserted integer; available integer; old_quantity integer; total bigint; body text; lines_text text; rows_json jsonb; markup jsonb; locale_value text:=p_locale;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0 or p_locale is null or p_locale not in ('vi','en')
     or p_product_id is null or p_quantity is null or p_quantity not between 0 and 10 then return jsonb_build_object('status','invalid_update'); end if;
  perform pg_catalog.pg_advisory_xact_lock(p_chat_id);
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  select pref.locale into locale_value from public.telegram_user_preferences pref where pref.chat_id=p_chat_id and pref.expires_at>now();
  locale_value:=coalesce(locale_value,p_locale);
  select p.stock_on_hand-p.stock_reserved,c.quantity into available,old_quantity
    from public.web_store_products p left join public.telegram_mock_cart_items c on c.product_id=p.id and c.chat_id=p_chat_id and c.expires_at>now()
    where p.id=p_product_id and p.active and p.show_telegram and p.source_mode='MOCK'
      and (p.source_type<>'SUPPLIER_API' or p.source_product_key is not null) for update of p;
  if not found then
    body:=case locale_value when 'vi' then 'Sản phẩm không còn khả dụng. Giỏ hàng chưa được thay đổi.' else 'This product is no longer available. Your cart was not changed.' end;
  elsif p_quantity>available or p_quantity>10 then
    body:=case locale_value when 'vi' then 'Số lượng vượt tồn kho thử nghiệm hiện có; giỏ hàng chưa được thay đổi.' else 'That quantity exceeds current mock stock; your cart was not changed.' end;
  elsif p_quantity=0 then
    delete from public.telegram_mock_cart_items where chat_id=p_chat_id and product_id=p_product_id;
    body:=case locale_value when 'vi' then 'Đã xóa sản phẩm khỏi giỏ hàng.' else 'Item removed from your cart.' end;
  elsif coalesce(old_quantity,0)=0 then
    body:=case locale_value when 'vi' then 'Thêm sản phẩm trước khi chọn số lượng.' else 'Add the item before changing its quantity.' end;
  else
    update public.telegram_mock_cart_items set quantity=p_quantity,updated_at=now(),expires_at=now()+interval '7 days'
      where chat_id=p_chat_id and product_id=p_product_id;
    body:=case locale_value when 'vi' then 'Đã cập nhật số lượng trong giỏ MOCK.' else 'Mock cart quantity updated.' end;
  end if;
  select coalesce(sum(p.price_vnd*c.quantity),0)::bigint,
    coalesce(string_agg((case when locale_value='vi' then p.title else coalesce(nullif(p.title_en,''),p.title) end)
      ||' ×'||c.quantity||' — '||(p.price_vnd*c.quantity)::text||' VND',E'\n' order by p.title,p.sku),'')
    into total,lines_text from public.telegram_mock_cart_items c
    join public.web_store_products p on p.id=c.product_id where c.chat_id=p_chat_id and c.expires_at>now() and p.active and p.show_telegram and p.source_mode='MOCK';
  select coalesce(jsonb_agg(jsonb_build_array(
      case when c.quantity>1 then jsonb_build_object('text','−','callback_data','shop:cart:qty:'||p.id::text||':'||(c.quantity-1)::text) else jsonb_build_object('text','−','callback_data','shop:cart:qty:'||p.id::text||':0') end,
      jsonb_build_object('text','×'||c.quantity,'callback_data','shop:cart'),
      case when c.quantity<10 and p.stock_on_hand-p.stock_reserved>c.quantity then jsonb_build_object('text','+','callback_data','shop:cart:qty:'||p.id::text||':'||(c.quantity+1)::text) else null end
    ) order by p.title,p.sku),'[]'::jsonb) into rows_json from public.telegram_mock_cart_items c
      join public.web_store_products p on p.id=c.product_id where c.chat_id=p_chat_id and c.expires_at>now() and p.active and p.show_telegram and p.source_mode='MOCK';
  select coalesce(jsonb_agg(filtered_row order by row_number),'[]'::jsonb) into rows_json
    from jsonb_array_elements(rows_json) with ordinality as r(row_json,row_number)
    cross join lateral (select coalesce(jsonb_agg(btn),'[]'::jsonb) as filtered_row
      from jsonb_array_elements(r.row_json) btn where btn <> 'null'::jsonb) cleaned
    where jsonb_array_length(filtered_row)>0;
  if jsonb_array_length(rows_json)>0 then
    body:=body||E'\n\n'||lines_text||E'\n'||case locale_value when 'vi' then 'Tổng tạm tính: ' else 'Subtotal: ' end||total::text||' VND'
      ||E'\n'||case locale_value when 'vi' then 'Đặt hàng và thanh toán vẫn tắt.' else 'Ordering and payment remain disabled.' end;
  else
    body:=body||E'\n\n'||case locale_value when 'vi' then 'Giỏ hàng đang trống.' else 'Your cart is empty.' end;
  end if;
  markup:=jsonb_build_object('inline_keyboard',rows_json||jsonb_build_array(
    jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🛍 Tiếp tục xem' else '🛍 Browse products' end,'callback_data','shop:products')),
    jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🏠 Trang chủ' else '🏠 Home' end,'callback_data','shop:home'))));
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup) values(p_update_id,p_chat_id,locale_value,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

-- Keep explicit Vietnamese as the default while honoring a saved VI/EN choice
-- inside the existing command/callback/cart routes without an extra DB round trip.
alter function public.accept_telegram_callback(bigint,bigint,text,text,uuid,text)
  rename to accept_telegram_callback_core;
alter function public.accept_telegram_cart_action(bigint,bigint,text,text,uuid)
  rename to accept_telegram_cart_action_core;
alter function public.accept_telegram_search_text(bigint,bigint,text,text)
  rename to accept_telegram_search_text_core;
revoke all on function public.accept_telegram_callback_core(bigint,bigint,text,text,uuid,text),
  public.accept_telegram_cart_action_core(bigint,bigint,text,text,uuid),
  public.accept_telegram_search_text_core(bigint,bigint,text,text)
  from public,anon,authenticated,service_role;

create or replace function public.accept_telegram_product_query(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_action text,p_query text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare locale_value text:=p_locale; outcome jsonb;
begin
  select pref.locale into locale_value from public.telegram_user_preferences pref
    where pref.chat_id=p_chat_id and pref.expires_at>now();
  locale_value:=coalesce(locale_value,p_locale);
  outcome:=public.telegram_queue_product_query(p_update_id,p_chat_id,locale_value,p_action,p_query);
  if p_action='product' and outcome->>'status'='queued' then
    update public.telegram_outbox set reply_markup=jsonb_set(reply_markup,'{inline_keyboard,0,0,text}',
      to_jsonb(case locale_value when 'vi' then '↩️ Quay lại sản phẩm' else '↩️ Back to products' end),false)
      where update_id=p_update_id and reply_markup is not null;
  end if;
  return outcome;
end;
$$;

create or replace function public.accept_telegram_callback(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_action text,
  p_product_id uuid default null,p_category_key text default null
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare locale_value text:=p_locale; outcome jsonb;
begin
  select pref.locale into locale_value from public.telegram_user_preferences pref
    where pref.chat_id=p_chat_id and pref.expires_at>now();
  locale_value:=coalesce(locale_value,p_locale);
  outcome:=public.accept_telegram_callback_core(p_update_id,p_chat_id,locale_value,p_action,p_product_id,p_category_key);
  if p_action='product' and outcome->>'status'='queued' then
    update public.telegram_outbox set reply_markup=jsonb_set(reply_markup,'{inline_keyboard,0,0,text}',
      to_jsonb(case locale_value when 'vi' then '↩️ Quay lại sản phẩm' else '↩️ Back to products' end),false)
      where update_id=p_update_id and reply_markup is not null;
  end if;
  return outcome;
end;
$$;

create or replace function public.accept_telegram_cart_action(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_action text,p_product_id uuid default null
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare locale_value text:=p_locale;
begin
  select pref.locale into locale_value from public.telegram_user_preferences pref
    where pref.chat_id=p_chat_id and pref.expires_at>now();
  return public.accept_telegram_cart_action_core(p_update_id,p_chat_id,coalesce(locale_value,p_locale),p_action,p_product_id);
end;
$$;

create or replace function public.accept_telegram_search_text(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_query text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare locale_value text:=p_locale;
begin
  select pref.locale into locale_value from public.telegram_user_preferences pref
    where pref.chat_id=p_chat_id and pref.expires_at>now();
  return public.accept_telegram_search_text_core(p_update_id,p_chat_id,coalesce(locale_value,p_locale),p_query);
end;
$$;

create or replace function public.accept_telegram_command(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_command text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare body text; markup jsonb; locale_value text:=p_locale; inserted integer;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0
     or p_locale is null or p_locale not in ('vi','en') or p_command not in ('admin','language','menu') then
    return jsonb_build_object('status','invalid_update'); end if;
  select pref.locale into locale_value from public.telegram_user_preferences pref where pref.chat_id=p_chat_id and pref.expires_at>now();
  locale_value:=coalesce(locale_value,p_locale);
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  if p_command='admin' then
    body:=case locale_value when 'vi' then
      'Quản trị chỉ dành cho chủ shop đã xác minh. Dùng Dashboard để quản lý sản phẩm và đơn. Lệnh owner: /admin_product_add <JSON>, /admin_product_state <UUID> <draft|published|hidden|archived>. Checkout đang tắt.'
      else 'Owner-only administration. Use the Dashboard to manage products and orders. Owner commands: /admin_product_add <JSON>, /admin_product_state <UUID> <draft|published|hidden|archived>. Checkout is disabled.' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text','👑 Admin Dashboard','url','https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/admin')),
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🏠 Trang chủ' else '🏠 Home' end,'callback_data','shop:home'))));
  elsif p_command='language' then
    body:=case locale_value when 'vi' then 'Chọn ngôn ngữ:' else 'Choose a language:' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text','🇻🇳 Tiếng Việt','callback_data','shop:language:vi')),
      jsonb_build_array(jsonb_build_object('text','🇬🇧 English','callback_data','shop:language:en')),
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then '🏠 Trang chủ' else '🏠 Home' end,'callback_data','shop:home'))));
  else
    body:=case locale_value when 'vi' then 'Mở menu LHBAppPremiumAI Shop.' else 'Open the LHBAppPremiumAI Shop menu.' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(
      jsonb_build_object('text',case locale_value when 'vi' then '🏠 Trang chủ' else '🏠 Home' end,'callback_data','shop:home'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,locale_value,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

create or replace function public.accept_telegram_language_preference(
  p_update_id bigint,p_chat_id bigint,p_fallback_locale text,p_selection text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare reply text; effective_locale text; markup jsonb; inserted integer;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0
     or p_fallback_locale is null or p_fallback_locale not in ('vi','en')
     or p_selection is null or p_selection not in ('','vi','en','off') then return jsonb_build_object('status','invalid_update'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  if p_selection in ('vi','en') then
    insert into public.telegram_user_preferences(chat_id,locale,updated_at,expires_at)
      values(p_chat_id,p_selection,now(),now()+interval '180 days')
      on conflict(chat_id) do update set locale=excluded.locale,updated_at=excluded.updated_at,expires_at=excluded.expires_at;
    effective_locale:=p_selection;
    reply:=case p_selection when 'vi' then 'Đã chuyển sang Tiếng Việt.' else 'Language changed to English.' end;
  elsif p_selection='off' then
    delete from public.telegram_user_preferences where chat_id=p_chat_id;
    effective_locale:=p_fallback_locale;
    reply:=case effective_locale when 'vi' then 'Đã trở về ngôn ngữ mặc định: Tiếng Việt.' else 'Saved language preference cleared.' end;
  else
    effective_locale:=p_fallback_locale;
    reply:=case effective_locale when 'vi' then 'Chọn ngôn ngữ cửa hàng:' else 'Choose the store language:' end;
  end if;
  if p_selection in ('vi','en','off') then
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case effective_locale when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products')),
      jsonb_build_array(jsonb_build_object('text',case effective_locale when 'vi' then '🏠 Trang chủ' else '🏠 Home' end,'callback_data','shop:home'))));
  else
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text','🇻🇳 Tiếng Việt','callback_data','shop:language:vi')),
      jsonb_build_array(jsonb_build_object('text','🇬🇧 English','callback_data','shop:language:en')),
      jsonb_build_array(jsonb_build_object('text',case effective_locale when 'vi' then '🏠 Trang chủ' else '🏠 Home' end,'callback_data','shop:home'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,effective_locale,reply,markup);
  return jsonb_build_object('status','queued');
end;
$$;

revoke all on function public.accept_telegram_store_screen(bigint,bigint,text,text,integer,text),
  public.accept_telegram_cart_quantity(bigint,bigint,text,uuid,integer),
  public.accept_telegram_search_text(bigint,bigint,text,text),
  public.accept_telegram_product_query(bigint,bigint,text,text,text),
  public.accept_telegram_callback(bigint,bigint,text,text,uuid,text),
  public.accept_telegram_cart_action(bigint,bigint,text,text,uuid),
  public.accept_telegram_command(bigint,bigint,text,text),
  public.accept_telegram_language_preference(bigint,bigint,text,text) from public,anon,authenticated;
grant execute on function public.accept_telegram_store_screen(bigint,bigint,text,text,integer,text),
  public.accept_telegram_cart_quantity(bigint,bigint,text,uuid,integer),
  public.accept_telegram_search_text(bigint,bigint,text,text),
  public.accept_telegram_product_query(bigint,bigint,text,text,text),
  public.accept_telegram_callback(bigint,bigint,text,text,uuid,text),
  public.accept_telegram_cart_action(bigint,bigint,text,text,uuid),
  public.accept_telegram_command(bigint,bigint,text,text),
  public.accept_telegram_language_preference(bigint,bigint,text,text) to service_role;

commit;
