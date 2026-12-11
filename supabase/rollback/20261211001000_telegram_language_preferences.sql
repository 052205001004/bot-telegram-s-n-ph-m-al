begin;

-- Disable the feature without deleting bounded-retention preference data.
revoke all on function public.resolve_telegram_locale(bigint, text) from public, anon, authenticated, service_role;
revoke all on function public.accept_telegram_language_preference(bigint, bigint, text, text)
  from public, anon, authenticated, service_role;
drop function if exists public.resolve_telegram_locale(bigint, text);
drop function if exists public.accept_telegram_language_preference(bigint, bigint, text, text);

-- Keep the RLS-protected table for a deliberate retention/cleanup decision.
commit;
