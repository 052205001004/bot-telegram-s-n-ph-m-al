begin;

-- Keep Telegram display, cart totals, discounts, and order snapshots on the
-- same server-calculated promotional price. Public catalog never exposes cost.
do $$
declare
  target regprocedure;
  definition text;
  previous text;
begin
  target := to_regprocedure('public.accept_telegram_store_screen_core(bigint,bigint,text,text,integer,text)');
  definition := pg_get_functiondef(target);
  previous := definition;
  definition := regexp_replace(definition, 'p\.price_vnd[[:space:]]*,[[:space:]]*p\.featured',
    'coalesce(p.promo_price_vnd,p.price_vnd) as price_vnd,p.featured', 'g');
  if definition = previous then raise exception 'expected Telegram product-list price expression was not found'; end if;
  execute definition;

  target := to_regprocedure('public.accept_telegram_cart_quantity(bigint,bigint,text,uuid,integer)');
  definition := pg_get_functiondef(target);
  previous := definition;
  definition := regexp_replace(definition, 'p\.price_vnd[[:space:]]*\*[[:space:]]*c\.quantity',
    'coalesce(p.promo_price_vnd,p.price_vnd)*c.quantity', 'g');
  if definition = previous then raise exception 'expected Telegram cart-quantity price expression was not found'; end if;
  execute definition;

  target := to_regprocedure('public.accept_telegram_cart_action_core(bigint,bigint,text,text,uuid)');
  definition := pg_get_functiondef(target);
  previous := definition;
  definition := regexp_replace(definition, 'p\.price_vnd[[:space:]]*\*[[:space:]]*c\.quantity',
    'coalesce(p.promo_price_vnd,p.price_vnd)*c.quantity', 'g');
  if definition = previous then raise exception 'expected Telegram cart price expression was not found'; end if;
  execute definition;

  target := to_regprocedure('public.telegram_queue_product_query(bigint,bigint,text,text,text)');
  definition := pg_get_functiondef(target);
  previous := definition;
  definition := regexp_replace(definition, 'title_en[[:space:]]*,[[:space:]]*price_vnd[[:space:]]*,[[:space:]]*featured[[:space:]]*,[[:space:]]*sort_order',
    'title_en,coalesce(promo_price_vnd,price_vnd) as price_vnd,featured,sort_order', 'g');
  definition := replace(definition, 'end||price_vnd::text||'' VND''',
    'end||coalesce(promo_price_vnd,price_vnd)::text||'' VND''');
  if definition = previous then raise exception 'expected Telegram search/detail price expressions were not found'; end if;
  execute definition;

  target := to_regprocedure('public.telegram_order_action(bigint,bigint,bigint,text,text,uuid,text,text,text,text)');
  definition := pg_get_functiondef(target);
  previous := definition;
  definition := regexp_replace(definition, 'p\.price_vnd[[:space:]]*\*[[:space:]]*x\.quantity',
    'coalesce(p.promo_price_vnd,p.price_vnd)*x.quantity', 'g');
  definition := regexp_replace(definition, 'w\.price_vnd[[:space:]]*\*[[:space:]]*ci\.quantity',
    'coalesce(w.promo_price_vnd,w.price_vnd)*ci.quantity', 'g');
  definition := regexp_replace(definition, 'x\.quantity[[:space:]]*,[[:space:]]*p\.price_vnd[[:space:]]*,[[:space:]]*p\.cost_vnd',
    'x.quantity,coalesce(p.promo_price_vnd,p.price_vnd),p.cost_vnd', 'g');
  if definition = previous then raise exception 'expected Telegram order price expressions were not found'; end if;
  execute definition;
end;
$$;

commit;
