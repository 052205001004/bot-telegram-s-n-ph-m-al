begin;

-- A bounded, owner-session-gated Admin view of the append-only ledger.
-- Deliberately omit metadata, idempotency keys, customer fields and payloads.
create function public.admin_list_financial_ledger()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',entry_id,
    'order_id',order_id,
    'entry_type',entry_type,
    'amount_vnd',amount_vnd,
    'currency',currency,
    'created_at',created_at
  ) order by created_at desc,entry_id desc),'[]'::jsonb)
  from (
    select id as entry_id,order_id,entry_type,amount_vnd,currency,created_at
    from public.web_store_financial_ledger
    order by created_at desc,id desc
    limit 100
  ) recent;
$$;

revoke all on function public.admin_list_financial_ledger() from public,anon,authenticated;
grant execute on function public.admin_list_financial_ledger() to service_role;

commit;
