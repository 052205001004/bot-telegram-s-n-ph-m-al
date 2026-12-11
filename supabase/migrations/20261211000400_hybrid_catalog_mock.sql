begin;

-- Shared, server-owned catalog contract for the staging website and Telegram.
-- All supplier and inventory records remain explicitly MOCK until a separate,
-- reviewed provider/inventory integration is enabled.
alter table public.web_store_products
  add column source_type text not null default 'SUPPLIER_API'
    check (source_type in ('SUPPLIER_API', 'MANUAL_SERVICE', 'LOCAL_INVENTORY')),
  add column source_product_key text,
  add column title_en text not null default '',
  add column description_en text not null default '',
  add column category_key text,
  add column image_url text,
  add column processing_window text not null default '',
  add column duration_label text not null default '',
  add column warranty_policy text not null default '',
  add column quantity_limit integer not null default 20 check (quantity_limit between 1 and 20),
  add column customer_fields jsonb not null default '[]'::jsonb
    check (jsonb_typeof(customer_fields) = 'array' and jsonb_array_length(customer_fields) <= 8),
  add column show_website boolean not null default true,
  add column show_telegram boolean not null default true,
  add column sort_order integer not null default 0 check (sort_order between -100000 and 100000),
  add column featured boolean not null default false,
  add constraint web_store_products_source_key_check check (
    source_product_key is null or source_product_key ~ '^[A-Za-z0-9._:-]{1,120}$'
  ),
  add constraint web_store_products_image_url_check check (
    image_url is null or (image_url ~ '^https://' and length(image_url) <= 2048)
  );

-- Existing V10 sample contains only labelled MOCK payloads. Classify it as
-- local inventory rather than implying a live supplier integration.
update public.web_store_products
set source_type = 'LOCAL_INVENTORY', title_en = title,
    description = 'Staging fixture. Never a real supplier product.',
    description_en = 'Staging fixture. Never a real supplier product.'
where sku = 'V10-MOCK-159K';
update public.web_store_products set active = false where sku <> 'V10-MOCK-159K';
alter table public.web_store_products
  add constraint web_store_products_supplier_activation_check check (
    source_type <> 'SUPPLIER_API' or source_product_key is not null or active = false
  );
create unique index web_store_products_supplier_key_unique
  on public.web_store_products(source_type, source_product_key)
  where source_type = 'SUPPLIER_API' and source_product_key is not null;

alter table public.web_store_orders
  drop constraint if exists web_store_orders_state_check;
alter table public.web_store_orders
  add constraint web_store_orders_state_check check (state in (
    'pending_payment', 'paid', 'fulfilling', 'fulfilled', 'expired', 'review',
    'waiting_owner', 'owner_processing', 'awaiting_customer', 'manual_completed', 'manual_rejected'
  ));
alter table public.web_store_orders
  add column sales_channel text not null default 'WEBSITE'
    check (sales_channel in ('WEBSITE', 'TELEGRAM'));

alter table public.web_store_fulfillment_jobs
  drop constraint if exists web_store_fulfillment_jobs_state_check;
alter table public.web_store_fulfillment_jobs
  add constraint web_store_fulfillment_jobs_state_check check (state in (
    'pending', 'processing', 'delivered', 'review', 'waiting_owner', 'manual_completed', 'manual_rejected'
  ));

