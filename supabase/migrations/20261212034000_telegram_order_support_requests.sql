begin;

create table public.telegram_order_support_requests (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.web_store_orders(id),
  kind text not null check (kind in ('support', 'warranty')),
  state text not null default 'open' check (state in ('open', 'closed')),
  created_at timestamptz not null default now()
);
create unique index telegram_order_one_open_request
  on public.telegram_order_support_requests(order_id, kind) where state = 'open';
alter table public.telegram_order_support_requests enable row level security;
revoke all on public.telegram_order_support_requests from public, anon, authenticated, service_role;

create function public.accept_telegram_order_support_request(
  p_update_id bigint, p_chat_id bigint, p_locale text, p_order_id uuid, p_kind text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  order_state text;
  locale_value text;
  ticket_id uuid;
  reply text;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
     or p_locale is null or p_locale not in ('vi','en') or p_order_id is null
     or p_kind is null or p_kind not in ('support','warranty') then
    return jsonb_build_object('status','invalid_update');
  end if;
  insert into public.telegram_update_receipts(update_id) values (p_update_id) on conflict do nothing;
  if not found then return jsonb_build_object('status','duplicate'); end if;

  select locale into locale_value from public.telegram_user_preferences
    where chat_id = p_chat_id and expires_at > now();
  locale_value := coalesce(locale_value, p_locale);

  select state into order_state from public.web_store_orders
    where id = p_order_id and channel = 'TELEGRAM' and telegram_chat_id = p_chat_id
    for share;
  if not found then
    reply := case locale_value when 'vi' then 'Không tìm thấy đơn hàng.' else 'Order not found.' end;
  elsif p_kind = 'warranty' and order_state <> 'fulfilled' then
    reply := case locale_value when 'vi' then 'Chỉ gửi yêu cầu bảo hành cho đơn đã giao.' else 'Warranty requests are available for delivered orders.' end;
  else
    insert into public.telegram_order_support_requests(order_id, kind) values (p_order_id, p_kind)
      on conflict (order_id, kind) where state = 'open' do nothing returning id into ticket_id;
    if ticket_id is null then
      select id into ticket_id from public.telegram_order_support_requests
        where order_id = p_order_id and kind = p_kind and state = 'open';
    end if;
    reply := case locale_value when 'vi' then 'Mã yêu cầu: ' else 'Request ID: ' end || ticket_id::text;
  end if;

  insert into public.telegram_outbox(update_id, chat_id, locale, message_text, reply_markup)
    values (p_update_id, p_chat_id, locale_value, reply, jsonb_build_object('inline_keyboard', jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text', case locale_value when 'vi' then 'Đơn hàng của tôi' else 'My orders' end,
        'callback_data', 'shop:orders')))));
  return jsonb_build_object('status','queued');
end;
$$;
revoke execute on function public.accept_telegram_order_support_request(bigint,bigint,text,uuid,text)
  from public, anon, authenticated;
grant execute on function public.accept_telegram_order_support_request(bigint,bigint,text,uuid,text)
  to service_role;

-- Extend the existing order detail keyboard while retaining its order engine.
do $migration$
declare
  target regprocedure := 'public.telegram_order_action(bigint,bigint,bigint,text,text,uuid,text,text,text,text)'::regprocedure;
  definition text := pg_catalog.pg_get_functiondef(target);
  anchor constant text := $anchor$      case when o.state='pending_payment' then jsonb_build_array(jsonb_build_object('text','Cancel test order','callback_data','shop:order:cancel:'||o.id::text)) else jsonb_build_array() end,
      jsonb_build_array(jsonb_build_object('text','My orders','callback_data','shop:orders'))));$anchor$;
  replacement constant text := $replacement$      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then 'Đơn hàng của tôi' else 'My orders' end,'callback_data','shop:orders')),
      jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then 'Yêu cầu hỗ trợ' else 'Request support' end,'callback_data','shop:help:'||o.id::text))
    ) || case o.state
      when 'pending_payment' then jsonb_build_array(jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then 'Hủy đơn thử nghiệm' else 'Cancel test order' end,'callback_data','shop:order:cancel:'||o.id::text)))
      when 'fulfilled' then jsonb_build_array(jsonb_build_array(jsonb_build_object('text',case locale_value when 'vi' then 'Yêu cầu bảo hành' else 'Request warranty' end,'callback_data','shop:warranty:'||o.id::text)))
      else '[]'::jsonb end);$replacement$;
begin
  if (length(definition) - length(replace(definition, anchor, ''))) <> length(anchor) then
    raise exception 'Unexpected order detail keyboard; reconcile the current function before applying this migration';
  end if;
  execute replace(definition, anchor, replacement);
end;
$migration$;

commit;
