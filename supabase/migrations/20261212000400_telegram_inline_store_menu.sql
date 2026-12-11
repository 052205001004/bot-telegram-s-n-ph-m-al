begin;

-- Telegram storefront menu: durable inline keyboards and callback replies.
-- Only active MOCK products explicitly published to Telegram are exposed.
alter table public.telegram_outbox add column if not exists reply_markup jsonb;

create table if not exists public.telegram_pending_actions (
  chat_id bigint primary key check (chat_id > 0),
  action text not null check (action = 'search'),
  expires_at timestamptz not null,
  created_at timestamptz not null default now()
);
alter table public.telegram_pending_actions enable row level security;
revoke all on table public.telegram_pending_actions from public, anon, authenticated, service_role;

create table if not exists public.telegram_user_preferences (
  chat_id bigint primary key check (chat_id > 0),
  locale text not null check (locale in ('vi', 'en')),
  updated_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '180 days'),
  check (expires_at > updated_at)
);
alter table public.telegram_user_preferences enable row level security;
revoke all on table public.telegram_user_preferences from public, anon, authenticated, service_role;

create or replace function public.claim_telegram_outbox()
returns jsonb language plpgsql security definer set search_path = '' as $$
declare item public.telegram_outbox%rowtype;
begin
  select * into item from public.telegram_outbox
  where status = 'queued' order by created_at, update_id for update skip locked limit 1;
  if not found then return null; end if;
  update public.telegram_outbox set status = 'sending', attempts = 1, updated_at = now()
    where update_id = item.update_id;
  return jsonb_build_object('update_id', item.update_id, 'chat_id', item.chat_id,
    'locale', item.locale, 'message_text', item.message_text, 'reply_markup', item.reply_markup);
end;
$$;

create or replace function public.finish_telegram_outbox(p_update_id bigint, p_sent boolean)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare changed integer;
begin
  update public.telegram_outbox
    set status = case when p_sent is true then 'sent' else 'review' end,
        chat_id = null, locale = null, reply_markup = null,
        message_text = case when redact_after_delivery then '[redacted after delivery]' else message_text end,
        redact_after_delivery = false,
        sent_at = case when p_sent is true then now() else null end, updated_at = now()
    where update_id = p_update_id and status = 'sending';
  get diagnostics changed = row_count;
  return jsonb_build_object('updated', changed = 1);
end;
$$;

create or replace function public.review_stale_telegram_outbox()
returns jsonb language plpgsql security definer set search_path = '' as $$
declare changed integer;
begin
  update public.telegram_outbox set status='review',chat_id=null,locale=null,reply_markup=null,
      message_text=case when redact_after_delivery then '[redacted after delivery]' else message_text end,
      redact_after_delivery=false,updated_at=now()
    where status='sending' and updated_at<now()-interval '5 minutes';
  get diagnostics changed=row_count;
  return jsonb_build_object('reviewed',changed);
end;
$$;

create or replace function public.accept_telegram_start(p_update_id bigint, p_chat_id bigint, p_locale text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare body text; markup jsonb;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
     or p_locale not in ('vi','en') then return jsonb_build_object('status','invalid_update'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  if not found then return jsonb_build_object('status','duplicate'); end if;
  delete from public.telegram_pending_actions where expires_at <= now();
  body := case p_locale when 'vi' then
    'LHBAppPremiumAI Shop | Tài khoản AI & App Premium' || E'\nMọi ứng dụng Premium – Một nơi duy nhất.'
    || E'\n\nChọn một mục bên dưới. Đang ở chế độ thử nghiệm; đặt hàng và thanh toán vẫn tắt.'
    else 'LHBAppPremiumAI Shop | AI & Premium Apps' || E'\nAll Your Premium Apps in One Place.'
    || E'\n\nChoose an option below. Ordering and payments are disabled in this test environment.' end;
  markup := jsonb_build_object('inline_keyboard', jsonb_build_array(
    jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products')),
    jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '📂 Danh mục' else '📂 Categories' end,'callback_data','shop:categories')),
    jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🔎 Tìm kiếm' else '🔎 Search' end,'callback_data','shop:search')),
    jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🌐 Ngôn ngữ' else '🌐 Language' end,'callback_data','shop:language')),
    jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🛟 Hỗ trợ' else '🛟 Support' end,'url','https://t.me/Lehoaibao09'))
  ));
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,p_locale,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