create table public.web_store_manual_service_jobs (
  order_id uuid primary key references public.web_store_orders(id),
  state text not null default 'waiting_owner'
    check (state in ('waiting_owner', 'owner_processing', 'awaiting_customer', 'completed', 'rejected', 'review')),
  owner_note text not null default '' check (length(owner_note) <= 1000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  completed_at timestamptz
);

create table public.web_store_owner_notifications (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.web_store_orders(id),
  kind text not null check (kind in ('manual_service_paid')),
  status text not null default 'queued' check (status in ('queued', 'sending', 'sent', 'review')),
  attempts integer not null default 0 check (attempts between 0 and 1),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  sent_at timestamptz,
  unique (order_id, kind)
);

alter table public.web_store_manual_service_jobs enable row level security;
alter table public.web_store_owner_notifications enable row level security;
revoke all on public.web_store_manual_service_jobs, public.web_store_owner_notifications
  from public, anon, authenticated, service_role;

-- Revoke broad V10 direct grants again after adding columns/tables. Reads and
-- all writes stay behind the narrow RPC surface.
revoke all privileges on table public.web_store_products from service_role;
grant select (id, sku, title, title_en, description, description_en, price_vnd,
  stock_on_hand, stock_reserved, active, source_mode, source_type, source_product_key,
  category_key, image_url, processing_window, duration_label, warranty_policy,
  quantity_limit, customer_fields, show_website, show_telegram, sort_order, featured)
  on public.web_store_products to service_role;
grant select (mode, checkout_enabled, payment_code_prefix)
  on public.web_store_settings to service_role;

alter table public.telegram_outbox add column message_text text
  check (message_text is null or length(message_text) between 1 and 3900);

create table public.web_store_product_audit (
  id bigint generated always as identity primary key,
  product_id uuid not null references public.web_store_products(id),
  actor_telegram_id bigint not null check (actor_telegram_id > 0),
  action text not null check (action in ('create')),
  source_type text not null check (source_type in ('SUPPLIER_API', 'MANUAL_SERVICE', 'LOCAL_INVENTORY')),
  created_at timestamptz not null default now()
);
alter table public.web_store_product_audit enable row level security;
revoke all on public.web_store_product_audit from public, anon, authenticated, service_role;

create function public.enforce_web_store_product_quantity_limit()
returns trigger language plpgsql set search_path = '' as $$
declare limit_value integer;
begin
  select quantity_limit into limit_value from public.web_store_products where id=new.product_id;
  if not found or new.quantity > limit_value then
    raise exception 'web_store_product_quantity_limit';
  end if;
  return new;
end;
$$;
create trigger web_store_order_item_quantity_limit
before insert on public.web_store_order_items
for each row execute function public.enforce_web_store_product_quantity_limit();
revoke all on function public.enforce_web_store_product_quantity_limit() from public, anon, authenticated;

create or replace function public.claim_telegram_outbox()
returns jsonb language plpgsql security definer set search_path = '' as $$
declare item public.telegram_outbox%rowtype;
begin
  select * into item from public.telegram_outbox
  where status = 'queued' order by created_at, update_id for update skip locked limit 1;
  if not found then return null; end if;
  update public.telegram_outbox set status = 'sending', attempts = 1, updated_at = now()
  where update_id = item.update_id;
  return jsonb_build_object('update_id', item.update_id, 'chat_id', item.chat_id,
    'locale', item.locale, 'message_text', item.message_text);
end;
$$;

create function public.accept_telegram_catalog(p_update_id bigint, p_chat_id bigint, p_locale text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare body text; inserted integer;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
     or p_locale not in ('vi', 'en') then return jsonb_build_object('status', 'invalid_update'); end if;
  insert into public.telegram_update_receipts(update_id) values (p_update_id) on conflict do nothing;
  get diagnostics inserted = row_count;
  if inserted = 0 then return jsonb_build_object('status', 'duplicate'); end if;
  select left(coalesce(string_agg(
    case when p_locale = 'vi' then p.title else coalesce(nullif(p.title_en, ''), p.title) end
      || ' · ' || p.price_vnd::text || ' VND · ' || p.source_type,
    E'\n' order by p.featured desc, p.sort_order, p.sku),
    case when p_locale = 'vi' then 'Danh mục đang được chuẩn bị.' else 'The catalog is being prepared.' end), 3700)
    into body
  from public.web_store_products p
  where p.active and p.show_telegram and p.source_mode = 'MOCK'
    and (p.source_type <> 'SUPPLIER_API' or p.source_product_key is not null);
  insert into public.telegram_outbox(update_id, chat_id, locale, message_text)
    values (p_update_id, p_chat_id, p_locale, body);
  return jsonb_build_object('status', 'queued');
end;
$$;

create function public.create_hybrid_product(
  p_update_id bigint, p_chat_id bigint, p_actor_telegram_id bigint, p_product jsonb
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  inserted integer; product_id uuid; source text; sku_value text; title_vi text; title_en_value text;
  description_vi text; description_en_value text; source_key text; category_value text;
  image_value text; processing_value text; duration_value text; warranty_value text;
  price_value bigint; cost_value bigint; stock_value integer; limit_value integer;
  sort_value integer; fields_value jsonb; visible_web boolean; visible_tg boolean; featured_value boolean;
  active_value boolean; reply text;
  item_index integer;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
     or p_actor_telegram_id is null or p_actor_telegram_id <= 0
     or jsonb_typeof(p_product) <> 'object' then
    return jsonb_build_object('status', 'invalid_request');
  end if;
  insert into public.telegram_update_receipts(update_id) values (p_update_id) on conflict do nothing;
  get diagnostics inserted = row_count;
  if inserted = 0 then return jsonb_build_object('status', 'duplicate'); end if;

  if exists (select 1 from jsonb_object_keys(p_product) k(key) where key not in (
      'source_type','sku','source_product_key','title_vi','title_en','description_vi','description_en',
      'price_vnd','cost_vnd','stock_on_hand','category_key','image_url','processing_window',
      'duration_label','warranty_policy','quantity_limit','customer_fields','show_website',
      'show_telegram','sort_order','featured','active')) then
    return jsonb_build_object('status', 'invalid_product');
  end if;
  if not (p_product ?& array['source_type','sku','title_vi','price_vnd','cost_vnd',
      'stock_on_hand','quantity_limit','sort_order'])
     or (p_product ? 'show_website' and jsonb_typeof(p_product->'show_website') is distinct from 'boolean')
     or (p_product ? 'show_telegram' and jsonb_typeof(p_product->'show_telegram') is distinct from 'boolean')
     or (p_product ? 'featured' and jsonb_typeof(p_product->'featured') is distinct from 'boolean')
     or (p_product ? 'active' and jsonb_typeof(p_product->'active') is distinct from 'boolean') then
    return jsonb_build_object('status', 'invalid_product');
  end if;
  source := p_product->>'source_type'; sku_value := p_product->>'sku';
  title_vi := p_product->>'title_vi'; title_en_value := coalesce(p_product->>'title_en', '');
  description_vi := coalesce(p_product->>'description_vi', '');
  description_en_value := coalesce(p_product->>'description_en', '');
  source_key := nullif(p_product->>'source_product_key', '');
  category_value := nullif(p_product->>'category_key', '');
  image_value := nullif(p_product->>'image_url', '');
  processing_value := coalesce(p_product->>'processing_window', '');
  duration_value := coalesce(p_product->>'duration_label', '');
  warranty_value := coalesce(p_product->>'warranty_policy', '');
  fields_value := coalesce(p_product->'customer_fields', '[]'::jsonb);
  if source is null or source not in ('SUPPLIER_API','MANUAL_SERVICE','LOCAL_INVENTORY')
     or sku_value is null or sku_value !~ '^[A-Za-z0-9._-]{1,80}$'
     or title_vi is null or length(btrim(title_vi)) not between 1 and 160
     or length(title_en_value) > 160 or length(description_vi) > 4000 or length(description_en_value) > 4000
     or (source = 'SUPPLIER_API' and (source_key is null or source_key !~ '^[A-Za-z0-9._:-]{1,120}$'))
     or (source <> 'SUPPLIER_API' and source_key is not null)
     or length(coalesce(category_value,'')) > 80
     or (image_value is not null and (image_value !~ '^https://' or length(image_value) > 2048))
     or length(processing_value) > 120 or length(duration_value) > 120 or length(warranty_value) > 1000
     or jsonb_typeof(fields_value) <> 'array' or jsonb_array_length(fields_value) > 8
     or exists (select 1 from jsonb_array_elements_text(fields_value) f(value)
                where value not in ('email','display_name','order_note'))
     or jsonb_typeof(p_product->'price_vnd') is distinct from 'number'
     or jsonb_typeof(p_product->'cost_vnd') is distinct from 'number'
     or jsonb_typeof(p_product->'stock_on_hand') is distinct from 'number'
     or jsonb_typeof(p_product->'quantity_limit') is distinct from 'number'
     or jsonb_typeof(p_product->'sort_order') is distinct from 'number' then
    return jsonb_build_object('status', 'invalid_product');
  end if;
  if (p_product->>'price_vnd') !~ '^[0-9]{1,13}$'
     or (p_product->>'cost_vnd') !~ '^[0-9]{1,13}$'
     or (p_product->>'stock_on_hand') !~ '^[0-9]{1,7}$'
     or (p_product->>'quantity_limit') !~ '^[0-9]{1,2}$'
     or (p_product->>'sort_order') !~ '^-?[0-9]{1,6}$' then
    return jsonb_build_object('status', 'invalid_product');
  end if;
  begin
    price_value := (p_product->>'price_vnd')::bigint;
    cost_value := (p_product->>'cost_vnd')::bigint;
    stock_value := (p_product->>'stock_on_hand')::integer;
    limit_value := (p_product->>'quantity_limit')::integer;
    sort_value := (p_product->>'sort_order')::integer;
  exception when others then return jsonb_build_object('status', 'invalid_product'); end;
  if price_value <= 0 or price_value > 1000000000000 or cost_value < 0 or cost_value > 1000000000000
     or stock_value < 0 or stock_value > 1000000 or limit_value not between 1 and 20
     or sort_value not between -100000 and 100000
     or (source = 'LOCAL_INVENTORY' and stock_value > 500) then
    return jsonb_build_object('status', 'invalid_product');
  end if;
  visible_web := coalesce((p_product->>'show_website')::boolean, true);
  visible_tg := coalesce((p_product->>'show_telegram')::boolean, true);
  featured_value := coalesce((p_product->>'featured')::boolean, false);
  active_value := coalesce((p_product->>'active')::boolean, false);
  if source = 'SUPPLIER_API' then active_value := false; end if;

  insert into public.web_store_products(
    sku,title,title_en,description,description_en,price_vnd,cost_vnd,stock_on_hand,
    active,source_mode,source_type,source_product_key,category_key,image_url,
    processing_window,duration_label,warranty_policy,quantity_limit,customer_fields,
    show_website,show_telegram,sort_order,featured
  ) values (
    sku_value,btrim(title_vi),title_en_value,description_vi,description_en_value,
    price_value,cost_value,stock_value,active_value,'MOCK',source,source_key,
    category_value,image_value,processing_value,duration_value,warranty_value,limit_value,
    fields_value,visible_web,visible_tg,sort_value,featured_value
  ) returning id into product_id;
  if source = 'LOCAL_INVENTORY' and stock_value > 0 then
    for item_index in 1..stock_value loop
      insert into public.web_store_mock_inventory(product_id,delivery_payload,cost_vnd)
        values(product_id,'MOCK:LOCAL:'||product_id::text||':'||item_index::text,cost_value);
    end loop;
  end if;
  insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type)
    values (product_id,p_actor_telegram_id,'create',source);
  reply := 'Product created #' || product_id::text || ' · ' || sku_value || ' · ' || source;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text)
    values (p_update_id,p_chat_id,'en',reply);
  return jsonb_build_object('status','created','product_id',product_id,'source_type',source,'active',active_value);
exception when unique_violation then
  return jsonb_build_object('status','duplicate_sku');
end;
$$;

create or replace function public.process_web_store_fulfillment()
returns jsonb language plpgsql security definer set search_path = '' as $$
declare j public.web_store_fulfillment_jobs%rowtype; item public.web_store_order_items%rowtype;
  inv public.web_store_mock_inventory%rowtype; source text; item_count integer := 0;
  cost bigint := 0; payloads jsonb := '[]'::jsonb; n integer; line_count integer;
begin
  select f.* into j from public.web_store_fulfillment_jobs f
  join public.web_store_orders o on o.id=f.order_id
  where f.state='pending' and f.mode='MOCK' and o.state='paid'
  order by f.created_at for update of f skip locked limit 1;
  if not found then return jsonb_build_object('status','idle'); end if;

  select count(*) into line_count from public.web_store_order_items where order_id=j.order_id;
  select p.source_type into source from public.web_store_order_items i
  join public.web_store_products p on p.id=i.product_id
  where i.order_id=j.order_id order by i.product_id limit 1;
  if source='MANUAL_SERVICE' then
    if line_count <> 1 or exists (
      select 1 from public.web_store_order_items i join public.web_store_products p on p.id=i.product_id
      where i.order_id=j.order_id and p.source_type <> 'MANUAL_SERVICE'
    ) then
      update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=j.id;
      update public.web_store_orders set state='review',updated_at=now() where id=j.order_id;
      insert into public.web_store_review_events(order_id,reason) values(j.order_id,'mixed_manual_service_order');
      return jsonb_build_object('status','review','order_id',j.order_id);
    end if;
    update public.web_store_fulfillment_jobs set state='waiting_owner',updated_at=now() where id=j.id;
    update public.web_store_orders set state='waiting_owner',updated_at=now() where id=j.order_id;
    update public.web_store_products p set stock_on_hand=greatest(0,p.stock_on_hand-i.quantity),
      stock_reserved=greatest(0,p.stock_reserved-i.quantity)
    from public.web_store_order_items i where i.order_id=j.order_id and i.product_id=p.id;
    insert into public.web_store_manual_service_jobs(order_id,state)
      values(j.order_id,'waiting_owner') on conflict(order_id) do nothing;
    insert into public.web_store_owner_notifications(order_id,kind)
      values(j.order_id,'manual_service_paid') on conflict(order_id,kind) do nothing;
    return jsonb_build_object('status','manual_queued','order_id',j.order_id);
  end if;

  -- Supplier purchases are deliberately unavailable in this mock slice. Only
  -- explicitly local-inventory products enter the internal mock allocator.
  if source <> 'LOCAL_INVENTORY' then
    update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=j.id;
    update public.web_store_orders set state='review',updated_at=now() where id=j.order_id;
    insert into public.web_store_review_events(order_id,reason) values(j.order_id,'supplier_purchase_not_enabled');
    return jsonb_build_object('status','review','order_id',j.order_id,'reason','supplier_purchase_not_enabled');
  end if;

  for item in select * from public.web_store_order_items where order_id=j.order_id order by product_id loop
    perform 1 from public.web_store_products where id=item.product_id and source_type='LOCAL_INVENTORY' for update;
    if not found or (select count(*) from public.web_store_mock_inventory
      where product_id=item.product_id and state='available') < item.quantity then
      update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=j.id;
      update public.web_store_orders set state='review',updated_at=now() where id=j.order_id;
      insert into public.web_store_review_events(order_id,reason) values(j.order_id,'mock_inventory_unavailable');
      return jsonb_build_object('status','review','order_id',j.order_id);
    end if;
  end loop;
  update public.web_store_fulfillment_jobs set state='processing',attempts=attempts+1,updated_at=now() where id=j.id;
  update public.web_store_orders set state='fulfilling',updated_at=now() where id=j.order_id and state='paid';
  for item in select * from public.web_store_order_items where order_id=j.order_id order by id loop
    for n in 1..item.quantity loop
      select * into inv from public.web_store_mock_inventory
      where product_id=item.product_id and state='available' order by created_at
      for update skip locked limit 1;
      if not found then
        update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=j.id;
        update public.web_store_orders set state='review',updated_at=now() where id=j.order_id;
        insert into public.web_store_review_events(order_id,reason) values(j.order_id,'mock_inventory_unavailable');
        return jsonb_build_object('status','review','order_id',j.order_id);
      end if;
      update public.web_store_mock_inventory set state='delivered',delivered_order_id=j.order_id,
        delivered_at=now() where id=inv.id and state='available';
      update public.web_store_products set stock_reserved=greatest(0,stock_reserved-1),
        stock_on_hand=greatest(0,stock_on_hand-1) where id=item.product_id;
      cost:=cost+inv.cost_vnd; payloads:=payloads||jsonb_build_array(inv.delivery_payload);
      item_count:=item_count+1;
    end loop;
  end loop;
  update public.web_store_fulfillment_jobs set state='delivered',delivery_payload='MOCK:'||payloads::text,
    delivered_at=now(),updated_at=now() where id=j.id;
  update public.web_store_orders set state='fulfilled',fulfilled_at=now(),updated_at=now() where id=j.order_id;
  if cost>0 then
    insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,idempotency_key)
    values(j.order_id,'mock_supplier_cost',cost,'mock-cost:'||j.order_id::text)
    on conflict(idempotency_key) do nothing;
  end if;
  return jsonb_build_object('status','delivered','order_id',j.order_id,'mock_item_count',item_count,'cost_vnd',cost);
