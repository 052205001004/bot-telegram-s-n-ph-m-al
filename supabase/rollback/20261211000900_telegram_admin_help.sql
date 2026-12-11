begin;

-- Restore the previous static `/admin` reply while preserving `/language`, `/menu`,
-- replay protection, and the existing service-role-only RPC boundary.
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

revoke all on function public.accept_telegram_command(bigint, bigint, text, text)
  from public, anon, authenticated;
grant execute on function public.accept_telegram_command(bigint, bigint, text, text)
  to service_role;

commit;
