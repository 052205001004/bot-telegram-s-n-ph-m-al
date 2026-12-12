begin;

create or replace function public.accept_telegram_store_screen(
  p_update_id bigint, p_chat_id bigint, p_locale text, p_screen text,
  p_page integer, p_category_key text default null
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  outcome jsonb;
  locale_value text;
  order_count bigint;
  body text;
  markup jsonb;
begin
  if p_screen in ('account', 'support') then
    if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
       or p_locale is null or p_locale not in ('vi', 'en')
       or p_page is distinct from 1 or p_category_key is not null then
      return jsonb_build_object('status', 'invalid_update');
    end if;

    insert into public.telegram_update_receipts(update_id) values (p_update_id)
      on conflict do nothing;
    if not found then return jsonb_build_object('status', 'duplicate'); end if;

    select locale into locale_value from public.telegram_user_preferences
      where chat_id = p_chat_id and expires_at > now();
    locale_value := coalesce(locale_value, p_locale);
    delete from public.telegram_pending_actions where chat_id = p_chat_id;
    markup := jsonb_build_array(
      jsonb_build_array(jsonb_build_object(
        'text', case locale_value when 'vi' then 'Liên hệ hỗ trợ' else 'Contact support' end,
        'url', 'https://t.me/Lehoaibao09')),
      jsonb_build_array(jsonb_build_object(
        'text', case locale_value when 'vi' then 'Trang chủ' else 'Home' end,
        'callback_data', 'shop:home')));

    if p_screen = 'account' then
      select count(*) into order_count from public.web_store_orders
        where channel = 'TELEGRAM' and telegram_chat_id = p_chat_id;
      body := case locale_value when 'vi' then E'Tài khoản của tôi\nSố đơn Telegram: '
        else E'My account\nTelegram orders: ' end || order_count::text;
      markup := jsonb_build_array(jsonb_build_array(jsonb_build_object(
        'text', case locale_value when 'vi' then 'Đơn hàng của tôi' else 'My orders' end,
        'callback_data', 'shop:orders'))) || markup;
    else
      body := case locale_value when 'vi' then
        E'Hỗ trợ đơn hàng\nKhi liên hệ, hãy cung cấp mã đơn nếu có. Không gửi mật khẩu, OTP hoặc mã phiên.'
        else E'Order support\nInclude your order ID if available. Do not send passwords, OTPs, or session tokens.' end;
    end if;
    insert into public.telegram_outbox(update_id, chat_id, locale, message_text, reply_markup)
      values(p_update_id, p_chat_id, locale_value, body, jsonb_build_object('inline_keyboard', markup));
    return jsonb_build_object('status', 'queued');
  end if;

  outcome := public.accept_telegram_store_screen_core(
    p_update_id, p_chat_id, p_locale, p_screen, p_page, p_category_key);
  if p_screen = 'home' and outcome->>'status' = 'queued' then
    update public.telegram_outbox
      set reply_markup = jsonb_set(reply_markup, '{inline_keyboard}',
        coalesce(reply_markup->'inline_keyboard', '[]'::jsonb) ||
        jsonb_build_array(jsonb_build_array(
          jsonb_build_object('text', case locale when 'vi' then '📦 Đơn hàng của tôi' else '📦 My orders' end,
            'callback_data', 'shop:orders'),
          jsonb_build_object('text', case locale when 'vi' then 'Tài khoản' else 'Account' end,
            'callback_data', 'shop:account'))), true)
      where update_id = p_update_id and reply_markup is not null;
  end if;
  return outcome;
end;
$$;

revoke execute on function public.accept_telegram_store_screen(bigint,bigint,text,text,integer,text)
  from public, anon, authenticated;
grant execute on function public.accept_telegram_store_screen(bigint,bigint,text,text,integer,text)
  to service_role;

commit;