end;
$$;

create function public.claim_web_store_owner_notification(p_owner_chat_id bigint)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare n public.web_store_owner_notifications%rowtype; message text;
begin
  if p_owner_chat_id is null or p_owner_chat_id <= 0 then return null; end if;
  select * into n from public.web_store_owner_notifications where status='queued'
    order by created_at for update skip locked limit 1;
  if not found then return null; end if;
  update public.web_store_owner_notifications set status='sending',attempts=1,updated_at=now() where id=n.id;
  select 'Manual service paid' || E'\nOrder: ' || o.id::text || E'\nProduct: ' || p.title
    || E'\nSource: ' || p.source_type || E'\nAmount: ' || o.amount_vnd::text || ' VND'
    || E'\nState: waiting_owner · Channel: ' || o.sales_channel
    into message
  from public.web_store_orders o join public.web_store_order_items i on i.order_id=o.id
  join public.web_store_products p on p.id=i.product_id where o.id=n.order_id;
  return jsonb_build_object('id',n.id,'order_id',n.order_id,'chat_id',p_owner_chat_id,'text',message);
end;
$$;

create function public.finish_web_store_owner_notification(p_id uuid,p_sent boolean)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare changed integer;
begin
  update public.web_store_owner_notifications set status=case when p_sent then 'sent' else 'review' end,
    sent_at=case when p_sent then now() else null end, updated_at=now()
  where id=p_id and status='sending';
  get diagnostics changed = row_count;
  return jsonb_build_object('updated',changed=1);
end;
$$;

revoke all on public.web_store_product_audit from public, anon, authenticated, service_role;
revoke all on function public.accept_telegram_catalog(bigint,bigint,text),
  public.create_hybrid_product(bigint,bigint,bigint,jsonb),
  public.claim_web_store_owner_notification(bigint),
  public.finish_web_store_owner_notification(uuid,boolean)
from public, anon, authenticated;
grant execute on function public.accept_telegram_catalog(bigint,bigint,text),
  public.create_hybrid_product(bigint,bigint,bigint,jsonb),
  public.claim_web_store_owner_notification(bigint),
  public.finish_web_store_owner_notification(uuid,boolean)
to service_role;

commit;
