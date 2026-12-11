begin;

-- Explicit language choices are private chat preferences with bounded retention.
create table if not exists public.telegram_user_preferences (
  chat_id bigint primary key check (chat_id > 0),
  locale text not null check (locale in ('vi', 'en')),
  updated_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '180 days'),
  check (expires_at > updated_at)
);

create index if not exists telegram_user_preferences_expires_at_idx
  on public.telegram_user_preferences (expires_at);

alter table public.telegram_user_preferences enable row level security;
revoke all on table public.telegram_user_preferences from public, anon, authenticated, service_role;

create or replace function public.resolve_telegram_locale(
  p_chat_id bigint,
  p_fallback_locale text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare selected_locale text;
begin
  if p_chat_id is null or p_chat_id <= 0 or p_fallback_locale is null or p_fallback_locale not in ('vi', 'en') then
    return jsonb_build_object('locale', 'en');
  end if;

  delete from public.telegram_user_preferences
    where chat_id = p_chat_id and expires_at <= now();

  select preference.locale into selected_locale
    from public.telegram_user_preferences as preference
    where preference.chat_id = p_chat_id and preference.expires_at > now();

  return jsonb_build_object('locale', coalesce(selected_locale, p_fallback_locale));
end;
$$;

create or replace function public.accept_telegram_language_preference(
  p_update_id bigint,
  p_chat_id bigint,
  p_fallback_locale text,
  p_selection text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  reply text;
  effective_locale text;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
      or p_fallback_locale is null or p_fallback_locale not in ('vi', 'en') then
    return jsonb_build_object('status', 'invalid_update');
  end if;

  insert into public.telegram_update_receipts(update_id) values (p_update_id)
    on conflict (update_id) do nothing;
  if not found then
    return jsonb_build_object('status', 'duplicate');
  end if;

  if p_selection in ('vi', 'en') then
    insert into public.telegram_user_preferences(chat_id, locale, updated_at, expires_at)
      values (p_chat_id, p_selection, now(), now() + interval '180 days')
      on conflict (chat_id) do update
        set locale = excluded.locale, updated_at = excluded.updated_at, expires_at = excluded.expires_at;
    effective_locale := p_selection;
    reply := case p_selection
      when 'vi' then 'Đã chuyển ngôn ngữ sang Tiếng Việt. Dùng /language en để chuyển sang English hoặc /language off để dùng ngôn ngữ Telegram.'
      else 'Language changed to English. Use /language vi for Tiếng Việt or /language off to follow Telegram language.'
    end;
  elsif p_selection = 'off' then
    delete from public.telegram_user_preferences where chat_id = p_chat_id;
    effective_locale := p_fallback_locale;
    reply := case effective_locale
      when 'vi' then 'Đã dùng lại ngôn ngữ Telegram. Chọn lại bằng /language vi hoặc /language en.'
      else 'Following your Telegram language again. Choose /language vi or /language en to set a preference.'
    end;
  else
    effective_locale := p_fallback_locale;
    reply := case effective_locale
      when 'vi' then 'Chọn ngôn ngữ: /language vi, /language en hoặc /language off.'
      else 'Choose a language: /language vi, /language en, or /language off.'
    end;
  end if;

  insert into public.telegram_outbox(update_id, chat_id, locale, message_text)
    values (p_update_id, p_chat_id, effective_locale, reply);
  return jsonb_build_object('status', 'queued');
end;
$$;

revoke all on function public.resolve_telegram_locale(bigint, text) from public, anon, authenticated;
grant execute on function public.resolve_telegram_locale(bigint, text) to service_role;
revoke all on function public.accept_telegram_language_preference(bigint, bigint, text, text)
  from public, anon, authenticated;
grant execute on function public.accept_telegram_language_preference(bigint, bigint, text, text)
  to service_role;

commit;
