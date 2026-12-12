begin;

-- Claim the Telegram update before writing the profile. Preserve the deployed
-- order function, including its price rules, grants and signature.
do $migration$
declare
  target regprocedure := 'public.telegram_order_action(bigint,bigint,bigint,text,text,uuid,text,text,text,text)'::regprocedure;
  definition text := pg_catalog.pg_get_functiondef(target);
  profile_write constant text := $fragment$  insert into public.telegram_customer_profiles(chat_id,telegram_user_id,username,first_name,last_name,locale)
    values(p_chat_id,p_telegram_user_id,nullif(p_username,''),nullif(p_first_name,''),nullif(p_last_name,''),locale_value)
    on conflict(chat_id) do update set username=excluded.username,first_name=excluded.first_name,last_name=excluded.last_name,locale=excluded.locale,updated_at=now();$fragment$;
  receipt_claim constant text := $fragment$  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted=row_count;
  if inserted=0 then return jsonb_build_object('status','duplicate'); end if;$fragment$;
  original_block text := profile_write || E'\n' || receipt_claim;
begin
  if (length(definition) - length(replace(definition, original_block, ''))) <> length(original_block) then
    raise exception 'Unexpected Telegram order function; reconcile its current definition before applying this migration';
  end if;
  execute replace(definition, original_block, receipt_claim || E'\n' || profile_write);
end;
$migration$;

commit;