create or replace function public.accept_telegram_command(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_command text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare body text; markup jsonb;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0
     or p_locale not in ('vi','en') or p_command not in ('admin','language','menu') then
    return jsonb_build_object('status','invalid_update'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  if not found then return jsonb_build_object('status','duplicate'); end if;
  if p_command='language' then
    body:=case p_locale when 'vi' then 'Chọn ngôn ngữ sử dụng trong cửa hàng:' else 'Choose the store language:' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text','🇻🇳 Tiếng Việt','callback_data','shop:language:vi')),
      jsonb_build_array(jsonb_build_object('text','🇬🇧 English','callback_data','shop:language:en')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu' else '↩️ Menu' end,'callback_data','shop:home'))));
  elsif p_command='admin' then
    body:=case p_locale when 'vi' then 'Quản trị chỉ dành cho chủ shop. Mở Admin Dashboard để tiếp tục.' else 'Owner-only administration. Open the Admin Dashboard to continue.' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '👑 Admin Dashboard' else '👑 Admin Dashboard' end,'url','https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/admin')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu' else '↩️ Menu' end,'callback_data','shop:home'))));
  else
    body:=case p_locale when 'vi' then 'Chọn một mục của LHBAppPremiumAI Shop:' else 'Choose an LHBAppPremiumAI Shop option:' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '📂 Danh mục' else '📂 Categories' end,'callback_data','shop:categories')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🔎 Tìm kiếm' else '🔎 Search' end,'callback_data','shop:search')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🌐 Ngôn ngữ' else '🌐 Language' end,'callback_data','shop:language')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🛟 Hỗ trợ' else '🛟 Support' end,'url','https://t.me/Lehoaibao09'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,p_locale,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

