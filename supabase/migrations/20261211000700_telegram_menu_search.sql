begin;

-- Staging-safe Telegram menu, product search, and product detail replies.
-- Only active MOCK products explicitly published to Telegram can be returned.
-- No costs, customer credentials, orders, or supplier purchase data are exposed.

create or replace function public.accept_telegram_command(
  p_update_id bigint,
  p_chat_id bigint,
  p_locale text,
  p_command text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare reply text;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
      or p_locale not in ('vi', 'en') or p_command not in ('admin', 'language', 'menu') then
    return jsonb_build_object('status', 'invalid_update');
  end if;

  if p_command = 'admin' then
    reply := case p_locale
      when 'vi' then 'Chức năng quản trị chưa được kích hoạt. Vui lòng liên hệ chủ shop.'
      else 'Admin tools are not enabled yet. Please contact the shop owner.'
    end;
  elsif p_command = 'language' then
    reply := case p_locale
      when 'vi' then 'Chọn ngôn ngữ chưa khả dụng. Bot đang dùng ngôn ngữ Telegram của bạn.'
      else 'Language selection is not available yet. The bot is using your Telegram language.'
    end;
  else
    reply := case p_locale
      when 'vi' then 'LHBAppPremiumAI Shop' || E'\nMọi ứng dụng Premium – Một nơi duy nhất.'
        || E'\n\n/products — xem danh mục'
        || E'\n/search <từ khóa> — tìm sản phẩm'
        || E'\n/product <SKU> — xem chi tiết'
        || E'\n\nHỗ trợ: @Lehoaibao09'
        || E'\nĐang ở chế độ thử nghiệm; thanh toán và đặt hàng chưa bật.'
      else 'LHBAppPremiumAI Shop' || E'\nAll Your Premium Apps in One Place.'
        || E'\n\n/products — browse catalog'
        || E'\n/search <keyword> — search products'
        || E'\n/product <SKU> — product details'
        || E'\n\nSupport: @Lehoaibao09'
        || E'\nTesting mode; payments and orders are disabled.'
    end;
  end if;

  insert into public.telegram_update_receipts(update_id) values (p_update_id)
    on conflict (update_id) do nothing;
  if not found then return jsonb_build_object('status', 'duplicate'); end if;

  insert into public.telegram_outbox(update_id, chat_id, locale, message_text)
    values (p_update_id, p_chat_id, p_locale, reply);
  return jsonb_build_object('status', 'queued');
end;
$$;

create function public.accept_telegram_product_query(
  p_update_id bigint,
  p_chat_id bigint,
  p_locale text,
  p_action text,
  p_query text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  inserted integer;
  query_value text := btrim(coalesce(p_query, ''));
  reply text;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
      or p_locale not in ('vi', 'en') or p_action not in ('search', 'product')
      or length(query_value) < 1 or length(query_value) > 80
      or (p_action = 'product' and query_value !~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$') then
    return jsonb_build_object('status', 'invalid_update');
  end if;

  insert into public.telegram_update_receipts(update_id) values (p_update_id)
    on conflict (update_id) do nothing;
  get diagnostics inserted = row_count;
  if inserted = 0 then return jsonb_build_object('status', 'duplicate'); end if;

  if p_action = 'search' then
    select left(coalesce(string_agg(result.line, E'\n\n' order by result.featured desc, result.sort_order, result.sku),
      case p_locale when 'vi' then 'Không tìm thấy sản phẩm phù hợp. Dùng /search <từ khóa> để thử lại.'
        else 'No matching products. Try /search <keyword>.' end), 3700)
      into reply
    from (
      select p.sku, p.featured, p.sort_order,
        (case when p_locale = 'vi' then p.title else coalesce(nullif(p.title_en, ''), p.title) end)
          || E'\nSKU: ' || p.sku
          || E'\n' || p.price_vnd::text || ' VND'
          || E'\n' || case when p.stock_on_hand > p.stock_reserved
            then case p_locale when 'vi' then 'Còn hàng: ' else 'Available: ' end || (p.stock_on_hand - p.stock_reserved)::text
            else case p_locale when 'vi' then 'Hết hàng' else 'Out of stock' end end as line
      from public.web_store_products p
      where p.active and p.show_telegram and p.source_mode = 'MOCK'
        and (p.source_type <> 'SUPPLIER_API' or p.source_product_key is not null)
        and position(lower(query_value) in lower(concat_ws(' ', p.sku, p.title, p.title_en, p.description, p.description_en))) > 0
      order by p.featured desc, p.sort_order, p.sku
      limit 10
    ) result;
  else
    select left(
      (case when p_locale = 'vi' then p.title else coalesce(nullif(p.title_en, ''), p.title) end)
        || E'\nSKU: ' || p.sku
        || E'\n' || case p_locale when 'vi' then 'Giá: ' else 'Price: ' end || p.price_vnd::text || ' VND'
        || E'\n' || case when p.stock_on_hand > p.stock_reserved
          then case p_locale when 'vi' then 'Còn hàng: ' else 'Available: ' end || (p.stock_on_hand - p.stock_reserved)::text
          else case p_locale when 'vi' then 'Hết hàng' else 'Out of stock' end end
        || case when coalesce(p.description, '') = '' and coalesce(p.description_en, '') = '' then ''
          else E'\n' || case p_locale when 'vi' then coalesce(nullif(p.description, ''), p.description_en)
            else coalesce(nullif(p.description_en, ''), p.description) end end
        || case when coalesce(p.duration_label, '') = '' then ''
          else E'\n' || case p_locale when 'vi' then 'Thời hạn: ' else 'Duration: ' end || p.duration_label end
        || case when coalesce(p.warranty_policy, '') = '' then ''
          else E'\n' || case p_locale when 'vi' then 'Bảo hành: ' else 'Warranty: ' end || p.warranty_policy end,
      3700)
      into reply
    from public.web_store_products p
    where upper(p.sku) = upper(query_value) and p.active and p.show_telegram and p.source_mode = 'MOCK'
      and (p.source_type <> 'SUPPLIER_API' or p.source_product_key is not null);
    if reply is null then
      reply := case p_locale when 'vi' then 'Không tìm thấy sản phẩm hoặc sản phẩm chưa được đăng.'
        else 'Product not found or not published.' end;
    end if;
  end if;

  insert into public.telegram_outbox(update_id, chat_id, locale, message_text)
    values (p_update_id, p_chat_id, p_locale, reply);
  return jsonb_build_object('status', 'queued');
end;
$$;

revoke all on function public.accept_telegram_command(bigint, bigint, text, text) from public, anon, authenticated;
grant execute on function public.accept_telegram_command(bigint, bigint, text, text) to service_role;
revoke all on function public.accept_telegram_product_query(bigint, bigint, text, text, text) from public, anon, authenticated;
grant execute on function public.accept_telegram_product_query(bigint, bigint, text, text, text) to service_role;

commit;
