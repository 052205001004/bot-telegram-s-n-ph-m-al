begin;

-- The Worker reads only the public catalog and checkout settings through
-- PostgREST. All mutations go through SECURITY DEFINER RPCs. Remove the broad
-- direct table/sequence grants from the initial mock-only staging migration.
revoke all privileges on table
  public.web_store_settings,
  public.web_store_products,
  public.web_store_orders,
  public.web_store_order_items,
  public.web_store_payment_intents,
  public.web_store_payment_events,
  public.web_store_financial_ledger,
  public.web_store_mock_inventory,
  public.web_store_fulfillment_jobs,
  public.web_store_review_events
from service_role;
revoke all privileges on sequence public.web_store_financial_ledger_id_seq from service_role;

grant select (mode, checkout_enabled, payment_code_prefix)
  on public.web_store_settings to service_role;
grant select (id, sku, title, price_vnd, stock_on_hand, stock_reserved, active, source_mode)
  on public.web_store_products to service_role;

grant execute on function public.create_web_store_order(jsonb,text,text,text,text,boolean),
  public.get_web_store_order(uuid,text),
  public.process_web_store_fulfillment(),
  public.expire_web_store_orders(),
  public.confirm_sepay_payment(bigint,text,bigint,text,text,text,boolean,boolean,text,timestamptz,text,bytea,text)
to service_role;

commit;
