begin;

-- Phase 1 only: persist private /start update IDs and one localized greeting.
-- Do not retain raw Telegram updates, message text, or Telegram user IDs.
create table public.telegram_update_receipts (
  update_id bigint primary key check (update_id >= 0),
  created_at timestamptz not null default now()
);

create table public.telegram_outbox (
  update_id bigint primary key references public.telegram_update_receipts(update_id),
  chat_id bigint check (chat_id is null or chat_id > 0),
  locale text check (locale is null or locale in ('vi', 'en')),
  status text not null default 'queued' check (status in ('queued', 'sending', 'sent', 'review')),
  attempts integer not null default 0 check (attempts between 0 and 1),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  sent_at timestamptz,
  check (
    (status in ('queued', 'sending') and chat_id is not null and locale is not null)
    or (status in ('sent', 'review') and chat_id is null and locale is null)
  )
);

alter table public.telegram_update_receipts enable row level security;
alter table public.telegram_outbox enable row level security;
revoke all privileges on table public.telegram_update_receipts, public.telegram_outbox
  from public, anon, authenticated, service_role;

create function public.accept_telegram_start(p_update_id bigint, p_chat_id bigint, p_locale text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
      or p_locale not in ('vi', 'en') then
    return jsonb_build_object('status', 'invalid_update');
  end if;

  insert into public.telegram_update_receipts(update_id) values (p_update_id)
    on conflict (update_id) do nothing;
  if not found then
    return jsonb_build_object('status', 'duplicate');
  end if;

  insert into public.telegram_outbox(update_id, chat_id, locale)
    values (p_update_id, p_chat_id, p_locale);
  return jsonb_build_object('status', 'queued');
end;
$$;

create function public.claim_telegram_outbox()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare item public.telegram_outbox%rowtype;
begin
  select * into item from public.telegram_outbox
    where status = 'queued'
    order by created_at, update_id
    for update skip locked
    limit 1;
  if not found then return null; end if;
  update public.telegram_outbox set status = 'sending', attempts = 1, updated_at = now()
    where update_id = item.update_id;
  return jsonb_build_object('update_id', item.update_id, 'chat_id', item.chat_id, 'locale', item.locale);
end;
$$;

create function public.finish_telegram_outbox(p_update_id bigint, p_sent boolean)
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
        sent_at = case when p_sent is true then now() else null end,
        updated_at = now()
    where update_id = p_update_id and status = 'sending';
  get diagnostics changed = row_count;
  return jsonb_build_object('updated', changed = 1);
end;
$$;

create function public.review_stale_telegram_outbox()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare changed integer;
begin
  update public.telegram_outbox
    set status = 'review', chat_id = null, locale = null, updated_at = now()
    where status = 'sending' and updated_at < now() - interval '5 minutes';
  get diagnostics changed = row_count;
  return jsonb_build_object('reviewed', changed);
end;
$$;

revoke all on function public.accept_telegram_start(bigint, bigint, text) from public, anon, authenticated;
revoke all on function public.claim_telegram_outbox() from public, anon, authenticated;
revoke all on function public.finish_telegram_outbox(bigint, boolean) from public, anon, authenticated;
revoke all on function public.review_stale_telegram_outbox() from public, anon, authenticated;
grant execute on function public.accept_telegram_start(bigint, bigint, text),
  public.claim_telegram_outbox(),
  public.finish_telegram_outbox(bigint, boolean),
  public.review_stale_telegram_outbox()
to service_role;

commit;
