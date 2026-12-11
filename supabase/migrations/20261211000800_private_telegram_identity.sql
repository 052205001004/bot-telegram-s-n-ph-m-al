begin;

-- Private self-identity lookup only. The numeric ID is shown only in the
-- requester's own Telegram private chat and removed from the durable outbox
-- after success, failure, or stale-send review.
alter table public.telegram_outbox
  add column redact_after_delivery boolean not null default false;

create function public.accept_telegram_identity(
  p_update_id bigint,
  p_chat_id bigint,
  p_actor_telegram_id bigint,
  p_locale text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  inserted integer;
  reply text;
begin
  if p_update_id is null or p_update_id < 0
     or p_chat_id is null or p_chat_id <= 0
     or p_actor_telegram_id is null or p_actor_telegram_id <= 0
     or p_chat_id <> p_actor_telegram_id
     or p_locale not in ('vi', 'en') then
    return jsonb_build_object('status', 'invalid_update');
  end if;

  insert into public.telegram_update_receipts(update_id) values (p_update_id)
    on conflict (update_id) do nothing;
  get diagnostics inserted = row_count;
  if inserted = 0 then return jsonb_build_object('status', 'duplicate'); end if;

  reply := case p_locale
    when 'vi' then 'Telegram ID của tài khoản này là ' || p_actor_telegram_id::text
      || E'.\nTin nhắn này chỉ gửi trong cuộc trò chuyện riêng; hãy dùng để xác minh đúng tài khoản owner.'
    else 'Your numeric Telegram ID is ' || p_actor_telegram_id::text
      || '. This message is private; use it only to verify your owner account.'
  end;
  insert into public.telegram_outbox(update_id, chat_id, locale, message_text, redact_after_delivery)
    values (p_update_id, p_chat_id, p_locale, reply, true);
  return jsonb_build_object('status', 'queued');
end;
$$;

create or replace function public.finish_telegram_outbox(p_update_id bigint, p_sent boolean)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare changed integer;
begin
  update public.telegram_outbox
    set status = case when p_sent is true then 'sent' else 'review' end,
        chat_id = null,
        locale = null,
        message_text = case when redact_after_delivery then '[redacted after delivery]' else message_text end,
        redact_after_delivery = false,
        sent_at = case when p_sent is true then now() else null end,
        updated_at = now()
    where update_id = p_update_id and status = 'sending';
  get diagnostics changed = row_count;
  return jsonb_build_object('updated', changed = 1);
end;
$$;

create or replace function public.review_stale_telegram_outbox()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare changed integer;
begin
  update public.telegram_outbox
    set status = 'review', chat_id = null, locale = null,
        message_text = case when redact_after_delivery then '[redacted after delivery]' else message_text end,
        redact_after_delivery = false,
        updated_at = now()
    where status = 'sending' and updated_at < now() - interval '5 minutes';
  get diagnostics changed = row_count;
  return jsonb_build_object('reviewed', changed);
end;
$$;

revoke all on function public.accept_telegram_identity(bigint, bigint, bigint, text) from public, anon, authenticated;
grant execute on function public.accept_telegram_identity(bigint, bigint, bigint, text) to service_role;
revoke all on function public.finish_telegram_outbox(bigint, boolean),
  public.review_stale_telegram_outbox() from public, anon, authenticated;
grant execute on function public.finish_telegram_outbox(bigint, boolean),
  public.review_stale_telegram_outbox() to service_role;

commit;