create or replace function public.accept_telegram_catalog(p_update_id bigint,p_chat_id bigint,p_locale text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare body text; markup jsonb; rows_json jsonb; inserted integer;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0 or p_locale not in ('vi','en') then
    return jsonb_build_object('status','invalid_update'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  select coalesce(jsonb_agg(jsonb_build_array(jsonb_build_object(
      'text',left(case when p_locale='vi' then title else coalesce(nullif(title_en,''),title) end,60)
        || ' · ' || price_vnd::text || 'đ',
      'callback_data','shop:product:'||id::text)) order by featured desc,sort_order,sku),'[]'::jsonb)
    into rows_json from (select id,sku,title,title_en,price_vnd,featured,sort_order from public.web_store_products
      where active and show_telegram and source_mode='MOCK'
        and (source_type<>'SUPPLIER_API' or source_product_key is not null)
      order by featured desc,sort_order,sku limit 8) p;
  markup:=jsonb_build_object('inline_keyboard',rows_json||jsonb_build_array(jsonb_build_array(
      jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu chính' else '↩️ Main menu' end,'callback_data','shop:home'))));
  select left(coalesce(string_agg((case when p_locale='vi' then title else coalesce(nullif(title_en,''),title) end)
      || E'\nSKU: '||sku||E'\n'||price_vnd::text||' VND',E'\n\n' order by featured desc,sort_order,sku),
      case p_locale when 'vi' then 'Chưa có sản phẩm đang hiển thị.' else 'No products are currently available.' end),3700)
    into body from (select sku,title,title_en,price_vnd,featured,sort_order from public.web_store_products
      where active and show_telegram and source_mode='MOCK'
        and (source_type<>'SUPPLIER_API' or source_product_key is not null)
      order by featured desc,sort_order,sku limit 8) p;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,p_locale,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

create or replace function public.telegram_queue_product_query(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_action text,p_query text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare inserted integer; query_value text:=btrim(coalesce(p_query,'')); body text; markup jsonb; rows_json jsonb;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0 or p_locale not in ('vi','en')
     or p_action not in ('search','product','category') or length(query_value)<1 or length(query_value)>80
     or (p_action='product' and query_value !~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$')
     or (p_action='category' and query_value !~ '^[a-z0-9][a-z0-9_-]{0,45}$') then
    return jsonb_build_object('status','invalid_update'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  if p_action in ('search','category') then
    select coalesce(jsonb_agg(jsonb_build_array(jsonb_build_object(
      'text',left(case when p_locale='vi' then title else coalesce(nullif(title_en,''),title) end,60)
        || ' · '||price_vnd::text||'đ','callback_data','shop:product:'||id::text))
      order by featured desc,sort_order,sku),'[]'::jsonb) into rows_json
    from (select id,sku,title,title_en,price_vnd,featured,sort_order from public.web_store_products
      where active and show_telegram and source_mode='MOCK'
        and (source_type<>'SUPPLIER_API' or source_product_key is not null)
        and (p_action<>'category' or exists(select 1 from public.web_store_categories c where c.category_key=query_value and c.active))
        and ((p_action='category' and category_key=query_value) or (p_action='search' and position(lower(query_value) in lower(concat_ws(' ',sku,title,title_en,description,description_en)))>0))
      order by featured desc,sort_order,sku limit 8) p;
    markup:=jsonb_build_object('inline_keyboard',rows_json||jsonb_build_array(jsonb_build_array(
      jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu chính' else '↩️ Main menu' end,'callback_data','shop:home'))));
    select left(coalesce(string_agg((case when p_locale='vi' then title else coalesce(nullif(title_en,''),title) end)
      || E'\nSKU: '||sku||E'\n'||price_vnd::text||' VND',E'\n\n' order by featured desc,sort_order,sku),
      case p_locale when 'vi' then 'Không tìm thấy sản phẩm phù hợp.' else 'No matching products found.' end),3700)
    into body from (select sku,title,title_en,price_vnd,featured,sort_order from public.web_store_products
      where active and show_telegram and source_mode='MOCK'
        and (source_type<>'SUPPLIER_API' or source_product_key is not null)
        and (p_action<>'category' or exists(select 1 from public.web_store_categories c where c.category_key=query_value and c.active))
        and ((p_action='category' and category_key=query_value) or (p_action='search' and position(lower(query_value) in lower(concat_ws(' ',sku,title,title_en,description,description_en)))>0))
      order by featured desc,sort_order,sku limit 8) p;
    if p_action='category' then
      body:=case p_locale when 'vi' then 'Danh mục: ' else 'Category: ' end||query_value||E'\n\n'||body;
    end if;
  else
    select left((case when p_locale='vi' then title else coalesce(nullif(title_en,''),title) end)
      ||E'\nSKU: '||sku||E'\n'||case when p_locale='vi' then 'Giá: ' else 'Price: ' end||price_vnd::text||' VND'
      ||E'\n'||case when stock_on_hand>stock_reserved then case when p_locale='vi' then 'Còn hàng: ' else 'Available: ' end||(stock_on_hand-stock_reserved)::text
        else case when p_locale='vi' then 'Hết hàng' else 'Out of stock' end end
      ||case when coalesce(description,'')='' and coalesce(description_en,'')='' then '' else E'\n'||case when p_locale='vi' then coalesce(nullif(description,''),description_en) else coalesce(nullif(description_en,''),description) end end
      ||case when coalesce(duration_label,'')='' then '' else E'\n'||case when p_locale='vi' then 'Thời hạn: ' else 'Duration: ' end||duration_label end
      ||case when coalesce(warranty_policy,'')='' then '' else E'\n'||case when p_locale='vi' then 'Bảo hành: ' else 'Warranty: ' end||warranty_policy end,3700)
      into body from public.web_store_products where upper(sku)=upper(query_value) and active and show_telegram and source_mode='MOCK'
        and (source_type<>'SUPPLIER_API' or source_product_key is not null);
    if body is null then body:=case p_locale when 'vi' then 'Không tìm thấy sản phẩm hoặc sản phẩm chưa được đăng.' else 'Product not found or not published.' end; end if;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu chính' else '↩️ Main menu' end,'callback_data','shop:home'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,p_locale,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

create or replace function public.accept_telegram_product_query(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_action text,p_query text
) returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  return public.telegram_queue_product_query(p_update_id,p_chat_id,p_locale,p_action,p_query);
end;
$$;

create or replace function public.accept_telegram_callback(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_action text,p_product_id uuid default null,p_category_key text default null
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare inserted integer; body text; markup jsonb; rows_json jsonb;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0 or p_locale is null or p_locale not in ('vi','en')
     or p_action not in ('home','products','categories','search','language','product','category')
     or (p_action='product' and p_product_id is null) or (p_action<>'product' and p_product_id is not null) then
    return jsonb_build_object('status','invalid_update'); end if;
  if p_action='products' then return public.accept_telegram_catalog(p_update_id,p_chat_id,p_locale); end if;
  if p_action='product' then
    select sku into body from public.web_store_products where id=p_product_id and active and show_telegram and source_mode='MOCK';
    if body is null then return public.telegram_queue_product_query(p_update_id,p_chat_id,p_locale,'product','not-a-real-sku'); end if;
    return public.telegram_queue_product_query(p_update_id,p_chat_id,p_locale,'product',body);
  end if;
  if p_action='category' then
    if p_category_key is null or p_category_key !~ '^[a-z0-9][a-z0-9_-]{0,45}$' then return jsonb_build_object('status','invalid_update'); end if;
    return public.telegram_queue_product_query(p_update_id,p_chat_id,p_locale,'category',p_category_key);
  elsif p_category_key is not null then return jsonb_build_object('status','invalid_update'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  delete from public.telegram_pending_actions where expires_at<=now();
  if p_action='language' then
    body:=case p_locale when 'vi' then 'Chọn ngôn ngữ của cửa hàng:' else 'Choose the store language:' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text','🇻🇳 Tiếng Việt','callback_data','shop:language:vi')),
      jsonb_build_array(jsonb_build_object('text','🇬🇧 English','callback_data','shop:language:en')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu chính' else '↩️ Main menu' end,'callback_data','shop:home'))));
  elsif p_action='search' then
    insert into public.telegram_pending_actions(chat_id,action,expires_at)
      values(p_chat_id,'search',now()+interval '5 minutes')
      on conflict(chat_id) do update set action='search',expires_at=excluded.expires_at,created_at=now();
    body:=case p_locale when 'vi' then 'Nhập tên hoặc SKU sản phẩm để tìm kiếm:' else 'Enter a product name or SKU to search:' end;
    markup:=jsonb_build_object('force_reply',true,'selective',true,'input_field_placeholder',case p_locale when 'vi' then 'Tên hoặc SKU' else 'Name or SKU' end);
  elsif p_action='categories' then
    select coalesce(jsonb_agg(jsonb_build_array(jsonb_build_object('text',left(case when p_locale='vi' then title_vi else coalesce(nullif(title_en,''),title_vi) end,55),'callback_data','shop:category:'||category_key)) order by sort_order,category_key),'[]'::jsonb)
      into rows_json from (select category_key,title_vi,title_en,sort_order from public.web_store_categories where active and length(category_key)<=46 order by sort_order,category_key limit 8) c;
    body:=case p_locale when 'vi' then 'Chọn danh mục sản phẩm:' else 'Choose a product category:' end;
    if jsonb_array_length(rows_json)=0 then body:=case p_locale when 'vi' then 'Chưa có danh mục đang hiển thị.' else 'No categories are currently available.' end; end if;
    markup:=jsonb_build_object('inline_keyboard',rows_json||jsonb_build_array(jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '↩️ Menu chính' else '↩️ Main menu' end,'callback_data','shop:home'))));
  else
    body:=case p_locale when 'vi' then 'Chọn một mục của LHBAppPremiumAI Shop:' else 'Choose an LHBAppPremiumAI Shop option:' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🔎 Tìm kiếm' else '🔎 Search' end,'callback_data','shop:search')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🌐 Ngôn ngữ' else '🌐 Language' end,'callback_data','shop:language')),
      jsonb_build_array(jsonb_build_object('text',case p_locale when 'vi' then '🛟 Hỗ trợ' else '🛟 Support' end,'url','https://t.me/Lehoaibao09'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,p_locale,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

create or replace function public.accept_telegram_language_preference(
  p_update_id bigint,p_chat_id bigint,p_fallback_locale text,p_selection text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare reply text; effective_locale text; markup jsonb; inserted integer;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0
     or p_fallback_locale is null
     or p_fallback_locale not in ('vi','en') then return jsonb_build_object('status','invalid_update'); end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;
  if p_selection in ('vi','en') then
    insert into public.telegram_user_preferences(chat_id,locale,updated_at,expires_at)
      values(p_chat_id,p_selection,now(),now()+interval '180 days')
      on conflict(chat_id) do update set locale=excluded.locale,updated_at=excluded.updated_at,expires_at=excluded.expires_at;
    effective_locale:=p_selection;
    reply:=case p_selection when 'vi' then 'Đã chuyển ngôn ngữ sang Tiếng Việt.' else 'Language changed to English.' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text',case p_selection when 'vi' then '🛍 Sản phẩm' else '🛍 Products' end,'callback_data','shop:products')),
      jsonb_build_array(jsonb_build_object('text',case p_selection when 'vi' then '🔎 Tìm kiếm' else '🔎 Search' end,'callback_data','shop:search')),
      jsonb_build_array(jsonb_build_object('text',case p_selection when 'vi' then '🌐 Ngôn ngữ' else '🌐 Language' end,'callback_data','shop:language')),
      jsonb_build_array(jsonb_build_object('text',case p_selection when 'vi' then '🛟 Hỗ trợ' else '🛟 Support' end,'url','https://t.me/Lehoaibao09'))));
  else
    effective_locale:=p_fallback_locale;
    reply:=case effective_locale when 'vi' then 'Chọn ngôn ngữ bằng nút bên dưới:' else 'Choose a language below:' end;
    markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text','🇻🇳 Tiếng Việt','callback_data','shop:language:vi')),
      jsonb_build_array(jsonb_build_object('text','🇬🇧 English','callback_data','shop:language:en'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,effective_locale,reply,markup);
  return jsonb_build_object('status','queued');
end;
$$;

create or replace function public.resolve_telegram_locale(p_chat_id bigint,p_fallback_locale text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare selected_locale text;
begin
  if p_chat_id is null or p_chat_id<=0 or p_fallback_locale not in ('vi','en') then return jsonb_build_object('locale','en'); end if;
  delete from public.telegram_user_preferences where chat_id=p_chat_id and expires_at<=now();
  select locale into selected_locale from public.telegram_user_preferences where chat_id=p_chat_id and expires_at>now();
  return jsonb_build_object('locale',coalesce(selected_locale,p_fallback_locale));
end;
$$;

create or replace function public.accept_telegram_search_text(
  p_update_id bigint,p_chat_id bigint,p_locale text,p_query text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare pending integer;
begin
  if p_update_id is null or p_update_id<0 or p_chat_id is null or p_chat_id<=0 or p_locale is null or p_locale not in ('vi','en')
     or length(btrim(coalesce(p_query,'')))<1 or length(btrim(coalesce(p_query,'')))>80 then
    return jsonb_build_object('status','invalid_update'); end if;
  delete from public.telegram_pending_actions where expires_at<=now();
  delete from public.telegram_pending_actions where chat_id=p_chat_id and action='search' and expires_at>now();
  get diagnostics pending=row_count;
  if pending=0 then return jsonb_build_object('status','not_pending'); end if;
  return public.telegram_queue_product_query(p_update_id,p_chat_id,p_locale,'search',p_query);
end;
$$;

revoke all on function public.telegram_queue_product_query(bigint,bigint,text,text,text),
  public.accept_telegram_search_text(bigint,bigint,text,text),
  public.accept_telegram_callback(bigint,bigint,text,text,uuid,text)
  from public,anon,authenticated;
grant execute on function public.telegram_queue_product_query(bigint,bigint,text,text,text),
  public.accept_telegram_search_text(bigint,bigint,text,text),
  public.accept_telegram_callback(bigint,bigint,text,text,uuid,text)
  to service_role;
revoke all on function public.claim_telegram_outbox(),
  public.finish_telegram_outbox(bigint,boolean),public.review_stale_telegram_outbox(),
  public.accept_telegram_start(bigint,bigint,text),
  public.accept_telegram_command(bigint,bigint,text,text),
  public.accept_telegram_catalog(bigint,bigint,text),
  public.accept_telegram_product_query(bigint,bigint,text,text,text),
  public.accept_telegram_language_preference(bigint,bigint,text,text),
  public.resolve_telegram_locale(bigint,text)
  from public,anon,authenticated;
grant execute on function public.claim_telegram_outbox(),
  public.accept_telegram_start(bigint,bigint,text),
  public.accept_telegram_command(bigint,bigint,text,text),
  public.accept_telegram_catalog(bigint,bigint,text),
  public.accept_telegram_product_query(bigint,bigint,text,text,text),
  public.accept_telegram_language_preference(bigint,bigint,text,text),
  public.resolve_telegram_locale(bigint,text)
  to service_role;

commit;
