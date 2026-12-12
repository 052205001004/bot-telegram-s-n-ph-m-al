begin;

-- Canonical Worker/Postgres adapter metadata. No supplier key or wallet amount
-- is stored in the database. API reads stay separately gated by the Worker.
alter table public.web_store_products
  add column supplier_status text not null default 'not_synced'
    check (supplier_status in ('not_synced','active','unavailable','retired','blocked')),
  add column valid_until timestamptz,
  add column parent_product_id uuid references public.web_store_products(id) on delete set null,
  add column variant_key text check (variant_key is null or variant_key ~ '^[A-Za-z0-9._:-]{1,80}$'),
  add column supplier_stock integer check (supplier_stock is null or supplier_stock between 0 and 10000000),
  add column supplier_synced_at timestamptz,
  add column supplier_product_type text check (supplier_product_type is null or supplier_product_type in ('account','slot','upgrade_account')),
  add column supplier_promotions jsonb not null default '[]'::jsonb
    check (jsonb_typeof(supplier_promotions)='array' and octet_length(supplier_promotions::text)<=32768),
  add column supplier_purchase_requirements jsonb not null default '{}'::jsonb
    check (jsonb_typeof(supplier_purchase_requirements)='object' and octet_length(supplier_purchase_requirements::text)<=32768),
  add column supplier_automatic_purchase_supported boolean not null default false;
alter table public.web_store_categories
  add column markup_percent numeric(5,2) check (markup_percent is null or markup_percent between 0 and 500),
  add column markup_fixed_vnd bigint not null default 0 check (markup_fixed_vnd between 0 and 1000000000000),
  add column fixed_price_vnd bigint check (fixed_price_vnd is null or fixed_price_vnd between 1 and 1000000000000);
alter table public.web_store_product_audit drop constraint if exists web_store_product_audit_action_check;
alter table public.web_store_product_audit add constraint web_store_product_audit_action_check
  check (action in ('create','state_change','admin_create','admin_update','admin_state','inventory_import'));
create unique index web_store_products_parent_variant_unique
  on public.web_store_products(parent_product_id,variant_key)
  where parent_product_id is not null and variant_key is not null;

create table public.web_store_supplier_sync_runs (
  id uuid primary key default gen_random_uuid(),
  mode text not null check (mode in ('MOCK','LIVE_READ_ONLY')),
  status text not null check (status in ('MOCK_PREVIEW','BLOCKED_WALLET_VERIFICATION','SUCCEEDED','FAILED')),
  actor_telegram_id bigint not null check (actor_telegram_id>0),
  received_count integer not null default 0 check (received_count between 0 and 2000),
  created_count integer not null default 0 check (created_count between 0 and 2000),
  updated_count integer not null default 0 check (updated_count between 0 and 2000),
  retired_count integer not null default 0 check (retired_count between 0 and 2000),
  cost_changed_count integer not null default 0 check (cost_changed_count between 0 and 2000),
  price_changed_count integer not null default 0 check (price_changed_count between 0 and 2000),
  stock_changed_count integer not null default 0 check (stock_changed_count between 0 and 2000),
  error_code text check (error_code is null or error_code ~ '^[A-Z0-9_]{1,40}$'),
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  check (finished_at is null or finished_at>=started_at)
);
alter table public.web_store_supplier_sync_runs enable row level security;
revoke all on public.web_store_supplier_sync_runs from public,anon,authenticated,service_role;

create or replace function public.admin_list_categories()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object('category_key',category_key,'title_vi',title_vi,
    'title_en',title_en,'sort_order',sort_order,'active',active,'markup_percent',markup_percent,
    'markup_fixed_vnd',markup_fixed_vnd,'fixed_price_vnd',fixed_price_vnd)
    order by sort_order,category_key),'[]'::jsonb)
  from (select * from public.web_store_categories order by sort_order,category_key limit 200) c;
$$;

create or replace function public.admin_list_hybrid_products()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',p.id,'sku',p.sku,'title',p.title,'title_en',p.title_en,'description',p.description,'description_en',p.description_en,
    'price_vnd',p.price_vnd,'promo_price_vnd',p.promo_price_vnd,'cost_vnd',p.cost_vnd,'direct_cost_vnd',p.direct_cost_vnd,
    'markup_percent',p.markup_percent,'stock_on_hand',p.stock_on_hand,'stock_reserved',p.stock_reserved,
    'source_type',p.source_type,'source_product_key',p.source_product_key,'category_key',p.category_key,'image_url',p.image_url,
    'processing_window',p.processing_window,'duration_label',p.duration_label,'warranty_policy',p.warranty_policy,
    'quantity_limit',p.quantity_limit,'customer_fields',p.customer_fields,'manual_concurrency_limit',p.manual_concurrency_limit,
    'show_website',p.show_website,'show_telegram',p.show_telegram,'sort_order',p.sort_order,'featured',p.featured,
    'publication_state',p.publication_state,'supplier_product_type',p.supplier_product_type,
    'supplier_promotions',p.supplier_promotions,'supplier_purchase_requirements',p.supplier_purchase_requirements,
    'supplier_automatic_purchase_supported',p.supplier_automatic_purchase_supported,'updated_at',p.updated_at
  ) order by p.sort_order,p.sku),'[]'::jsonb)
  from (select * from public.web_store_products order by sort_order,sku limit 500) p;
$$;

create or replace function public.admin_dashboard_snapshot()
returns jsonb language sql stable security definer set search_path='' as $$
  select jsonb_build_object(
    'products',(select count(*) from public.web_store_products),
    'published_products',(select count(*) from public.web_store_products where active),
    'categories',(select count(*) from public.web_store_categories where active),
    'orders',(select count(*) from public.web_store_orders),
    'orders_needing_review',(select count(*) from public.web_store_orders where state in ('review','waiting_owner','owner_processing','awaiting_customer')),
    'gross_revenue_vnd',coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='customer_payment'),0),
    'supplier_cost_vnd',coalesce((select sum(amount_vnd) from public.web_store_financial_ledger
      where entry_type in ('mock_supplier_cost','mock_inventory_cost','mock_manual_service_cost')),0),
    'mock_supplier_cost_vnd',coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='mock_supplier_cost'),0),
    'mock_inventory_cost_vnd',coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='mock_inventory_cost'),0),
    'mock_manual_service_cost_vnd',coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='mock_manual_service_cost'),0),
    'refunds_vnd',coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='refund'),0),
    'compensation_vnd',coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='compensation'),0),
    'checkout_enabled',false,'supplier_mode','MOCK'
  );
$$;

create or replace function public.admin_save_category(p_actor_telegram_id bigint,p_category jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare k text;vi text;en text;s integer;is_active boolean;markup_value numeric;
  fixed_add_value bigint;fixed_price_value bigint;
begin
  if p_actor_telegram_id is null or p_actor_telegram_id<=0 or jsonb_typeof(p_category)<>'object'
     or exists(select 1 from jsonb_object_keys(p_category) as field(key) where key not in
       ('category_key','title_vi','title_en','sort_order','active','markup_percent','markup_fixed_vnd','fixed_price_vnd')) then
    return jsonb_build_object('status','invalid_request');
  end if;
  k:=p_category->>'category_key';vi:=p_category->>'title_vi';en:=p_category->>'title_en';
  if k is null or k !~ '^[a-z0-9][a-z0-9_-]{0,59}$' or vi is null or length(vi) not between 1 and 120
     or en is null or length(en) not between 1 and 120 then return jsonb_build_object('status','invalid_request');end if;
  begin
    s:=coalesce((p_category->>'sort_order')::integer,0);
    is_active:=coalesce((p_category->>'active')::boolean,true);
    markup_value:=nullif(p_category->>'markup_percent','')::numeric;
    fixed_add_value:=coalesce(nullif(p_category->>'markup_fixed_vnd','')::bigint,0);
    fixed_price_value:=nullif(p_category->>'fixed_price_vnd','')::bigint;
  exception when others then return jsonb_build_object('status','invalid_request');end;
  if s not between -100000 and 100000 or (markup_value is not null and markup_value not between 0 and 500)
     or fixed_add_value not between 0 and 1000000000000
     or (fixed_price_value is not null and fixed_price_value not between 1 and 1000000000000) then
    return jsonb_build_object('status','invalid_request');
  end if;
  insert into public.web_store_categories(category_key,title_vi,title_en,sort_order,active,
    markup_percent,markup_fixed_vnd,fixed_price_vnd,updated_at)
  values(k,vi,en,s,is_active,markup_value,fixed_add_value,fixed_price_value,now())
  on conflict(category_key) do update set title_vi=excluded.title_vi,title_en=excluded.title_en,
    sort_order=excluded.sort_order,active=excluded.active,markup_percent=excluded.markup_percent,
    markup_fixed_vnd=excluded.markup_fixed_vnd,fixed_price_vnd=excluded.fixed_price_vnd,updated_at=now();
  return jsonb_build_object('status','saved','category_key',k);
end;
$$;

-- Batch and unit payloads are AES-GCM ciphertext from the Worker only. The
-- dedupe fingerprint is product-scoped HMAC, never a digest of plaintext.
create table public.web_store_inventory_batches (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.web_store_products(id),
  request_key uuid not null unique,
  created_by_telegram_id bigint not null check (created_by_telegram_id>0),
  unit_cost_vnd bigint not null check (unit_cost_vnd>=0),
  expires_at timestamptz,
  received_count integer not null check (received_count between 1 and 250),
  imported_count integer not null default 0 check (imported_count between 0 and received_count),
  duplicate_count integer not null default 0 check (duplicate_count between 0 and received_count),
  state text not null default 'active' check (state in ('active','quarantined','expired','depleted')),
  created_at timestamptz not null default now(),
  check (imported_count+duplicate_count=received_count)
);

create table public.web_store_inventory_units (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.web_store_products(id),
  batch_id uuid not null references public.web_store_inventory_batches(id),
  payload_ciphertext text not null check (length(payload_ciphertext) between 39 and 5600 and payload_ciphertext ~ '^v1\.[A-Za-z0-9_-]+$'),
  payload_fingerprint text not null check (payload_fingerprint ~ '^[0-9a-f]{64}$'),
  unit_cost_vnd bigint not null check (unit_cost_vnd>=0),
  expires_at timestamptz,
  state text not null default 'available' check (state in ('available','reserved','delivered','quarantined','expired')),
  reservation_order_id uuid references public.web_store_orders(id),
  delivered_order_id uuid references public.web_store_orders(id),
  created_at timestamptz not null default now(),
  reserved_at timestamptz,
  delivered_at timestamptz,
  unique(product_id,payload_fingerprint),
  check ((state='reserved')=(reservation_order_id is not null)),
  check ((state='delivered')=(delivered_order_id is not null)),
  check (state<>'expired' or expires_at is not null)
);
create index web_store_inventory_fefo_idx
  on public.web_store_inventory_units(product_id,expires_at nulls last,created_at,id)
  where state='available';
create index web_store_inventory_reserved_order_idx
  on public.web_store_inventory_units(reservation_order_id,id) where state='reserved';

create table public.web_store_inventory_movements (
  id bigint generated always as identity primary key,
  idempotency_key text not null unique check (length(idempotency_key) between 8 and 200),
  product_id uuid not null references public.web_store_products(id),
  unit_id uuid references public.web_store_inventory_units(id),
  batch_id uuid references public.web_store_inventory_batches(id),
  order_id uuid references public.web_store_orders(id),
  movement_type text not null check (movement_type in ('imported','reserved','released','delivered','quarantined','restored','expired')),
  actor_telegram_id bigint,
  created_at timestamptz not null default now()
);
alter table public.web_store_inventory_batches enable row level security;
alter table public.web_store_inventory_units enable row level security;
alter table public.web_store_inventory_movements enable row level security;
revoke all on public.web_store_inventory_batches,public.web_store_inventory_units,
  public.web_store_inventory_movements from public,anon,authenticated,service_role;

create table public.web_store_customer_delivery_outbox (
  order_id uuid primary key references public.web_store_orders(id),
  delivery_kind text not null check (delivery_kind in ('LOCAL_INVENTORY','MOCK_SUPPLIER')),
  payload_ciphertexts jsonb not null check (jsonb_typeof(payload_ciphertexts)='array'),
  status text not null default 'queued' check (status in ('queued','sending','sent','needs_review','dead_letter')),
  attempts integer not null default 0 check (attempts between 0 and 3),
  lease_until timestamptz,
  next_attempt_at timestamptz not null default now(),
  last_error_code text check (last_error_code is null or last_error_code ~ '^[A-Z0-9_]{1,40}$'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  sent_at timestamptz
);
alter table public.web_store_customer_delivery_outbox enable row level security;
revoke all on public.web_store_customer_delivery_outbox from public,anon,authenticated,service_role;

alter table public.web_store_orders drop constraint if exists web_store_orders_state_check;
alter table public.web_store_orders add constraint web_store_orders_state_check check (state in (
  'pending_payment','paid','fulfilling','fulfilled','expired','cancelled','review',
  'waiting_owner','owner_processing','awaiting_customer','manual_completed','manual_rejected'
));
alter table public.web_store_payment_intents drop constraint if exists web_store_payment_intents_status_check;
alter table public.web_store_payment_intents add constraint web_store_payment_intents_status_check
  check (status in ('pending','confirmed','expired','cancelled','review'));
alter table public.web_store_financial_ledger drop constraint if exists web_store_financial_ledger_entry_type_check;
alter table public.web_store_financial_ledger add constraint web_store_financial_ledger_entry_type_check
  check (entry_type in ('customer_payment','mock_supplier_cost','mock_inventory_cost','mock_manual_service_cost','refund','compensation'));
alter table public.web_store_owner_notifications drop constraint if exists web_store_owner_notifications_kind_check;
alter table public.web_store_owner_notifications add constraint web_store_owner_notifications_kind_check
  check (kind in ('manual_service_paid','fulfillment_review'));

create table public.web_store_supplier_fulfillment_jobs (
  order_id uuid primary key references public.web_store_orders(id),
  provider text not null default 'MOCK' check (provider='MOCK'),
  request_key text not null unique check (request_key ~ '^mock:[0-9a-f-]{36}$'),
  state text not null default 'queued' check (state in ('queued','processing','fulfilled','reconciliation_required','dead_letter')),
  attempts integer not null default 0 check (attempts between 0 and 1),
  mock_reference text unique,
  error_code text check (error_code is null or error_code ~ '^[A-Z0-9_]{1,40}$'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.web_store_supplier_fulfillment_jobs enable row level security;
revoke all on public.web_store_supplier_fulfillment_jobs from public,anon,authenticated,service_role;

-- Preview contains counts only; encrypted payloads are accepted only at commit.
create function public.admin_preview_local_inventory_import(p_product_id uuid,p_fingerprints jsonb)
returns jsonb language plpgsql stable security definer set search_path='' as $$
declare total_count integer; distinct_count integer; duplicate_in_file integer; existing_count integer;
begin
  if p_product_id is null or p_fingerprints is null or jsonb_typeof(p_fingerprints)<>'array'
     or jsonb_array_length(p_fingerprints) not between 1 and 250
     or exists(select 1 from jsonb_array_elements_text(p_fingerprints) f(v) where v !~ '^[0-9a-f]{64}$')
     or not exists(select 1 from public.web_store_products where id=p_product_id and source_type='LOCAL_INVENTORY') then
    return jsonb_build_object('status','invalid_request');
  end if;
  select count(*),count(distinct value) into total_count,distinct_count
    from jsonb_array_elements_text(p_fingerprints) as f(value);
  select count(*) into existing_count from (
    select distinct value from jsonb_array_elements_text(p_fingerprints) as f(value)
  ) x join public.web_store_inventory_units u on u.product_id=p_product_id and u.payload_fingerprint=x.value;
  duplicate_in_file:=total_count-distinct_count;
  return jsonb_build_object('status','previewed','received_count',total_count,
    'unique_count',distinct_count,'duplicate_in_file',duplicate_in_file,
    'already_imported',existing_count,'will_import',greatest(0,distinct_count-existing_count));
end;
$$;

create function public.admin_import_inventory_batch(
  p_request_key uuid,p_actor_telegram_id bigint,p_product_id uuid,p_unit_cost_vnd bigint,
  p_expires_at timestamptz,p_items jsonb
) returns jsonb language plpgsql security definer set search_path='' as $$
declare product_row public.web_store_products%rowtype; old_hash text; old_result jsonb;
  request_hash_value text; batch_id_value uuid; item_value jsonb; inserted_count integer:=0;
  received_count integer; duplicate_item_count integer; changed integer; result_value jsonb;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0
     or p_product_id is null or p_unit_cost_vnd is null or p_unit_cost_vnd<0
     or p_expires_at is not null and p_expires_at<=now()
     or p_items is null or jsonb_typeof(p_items)<>'array' or jsonb_array_length(p_items) not between 1 and 250
     or octet_length(p_items::text)>1800000 then return jsonb_build_object('status','invalid_request'); end if;
  if exists(select 1 from jsonb_array_elements(p_items) as i(value)
    where jsonb_typeof(value)<>'object' or value-'fingerprint'-'ciphertext'<>'{}'::jsonb
      or value->>'fingerprint' !~ '^[0-9a-f]{64}$'
      or length(value->>'ciphertext') not between 39 and 5600
      or value->>'ciphertext' !~ '^v1\.[A-Za-z0-9_-]+$') then
    return jsonb_build_object('status','invalid_request');
  end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_request_key::text,71));
  request_hash_value:=encode(extensions.digest(jsonb_build_object('product',p_product_id,'cost',p_unit_cost_vnd,
    'expires',p_expires_at,'items',p_items)::text,'sha256'),'hex');
  select request_hash,result into old_hash,old_result from public.web_store_admin_mutations
    where request_key=p_request_key for update;
  if found then
    if old_hash<>request_hash_value then return jsonb_build_object('status','idempotency_conflict'); end if;
    return old_result||jsonb_build_object('status','replayed');
  end if;
  select * into product_row from public.web_store_products
    where id=p_product_id and source_type='LOCAL_INVENTORY' for update;
  if not found then return jsonb_build_object('status','product_not_found'); end if;
  if exists(select 1 from public.web_store_mock_inventory where product_id=p_product_id) then
    return jsonb_build_object('status','inventory_mode_conflict');
  end if;
  received_count:=jsonb_array_length(p_items);
  insert into public.web_store_inventory_batches(product_id,request_key,created_by_telegram_id,
    unit_cost_vnd,expires_at,received_count,duplicate_count)
    values(p_product_id,p_request_key,p_actor_telegram_id,p_unit_cost_vnd,p_expires_at,received_count,received_count)
    returning id into batch_id_value;
  for item_value in select value from jsonb_array_elements(p_items) loop
    insert into public.web_store_inventory_units(product_id,batch_id,payload_ciphertext,
      payload_fingerprint,unit_cost_vnd,expires_at)
      values(p_product_id,batch_id_value,item_value->>'ciphertext',item_value->>'fingerprint',
        p_unit_cost_vnd,p_expires_at) on conflict(product_id,payload_fingerprint) do nothing;
    get diagnostics changed=row_count;
    if changed=1 then
      inserted_count:=inserted_count+1;
      insert into public.web_store_inventory_movements(idempotency_key,product_id,batch_id,
        unit_id,movement_type,actor_telegram_id)
      select 'inventory-import:'||p_request_key::text||':'||u.id::text,p_product_id,batch_id_value,
        u.id,'imported',p_actor_telegram_id from public.web_store_inventory_units u
        where u.product_id=p_product_id and u.payload_fingerprint=item_value->>'fingerprint'
      on conflict(idempotency_key) do nothing;
    end if;
  end loop;
  duplicate_item_count:=received_count-inserted_count;
  update public.web_store_inventory_batches set imported_count=inserted_count,duplicate_count=duplicate_item_count
    where id=batch_id_value;
  update public.web_store_products p set stock_on_hand=(
      select count(*)::integer from public.web_store_inventory_units u where u.product_id=p.id and u.state in ('available','reserved'))
      + (select count(*)::integer from public.web_store_mock_inventory m where m.product_id=p.id and m.state in ('available','reserved')),
    cost_vnd=p_unit_cost_vnd,updated_at=now() where p.id=p_product_id;
  insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type)
    values(p_product_id,p_actor_telegram_id,'inventory_import','LOCAL_INVENTORY');
  result_value:=jsonb_build_object('status','imported','batch_id',batch_id_value,
    'received_count',received_count,'imported_count',inserted_count,'duplicate_count',duplicate_item_count,
    'publication_state',product_row.publication_state);
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,request_hash_value,result_value);
  return result_value;
exception when unique_violation then return jsonb_build_object('status','idempotency_conflict');
end;
$$;

create function public.admin_list_inventory_batches()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object('id',b.id,'product_id',b.product_id,'sku',p.sku,
    'title',p.title,'unit_cost_vnd',b.unit_cost_vnd,'expires_at',b.expires_at,
    'received_count',b.received_count,'imported_count',b.imported_count,'duplicate_count',b.duplicate_count,
    'state',b.state,'created_at',b.created_at,
    'available_count',(select count(*) from public.web_store_inventory_units u where u.batch_id=b.id and u.state='available'),
    'reserved_count',(select count(*) from public.web_store_inventory_units u where u.batch_id=b.id and u.state='reserved'),
    'delivered_count',(select count(*) from public.web_store_inventory_units u where u.batch_id=b.id and u.state='delivered'),
    'quarantined_count',(select count(*) from public.web_store_inventory_units u where u.batch_id=b.id and u.state='quarantined'))
    order by b.created_at desc),'[]'::jsonb)
  from (select * from public.web_store_inventory_batches order by created_at desc limit 100) b
  join public.web_store_products p on p.id=b.product_id;
$$;

create function public.admin_list_inventory_units()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object('id',u.id,'product_id',u.product_id,'sku',p.sku,
    'batch_id',u.batch_id,'state',u.state,'unit_cost_vnd',u.unit_cost_vnd,'expires_at',u.expires_at,
    'created_at',u.created_at) order by u.created_at desc),'[]'::jsonb)
  from (select * from public.web_store_inventory_units order by created_at desc limit 500) u
  join public.web_store_products p on p.id=u.product_id;
$$;

create function public.admin_list_inventory_movements()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',m.id,'product_id',m.product_id,'sku',p.sku,'title',p.title,'unit_id',m.unit_id,
    'batch_id',m.batch_id,'order_id',m.order_id,'movement_type',m.movement_type,
    'actor_telegram_id',m.actor_telegram_id,'created_at',m.created_at
  ) order by m.id desc),'[]'::jsonb)
  from (select * from public.web_store_inventory_movements order by id desc limit 500) m
  join public.web_store_products p on p.id=m.product_id;
$$;

create function public.admin_quarantine_inventory_unit(p_request_key uuid,p_actor_telegram_id bigint,
  p_unit_id uuid,p_quarantine boolean)
returns jsonb language plpgsql security definer set search_path='' as $$
declare old_hash text;old_result jsonb;unit_row public.web_store_inventory_units%rowtype;
  prior_state text;target_state text;hash_value text;result_value jsonb;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0 or p_unit_id is null
     or p_quarantine is null then return jsonb_build_object('status','invalid_request'); end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_request_key::text,72));
  hash_value:=encode(extensions.digest(jsonb_build_object('unit',p_unit_id,'quarantine',p_quarantine)::text,'sha256'),'hex');
  select request_hash,result into old_hash,old_result from public.web_store_admin_mutations where request_key=p_request_key for update;
  if found then if old_hash<>hash_value then return jsonb_build_object('status','idempotency_conflict'); end if;return old_result||jsonb_build_object('status','replayed');end if;
  select * into unit_row from public.web_store_inventory_units where id=p_unit_id for update;
  if not found then return jsonb_build_object('status','not_found');end if;
  if (p_quarantine and unit_row.state<>'available') or (not p_quarantine and unit_row.state<>'quarantined') then
    return jsonb_build_object('status','invalid_transition');end if;
  if not p_quarantine and unit_row.expires_at is not null and unit_row.expires_at<=now() then
    return jsonb_build_object('status','invalid_transition');
  end if;
  prior_state:=unit_row.state;target_state:=case when p_quarantine then 'quarantined' else 'available' end;
  update public.web_store_inventory_units set state=target_state where id=p_unit_id;
  insert into public.web_store_inventory_movements(idempotency_key,product_id,batch_id,unit_id,movement_type,actor_telegram_id)
    values('inventory-quarantine:'||p_request_key::text,unit_row.product_id,unit_row.batch_id,p_unit_id,
      case when p_quarantine then 'quarantined' else 'restored' end,p_actor_telegram_id);
  update public.web_store_products set stock_on_hand=greatest(0,stock_on_hand+case when p_quarantine then -1 else 1 end),updated_at=now()
    where id=unit_row.product_id;
  result_value:=jsonb_build_object('status','updated','unit_id',p_unit_id,'state',target_state);
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,hash_value,result_value);
  return result_value;
end;
$$;

create function public.expire_local_inventory()
returns jsonb language plpgsql security definer set search_path='' as $$
declare expired_count integer:=0;
begin
  with expired as (
    update public.web_store_inventory_units set state='expired',reservation_order_id=null,reserved_at=null
      where state in ('available','quarantined') and expires_at is not null and expires_at<=now()
      returning id,product_id,batch_id
  ), movements as (
    insert into public.web_store_inventory_movements(idempotency_key,product_id,unit_id,batch_id,movement_type)
      select 'inventory-expire:'||id::text,product_id,id,batch_id,'expired' from expired
      on conflict(idempotency_key) do nothing returning id
  ), products as (
    update public.web_store_products p set stock_on_hand=greatest(0,p.stock_on_hand-x.cnt),updated_at=now()
    from (select product_id,count(*)::integer cnt from expired group by product_id) x
    where p.id=x.product_id returning p.id
  ) select count(*)::integer into expired_count from expired;
  update public.web_store_inventory_batches b set state=case
    when exists(select 1 from public.web_store_inventory_units u where u.batch_id=b.id and u.state='expired')
      and not exists(select 1 from public.web_store_inventory_units u where u.batch_id=b.id and u.state in ('available','reserved','quarantined')) then 'expired'
    when not exists(select 1 from public.web_store_inventory_units u where u.batch_id=b.id and u.state in ('available','reserved','quarantined')) then 'depleted'
    else b.state end
    where b.state='active';
  return jsonb_build_object('status','expired','count',expired_count);
end;
$$;

-- Supplier catalog snapshots only create draft records and update existing
-- SUPPLIER_API mappings. Local and manual products are never overwritten.
create function public.admin_sync_supplier_catalog(p_request_key uuid,p_actor_telegram_id bigint,p_products jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare item jsonb; product_row public.web_store_products%rowtype; item_id text; item_title text;
  item_cost bigint; item_stock integer; price_value bigint; request_hash_value text;
  category_markup numeric; category_fixed_add bigint; category_fixed_price bigint; effective_markup numeric;
  old_hash text; old_result jsonb; created_count integer:=0; updated_count integer:=0;
  retired_count integer:=0; cost_changed_count integer:=0; price_changed_count integer:=0; stock_changed_count integer:=0;
  result_value jsonb; item_count integer;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0
     or p_products is null or jsonb_typeof(p_products)<>'array'
     or jsonb_array_length(p_products) not between 1 and 2000 or octet_length(p_products::text)>4000000
     or exists(select 1 from jsonb_array_elements(p_products) e(v) where jsonb_typeof(v)<>'object'
       or not (v ?& array['product_id','title','cost_vnd','stock','product_type','promotions','purchase_requirements','automatic_purchase_supported'])
       or v-'product_id'-'title'-'description'-'cost_vnd'-'stock'-'product_type'-'promotions'-'purchase_requirements'-'automatic_purchase_supported'-'duration_label'<>'{}'::jsonb
       or coalesce(v->>'product_id','') !~ '^[A-Za-z0-9._:-]{1,120}$'
       or coalesce(v->>'title','') !~ '^.{1,180}$' or position(chr(10) in coalesce(v->>'title',''))>0
       or position(chr(13) in coalesce(v->>'title',''))>0
       or (v ? 'description' and (jsonb_typeof(v->'description')<>'string' or length(v->>'description')>5000))
       or jsonb_typeof(v->'cost_vnd')<>'number'
       or coalesce(v->>'cost_vnd','') !~ '^(0|[1-9][0-9]{0,11})$'
       or case when jsonb_typeof(v->'stock')='null' then false else
          jsonb_typeof(v->'stock')<>'number' or coalesce(v->>'stock','') !~ '^(0|[1-9][0-9]{0,7})$' end
       or case when jsonb_typeof(v->'product_type')='null' then false else
          jsonb_typeof(v->'product_type')<>'string' or v->>'product_type' not in ('account','slot','upgrade_account') end
       or jsonb_typeof(v->'automatic_purchase_supported')<>'boolean'
       or (v ? 'duration_label' and (jsonb_typeof(v->'duration_label')<>'string'
         or length(v->>'duration_label')>120 or position(chr(10) in v->>'duration_label')>0
         or position(chr(13) in v->>'duration_label')>0))
       or jsonb_typeof(v->'promotions')<>'array' or length((v->'promotions')::text)>8192
       or jsonb_typeof(v->'purchase_requirements')<>'object' or length((v->'purchase_requirements')::text)>8192)
     or (select count(*)<>count(distinct x.v->>'product_id') from jsonb_array_elements(p_products) x(v)) then
    return jsonb_build_object('status','invalid_request');
  end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_request_key::text,73));
  request_hash_value:=encode(extensions.digest(p_products::text,'sha256'),'hex');
  select request_hash,result into old_hash,old_result from public.web_store_admin_mutations where request_key=p_request_key for update;
  if found then
    if old_hash<>request_hash_value then return jsonb_build_object('status','idempotency_conflict');end if;
    return old_result||jsonb_build_object('status','replayed');
  end if;
  if exists(select 1 from public.web_store_products p
    where p.source_type<>'SUPPLIER_API' and p.source_product_key is not null
      and exists(select 1 from jsonb_array_elements(p_products) i(v) where i.v->>'product_id'=p.source_product_key)) then
    return jsonb_build_object('status','source_mapping_conflict');
  end if;
  item_count:=jsonb_array_length(p_products);
  for item in select value from jsonb_array_elements(p_products) loop
    item_id:=item->>'product_id';item_title:=item->>'title';item_cost:=(item->>'cost_vnd')::bigint;
    item_stock:=case when item->'stock'='null'::jsonb then null else (item->>'stock')::integer end;
    select * into product_row from public.web_store_products where source_type='SUPPLIER_API'
      and source_product_key=item_id for update;
    if found then
      select c.markup_percent,c.markup_fixed_vnd,c.fixed_price_vnd
        into category_markup,category_fixed_add,category_fixed_price
        from public.web_store_categories c where c.category_key=product_row.category_key;
      if not found then category_markup:=null;category_fixed_add:=0;category_fixed_price:=null;end if;
      effective_markup:=coalesce(category_markup,product_row.markup_percent);
      price_value:=coalesce(category_fixed_price,
        ceil(item_cost*(1+effective_markup/100))::bigint+coalesce(category_fixed_add,0));
      if product_row.cost_vnd is distinct from item_cost then cost_changed_count:=cost_changed_count+1;end if;
      if product_row.price_vnd is distinct from price_value then price_changed_count:=price_changed_count+1;end if;
      if product_row.supplier_stock is distinct from item_stock then stock_changed_count:=stock_changed_count+1;end if;
      update public.web_store_products set title=item_title,title_en=coalesce(nullif(title_en,''),item_title),
        description=case when item ? 'description' then item->>'description' else description end,
        cost_vnd=item_cost,price_vnd=greatest(1,price_value),
        duration_label=case when item ? 'duration_label' then item->>'duration_label' else duration_label end,
        supplier_product_type=nullif(item->>'product_type','null'),supplier_promotions=item->'promotions',
        supplier_purchase_requirements=item->'purchase_requirements',
        supplier_automatic_purchase_supported=(item->>'automatic_purchase_supported')::boolean,
        promo_price_vnd=case when promo_price_vnd<price_value then promo_price_vnd else null end,
        supplier_stock=item_stock,stock_on_hand=greatest(stock_reserved,coalesce(item_stock,0)),
        supplier_status=case when coalesce(item_stock,0)>0 then 'active' else 'unavailable' end,
        supplier_synced_at=now(),active=publication_state='published' and coalesce(item_stock,0)>0,updated_at=now()
        where id=product_row.id;
      if product_row.price_vnd is distinct from price_value or product_row.cost_vnd is distinct from item_cost then
        insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type)
          values(product_row.id,p_actor_telegram_id,'admin_update','SUPPLIER_API');
      end if;
      updated_count:=updated_count+1;
    else
      price_value:=ceil(item_cost*1.13)::bigint;
      insert into public.web_store_products(sku,title,title_en,description,description_en,price_vnd,cost_vnd,duration_label,
        stock_on_hand,stock_reserved,active,source_mode,source_type,source_product_key,quantity_limit,
        supplier_stock,supplier_status,supplier_synced_at,publication_state,markup_percent,
        supplier_product_type,supplier_promotions,supplier_purchase_requirements,supplier_automatic_purchase_supported)
      values('HITMEOW-'||substr(encode(extensions.digest(item_id,'sha256'),'hex'),1,16),item_title,item_title,
        coalesce(item->>'description',''),'Supplier catalog snapshot; draft until owner review.',
        greatest(1,price_value),item_cost,coalesce(item->>'duration_label',''),coalesce(item_stock,0),0,false,'MOCK','SUPPLIER_API',item_id,20,
        item_stock,case when coalesce(item_stock,0)>0 then 'active' else 'unavailable' end,now(),'draft',13.00,
        nullif(item->>'product_type','null'),item->'promotions',item->'purchase_requirements',(item->>'automatic_purchase_supported')::boolean)
      returning * into product_row;
      insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type)
        values(product_row.id,p_actor_telegram_id,'admin_create','SUPPLIER_API');
      created_count:=created_count+1;
    end if;
  end loop;
  update public.web_store_products p set supplier_status='retired',supplier_stock=0,supplier_synced_at=now(),
    stock_on_hand=stock_reserved,active=false,updated_at=now()
    where p.source_type='SUPPLIER_API' and p.source_product_key is not null
      and p.supplier_status<>'retired'
      and not exists(select 1 from jsonb_array_elements(p_products) i(v) where i.v->>'product_id'=p.source_product_key);
  get diagnostics retired_count=row_count;
  insert into public.web_store_supplier_sync_runs(mode,status,actor_telegram_id,received_count,
    created_count,updated_count,retired_count,cost_changed_count,price_changed_count,stock_changed_count,finished_at)
  values('LIVE_READ_ONLY','SUCCEEDED',p_actor_telegram_id,item_count,created_count,updated_count,retired_count,
    cost_changed_count,price_changed_count,stock_changed_count,now());
  result_value:=jsonb_build_object('status','synchronized','received_count',item_count,
    'created_count',created_count,'updated_count',updated_count,'retired_count',retired_count,
    'cost_changed_count',cost_changed_count,'price_changed_count',price_changed_count,'stock_changed_count',stock_changed_count,
    'publication_state','draft_for_new_products');
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,request_hash_value,result_value);
  return result_value;
end;
$$;

create or replace function public.admin_set_product_state(p_request_key uuid,p_actor_telegram_id bigint,p_product_id uuid,p_state text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare current_row public.web_store_products%rowtype; result_value jsonb; hash_value text; old_hash text; old_result jsonb;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0 or p_product_id is null
     or p_state not in ('draft','published','hidden','archived') then return jsonb_build_object('status','invalid_request'); end if;
  perform pg_advisory_xact_lock(hashtextextended(p_request_key::text,0));
  hash_value:=encode(extensions.digest(jsonb_build_object('id',p_product_id,'state',p_state)::text,'sha256'),'hex');
  select request_hash,result into old_hash,old_result from public.web_store_admin_mutations where request_key=p_request_key for update;
  if found then
    if old_hash<>hash_value then return jsonb_build_object('status','idempotency_conflict'); end if;
    return old_result || jsonb_build_object('status','replayed');
  end if;
  select * into current_row from public.web_store_products where id=p_product_id for update;
  if not found then return jsonb_build_object('status','not_found'); end if;
  if p_state='published' and current_row.source_type='SUPPLIER_API'
     and (current_row.supplier_status<>'active' or current_row.supplier_synced_at is null
       or current_row.supplier_synced_at<now()-interval '24 hours'
       or coalesce(current_row.supplier_stock,0)<=current_row.stock_reserved) then
    return jsonb_build_object('status','supplier_unverified');
  end if;
  if current_row.publication_state=p_state then result_value:=jsonb_build_object('status','unchanged','state',p_state);
  else
    update public.web_store_products set publication_state=p_state,
      active=case when p_state='published' then case when source_type='SUPPLIER_API'
        then coalesce(supplier_stock,0)>stock_reserved else true end else false end,
      updated_at=now() where id=p_product_id;
    insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type)
      values(p_product_id,p_actor_telegram_id,'admin_state',current_row.source_type);
    result_value:=jsonb_build_object('status','updated','state',p_state);
  end if;
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,hash_value,result_value);
  return result_value;
end;
$$;

create function public.record_mock_manual_service_cost()
returns trigger language plpgsql security definer set search_path='' as $$
declare cost_value bigint;
begin
  if old.state is distinct from new.state and new.state='completed' then
    select coalesce(sum(i.unit_cost_vnd*i.quantity),0)::bigint into cost_value
      from public.web_store_order_items i where i.order_id=new.order_id;
    if cost_value>0 then
      insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,idempotency_key)
        values(new.order_id,'mock_manual_service_cost',cost_value,'mock-manual-service-cost:'||new.order_id::text)
        on conflict(idempotency_key) do nothing;
    end if;
  end if;
  return new;
end;
$$;
create trigger web_store_manual_service_cost_after_completion
  after update of state on public.web_store_manual_service_jobs
  for each row execute function public.record_mock_manual_service_cost();

create function public.admin_record_supplier_sync(p_actor_telegram_id bigint,p_mode text,p_status text,
  p_received integer,p_created integer,p_updated integer,p_retired integer,p_error_code text default null)
returns jsonb language plpgsql security definer set search_path='' as $$
declare id_value uuid;
begin
  if p_actor_telegram_id is null or p_actor_telegram_id<=0 or p_mode is null or p_mode not in ('MOCK','LIVE_READ_ONLY')
     or p_status is null or p_status not in ('MOCK_PREVIEW','BLOCKED_WALLET_VERIFICATION','SUCCEEDED','FAILED')
     or p_received is null or p_received not between 0 and 2000 or p_created is null or p_created not between 0 and p_received
     or p_updated is null or p_updated not between 0 and p_received or p_retired is null or p_retired not between 0 and 2000
     or (p_error_code is not null and p_error_code !~ '^[A-Z0-9_]{1,40}$') then
    return jsonb_build_object('status','invalid_request');end if;
  insert into public.web_store_supplier_sync_runs(mode,status,actor_telegram_id,received_count,
    created_count,updated_count,retired_count,error_code,finished_at)
  values(p_mode,p_status,p_actor_telegram_id,p_received,p_created,p_updated,p_retired,p_error_code,now())
  returning id into id_value;
  return jsonb_build_object('status','recorded','id',id_value);
end;
$$;

create function public.admin_list_supplier_sync_runs()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object('id',id,'mode',mode,'status',status,
    'received_count',received_count,'created_count',created_count,'updated_count',updated_count,
    'retired_count',retired_count,'cost_changed_count',cost_changed_count,
    'price_changed_count',price_changed_count,'stock_changed_count',stock_changed_count,
    'error_code',error_code,'started_at',started_at,'finished_at',finished_at)
    order by started_at desc),'[]'::jsonb)
  from (select * from public.web_store_supplier_sync_runs order by started_at desc limit 50) s;
$$;

-- Supplier purchases are simulated only. A product's source never causes an
-- upstream POST. A future provider implementation must use a separate review.
create or replace function public.process_web_store_fulfillment()
returns jsonb language plpgsql security definer set search_path='' as $$
declare job_row public.web_store_fulfillment_jobs%rowtype; order_row public.web_store_orders%rowtype;
  source_value text; source_count integer; line_count integer; expected_count integer;
  allocated_count integer; unit_row record; item_row record; cost_value bigint:=0;
  ciphertexts jsonb:='[]'::jsonb; supplier_state text; supplier_reference text;
begin
  select f.* into job_row from public.web_store_fulfillment_jobs f
    join public.web_store_orders o on o.id=f.order_id
    where f.state='pending' and f.mode='MOCK' and o.state='paid'
    order by f.created_at for update of f skip locked limit 1;
  if not found then return jsonb_build_object('status','idle');end if;
  select * into order_row from public.web_store_orders where id=job_row.order_id for update;
  select count(*),count(distinct p.source_type),min(p.source_type)
    into line_count,source_count,source_value
    from public.web_store_order_items i join public.web_store_products p on p.id=i.product_id
    where i.order_id=job_row.order_id;
  if line_count=0 or source_count<>1 then
    update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=job_row.id;
    update public.web_store_orders set state='review',updated_at=now() where id=job_row.order_id;
    insert into public.web_store_review_events(order_id,reason) values(job_row.order_id,'mixed_or_empty_source_order');
    return jsonb_build_object('status','review','order_id',job_row.order_id);
  end if;

  if source_value='MANUAL_SERVICE' then
    update public.web_store_fulfillment_jobs set state='waiting_owner',updated_at=now() where id=job_row.id;
    update public.web_store_orders set state='waiting_owner',updated_at=now() where id=job_row.order_id;
    update public.web_store_products p set stock_reserved=greatest(0,p.stock_reserved-i.quantity)
      from public.web_store_order_items i where i.order_id=job_row.order_id and i.product_id=p.id;
    insert into public.web_store_manual_service_jobs(order_id,state)
      values(job_row.order_id,'waiting_owner') on conflict(order_id) do nothing;
    insert into public.web_store_owner_notifications(order_id,kind)
      values(job_row.order_id,'manual_service_paid') on conflict(order_id,kind) do nothing;
    return jsonb_build_object('status','manual_queued','order_id',job_row.order_id);
  end if;

  if source_value='SUPPLIER_API' then
    insert into public.web_store_supplier_fulfillment_jobs(order_id,request_key,state)
      values(job_row.order_id,'mock:'||job_row.order_id::text,'queued') on conflict(order_id) do nothing;
    select state into supplier_state from public.web_store_supplier_fulfillment_jobs
      where order_id=job_row.order_id for update;
    if supplier_state in ('processing','reconciliation_required','dead_letter') then
      update public.web_store_supplier_fulfillment_jobs set state='reconciliation_required',
        error_code='SUPPLIER_OUTCOME_UNKNOWN',updated_at=now() where order_id=job_row.order_id;
      update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=job_row.id;
      update public.web_store_orders set state='review',updated_at=now() where id=job_row.order_id;
      insert into public.web_store_review_events(order_id,reason) values(job_row.order_id,'mock_supplier_reconciliation_required');
      return jsonb_build_object('status','reconciliation_required','order_id',job_row.order_id);
    end if;
    if supplier_state='fulfilled' then return jsonb_build_object('status','already_fulfilled','order_id',job_row.order_id);end if;
    update public.web_store_supplier_fulfillment_jobs set state='processing',attempts=1,updated_at=now()
      where order_id=job_row.order_id and state='queued';
    update public.web_store_fulfillment_jobs set state='processing',attempts=attempts+1,updated_at=now()
      where id=job_row.id and state='pending';
    update public.web_store_orders set state='fulfilling',updated_at=now() where id=job_row.order_id and state='paid';
    select coalesce(sum(unit_cost_vnd*quantity),0)::bigint into cost_value
      from public.web_store_order_items where order_id=job_row.order_id;
    supplier_reference:='MOCK-'||replace(job_row.order_id::text,'-','');
    update public.web_store_supplier_fulfillment_jobs set state='fulfilled',mock_reference=supplier_reference,
      updated_at=now() where order_id=job_row.order_id and state='processing';
    update public.web_store_fulfillment_jobs set state='delivered',delivery_payload='MOCK:SUPPLIER_PURCHASE_SIMULATED',
      delivered_at=now(),updated_at=now() where id=job_row.id;
    update public.web_store_orders set state='fulfilled',fulfilled_at=now(),updated_at=now() where id=job_row.order_id;
    if cost_value>0 then insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,idempotency_key)
      values(job_row.order_id,'mock_supplier_cost',cost_value,'mock-supplier-cost:'||job_row.order_id::text) on conflict(idempotency_key) do nothing;end if;
    if order_row.sales_channel='TELEGRAM' and order_row.telegram_chat_id is not null then
      insert into public.web_store_customer_delivery_outbox(order_id,delivery_kind,payload_ciphertexts)
        values(job_row.order_id,'MOCK_SUPPLIER','[]'::jsonb) on conflict(order_id) do nothing;
    end if;
    return jsonb_build_object('status','mock_supplier_fulfilled','order_id',job_row.order_id,'mock_reference',supplier_reference,'cost_vnd',cost_value);
  end if;

  if source_value<>'LOCAL_INVENTORY' then
    update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=job_row.id;
    update public.web_store_orders set state='review',updated_at=now() where id=job_row.order_id;
    insert into public.web_store_review_events(order_id,reason) values(job_row.order_id,'unknown_fulfillment_source');
    return jsonb_build_object('status','review','order_id',job_row.order_id);
  end if;

  select coalesce(sum(quantity),0)::integer into expected_count from public.web_store_order_items
    where order_id=job_row.order_id;
  select count(*)::integer into allocated_count from public.web_store_inventory_units
    where reservation_order_id=job_row.order_id and state='reserved';
  if allocated_count>0 then
    if allocated_count<>expected_count or exists(select 1 from public.web_store_inventory_units
      where reservation_order_id=job_row.order_id and state='reserved' and expires_at is not null and expires_at<=now()) then
      update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=job_row.id;
      update public.web_store_orders set state='review',updated_at=now() where id=job_row.order_id;
      insert into public.web_store_review_events(order_id,reason) values(job_row.order_id,'encrypted_inventory_unavailable');
      return jsonb_build_object('status','review','order_id',job_row.order_id);
    end if;
    update public.web_store_fulfillment_jobs set state='processing',attempts=attempts+1,updated_at=now()
      where id=job_row.id and state='pending';
    update public.web_store_orders set state='fulfilling',updated_at=now() where id=job_row.order_id and state='paid';
    for unit_row in select id,product_id,payload_ciphertext,unit_cost_vnd from public.web_store_inventory_units
      where reservation_order_id=job_row.order_id and state='reserved' order by id for update loop
      update public.web_store_inventory_units set state='delivered',reservation_order_id=null,reserved_at=null,
        delivered_order_id=job_row.order_id,delivered_at=now() where id=unit_row.id and state='reserved';
      insert into public.web_store_inventory_movements(idempotency_key,product_id,unit_id,order_id,movement_type)
        values('inventory-deliver:'||job_row.order_id::text||':'||unit_row.id::text,
          unit_row.product_id,unit_row.id,job_row.order_id,'delivered') on conflict(idempotency_key) do nothing;
      ciphertexts:=ciphertexts||jsonb_build_array(jsonb_build_object('product_id',unit_row.product_id,'ciphertext',unit_row.payload_ciphertext));
      cost_value:=cost_value+unit_row.unit_cost_vnd;
    end loop;
    update public.web_store_products p set stock_on_hand=greatest(0,p.stock_on_hand-r.quantity),
      stock_reserved=greatest(0,p.stock_reserved-r.quantity),updated_at=now()
      from (select product_id,sum(quantity)::integer quantity from public.web_store_order_items
        where order_id=job_row.order_id group by product_id) r where p.id=r.product_id;
    update public.web_store_fulfillment_jobs set state='delivered',delivery_payload='MOCK:ENCRYPTED_LOCAL_INVENTORY',
      delivered_at=now(),updated_at=now() where id=job_row.id;
    update public.web_store_orders set state='fulfilled',fulfilled_at=now(),updated_at=now() where id=job_row.order_id;
    if cost_value>0 then insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,idempotency_key)
      values(job_row.order_id,'mock_inventory_cost',cost_value,'mock-inventory-cost:'||job_row.order_id::text) on conflict(idempotency_key) do nothing;end if;
    if order_row.sales_channel='TELEGRAM' and order_row.telegram_chat_id is not null then
      insert into public.web_store_customer_delivery_outbox(order_id,delivery_kind,payload_ciphertexts)
        values(job_row.order_id,'LOCAL_INVENTORY',ciphertexts) on conflict(order_id) do nothing;
    end if;
    return jsonb_build_object('status','delivered','order_id',job_row.order_id,'mock_item_count',allocated_count,'cost_vnd',cost_value);
  end if;

  -- Existing labelled MOCK fixtures continue through the legacy allocator.
  for item_row in select i.product_id,i.quantity from public.web_store_order_items i
    where i.order_id=job_row.order_id order by i.product_id loop
    perform 1 from public.web_store_products where id=item_row.product_id and source_type='LOCAL_INVENTORY' for update;
    if not found or (select count(*) from public.web_store_mock_inventory
      where product_id=item_row.product_id and state='available')<item_row.quantity then
      update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=job_row.id;
      update public.web_store_orders set state='review',updated_at=now() where id=job_row.order_id;
      insert into public.web_store_review_events(order_id,reason) values(job_row.order_id,'mock_inventory_unavailable');
      return jsonb_build_object('status','review','order_id',job_row.order_id);
    end if;
  end loop;
  update public.web_store_fulfillment_jobs set state='processing',attempts=attempts+1,updated_at=now() where id=job_row.id;
  update public.web_store_orders set state='fulfilling',updated_at=now() where id=job_row.order_id and state='paid';
  for item_row in select id,product_id,quantity from public.web_store_order_items
    where order_id=job_row.order_id order by id loop
    for allocated_count in 1..item_row.quantity loop
      select * into unit_row from public.web_store_mock_inventory where product_id=item_row.product_id
        and state='available' order by created_at for update skip locked limit 1;
      if not found then raise exception using errcode='P0001',message='MOCK_INVENTORY_UNAVAILABLE';end if;
      update public.web_store_mock_inventory set state='delivered',delivered_order_id=job_row.order_id,
        delivered_at=now() where id=unit_row.id and state='available';
      update public.web_store_products set stock_reserved=greatest(0,stock_reserved-1),
        stock_on_hand=greatest(0,stock_on_hand-1) where id=item_row.product_id;
      cost_value:=cost_value+unit_row.cost_vnd;ciphertexts:=ciphertexts||jsonb_build_array(unit_row.delivery_payload);
    end loop;
  end loop;
  update public.web_store_fulfillment_jobs set state='delivered',delivery_payload='MOCK:'||ciphertexts::text,
    delivered_at=now(),updated_at=now() where id=job_row.id;
  update public.web_store_orders set state='fulfilled',fulfilled_at=now(),updated_at=now() where id=job_row.order_id;
  if cost_value>0 then insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,idempotency_key)
    values(job_row.order_id,'mock_supplier_cost',cost_value,'mock-cost:'||job_row.order_id::text) on conflict(idempotency_key) do nothing;end if;
  return jsonb_build_object('status','delivered','order_id',job_row.order_id,'mock_item_count',expected_count,'cost_vnd',cost_value);
end;
$$;

create function public.claim_web_store_customer_delivery()
returns jsonb language plpgsql security definer set search_path='' as $$
declare item public.web_store_customer_delivery_outbox%rowtype;chat_id_value bigint;
begin
  update public.web_store_customer_delivery_outbox set status='needs_review',lease_until=null,updated_at=now()
    where status='sending' and lease_until<=now();
  select * into item from public.web_store_customer_delivery_outbox
    where status='queued' and next_attempt_at<=now() and attempts<3
    order by next_attempt_at,created_at for update skip locked limit 1;
  if not found then return null;end if;
  select telegram_chat_id into chat_id_value from public.web_store_orders
    where id=item.order_id and sales_channel='TELEGRAM';
  if chat_id_value is null then
    update public.web_store_customer_delivery_outbox set status='needs_review',updated_at=now() where order_id=item.order_id;
    return null;
  end if;
  update public.web_store_customer_delivery_outbox set status='sending',attempts=attempts+1,
    lease_until=now()+interval '45 seconds',updated_at=now() where order_id=item.order_id and status='queued';
  return jsonb_build_object('order_id',item.order_id,'chat_id',chat_id_value,
    'delivery_kind',item.delivery_kind,'payload_ciphertexts',item.payload_ciphertexts);
end;
$$;

create function public.finish_web_store_customer_delivery(p_order_id uuid,p_sent boolean)
returns jsonb language plpgsql security definer set search_path='' as $$
declare changed integer;
begin
  if p_order_id is null or p_sent is null then return jsonb_build_object('status','invalid_request');end if;
  update public.web_store_customer_delivery_outbox set status=case when p_sent then 'sent' else 'needs_review' end,
    lease_until=null,sent_at=case when p_sent then now() else null end,updated_at=now()
    where order_id=p_order_id and status='sending' and attempts=1;
  get diagnostics changed=row_count;
  if changed=1 and not p_sent then
    insert into public.web_store_owner_notifications(order_id,kind)
      values(p_order_id,'fulfillment_review') on conflict(order_id,kind) do nothing;
  end if;
  return jsonb_build_object('status',case when changed=1 then case when p_sent then 'sent' else 'needs_review' end else 'unchanged' end);
end;
$$;

create function public.finish_web_store_customer_delivery_v2(
  p_order_id uuid,p_outcome text,p_error_code text default null,p_retry_after_seconds integer default null
)
returns jsonb language plpgsql security definer set search_path='' as $$
declare delivery public.web_store_customer_delivery_outbox%rowtype;next_state text;delay_seconds integer;
begin
  if p_order_id is null or p_outcome is null or p_outcome not in ('sent','rejected','uncertain')
     or (p_error_code is not null and p_error_code !~ '^[A-Z0-9_]{1,40}$')
     or (p_retry_after_seconds is not null and p_retry_after_seconds not between 1 and 86400) then
    return jsonb_build_object('status','invalid_request');
  end if;
  select * into delivery from public.web_store_customer_delivery_outbox
    where order_id=p_order_id and status='sending' and lease_until>now() for update;
  if not found then return jsonb_build_object('status','unchanged');end if;
  if p_outcome='sent' then
    update public.web_store_customer_delivery_outbox set status='sent',lease_until=null,
      sent_at=now(),last_error_code=null,updated_at=now() where order_id=p_order_id;
    return jsonb_build_object('status','sent');
  end if;
  if p_outcome='rejected' and p_error_code='TELEGRAM_RATE_LIMITED'
     and p_retry_after_seconds is not null and delivery.attempts<3 then
    delay_seconds:=p_retry_after_seconds;
    update public.web_store_customer_delivery_outbox set status='queued',lease_until=null,
      next_attempt_at=now()+pg_catalog.make_interval(secs=>delay_seconds),
      last_error_code=p_error_code,updated_at=now()
      where order_id=p_order_id;
    return jsonb_build_object('status','retry_scheduled','attempts',delivery.attempts,'retry_after_seconds',delay_seconds);
  end if;
  next_state:=case when p_outcome='rejected' then 'dead_letter' else 'needs_review' end;
  update public.web_store_customer_delivery_outbox set status=next_state,lease_until=null,
    last_error_code=coalesce(p_error_code,case when p_outcome='uncertain' then 'DELIVERY_OUTCOME_UNKNOWN' else 'TELEGRAM_REJECTED' end),
    updated_at=now() where order_id=p_order_id;
  insert into public.web_store_owner_notifications(order_id,kind)
    values(p_order_id,'fulfillment_review') on conflict(order_id,kind) do nothing;
  return jsonb_build_object('status',next_state);
end;
$$;

create function public.admin_list_fulfillment_jobs()
returns jsonb language sql stable security definer set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'order_id',o.id,'order_state',o.state,'source_type',src.source_type,
    'fulfillment_state',f.state,'fulfillment_attempts',f.attempts,
    'supplier_state',s.state,'supplier_attempts',s.attempts,
    'delivery_kind',d.delivery_kind,'delivery_state',d.status,'delivery_attempts',d.attempts,
    'delivery_next_attempt_at',d.next_attempt_at,'delivery_error_code',d.last_error_code,
    'updated_at',greatest(o.updated_at,f.updated_at,coalesce(s.updated_at,f.updated_at),coalesce(d.updated_at,f.updated_at))
  ) order by o.updated_at desc),'[]'::jsonb)
  from (select * from public.web_store_fulfillment_jobs order by updated_at desc limit 200) f
  join public.web_store_orders o on o.id=f.order_id
  join lateral (select min(p.source_type) as source_type from public.web_store_order_items i
    join public.web_store_products p on p.id=i.product_id where i.order_id=o.id) src on true
  left join public.web_store_supplier_fulfillment_jobs s on s.order_id=o.id
  left join public.web_store_customer_delivery_outbox d on d.order_id=o.id
  where src.source_type in ('SUPPLIER_API','LOCAL_INVENTORY');
$$;

create or replace function public.claim_web_store_owner_notification(p_owner_chat_id bigint)
returns jsonb language plpgsql security definer set search_path='' as $$
declare n public.web_store_owner_notifications%rowtype;message text;order_value uuid;markup jsonb;
begin
  if p_owner_chat_id is null or p_owner_chat_id<=0 then return null;end if;
  select * into n from public.web_store_owner_notifications where status='queued'
    order by created_at for update skip locked limit 1;
  if not found then return null;end if;
  update public.web_store_owner_notifications set status='sending',attempts=1,updated_at=now() where id=n.id;
  if n.kind='fulfillment_review' then
    select o.id,'Giao hàng Telegram cần owner kiểm tra'||E'\nMã đơn: '||o.id::text||
      E'\nMở Admin để xác minh trạng thái giao. Worker không tự gửi lại để tránh giao trùng.'
      into order_value,message from public.web_store_orders o where o.id=n.order_id;
    if order_value is null then
      update public.web_store_owner_notifications set status='review',updated_at=now() where id=n.id;
      return null;
    end if;
    return jsonb_build_object('id',n.id,'order_id',order_value,'chat_id',p_owner_chat_id,'text',message);
  end if;
  select o.id,
    'Dịch vụ owner cần tiếp nhận'||E'\nMã đơn: '||o.id::text||E'\nDịch vụ: '||p.title||
      E'\nSố tiền: '||o.amount_vnd::text||' VND'||
      E'\nYêu cầu khách: '||coalesce(array_to_string(array(select jsonb_array_elements_text(p.customer_fields)),', '),'không yêu cầu thêm')||
      E'\nKhông yêu cầu mật khẩu, OTP, cookie hoặc token.'
    into order_value,message from public.web_store_orders o join public.web_store_order_items i on i.order_id=o.id
    join public.web_store_products p on p.id=i.product_id where o.id=n.order_id and p.source_type='MANUAL_SERVICE';
  if order_value is null then
    update public.web_store_owner_notifications set status='review',updated_at=now() where id=n.id;
    return null;
  end if;
  markup:=jsonb_build_object('inline_keyboard',jsonb_build_array(
    jsonb_build_array(jsonb_build_object('text','✅ Tiếp nhận','callback_data','admin:service:'||order_value::text||':accepted'),
      jsonb_build_object('text','🛠 Đang xử lý','callback_data','admin:service:'||order_value::text||':processing')),
    jsonb_build_array(jsonb_build_object('text','💬 Yêu cầu bổ sung','callback_data','admin:service:'||order_value::text||':awaiting_customer'),
      jsonb_build_object('text','✅ Hoàn thành','callback_data','admin:service:'||order_value::text||':completed')),
    jsonb_build_array(jsonb_build_object('text','⛔ Từ chối','callback_data','admin:service:'||order_value::text||':rejected'))
  ));
  return jsonb_build_object('id',n.id,'order_id',order_value,'chat_id',p_owner_chat_id,'text',message,'reply_markup',markup);
end;
$$;

create function public.enqueue_fulfillment_review_notification()
returns trigger language plpgsql security definer set search_path='' as $$
begin
  if new.status in ('needs_review','dead_letter') and old.status is distinct from new.status then
    insert into public.web_store_owner_notifications(order_id,kind)
      values(new.order_id,'fulfillment_review') on conflict(order_id,kind) do nothing;
  end if;
  return new;
end;
$$;
create trigger web_store_fulfillment_review_notification
  after update of status on public.web_store_customer_delivery_outbox
  for each row execute function public.enqueue_fulfillment_review_notification();

create function public.enqueue_fulfillment_job_review_notification()
returns trigger language plpgsql security definer set search_path='' as $$
begin
  if new.state in ('reconciliation_required','dead_letter') and old.state is distinct from new.state then
    insert into public.web_store_owner_notifications(order_id,kind)
      values(new.order_id,'fulfillment_review') on conflict(order_id,kind) do nothing;
  end if;
  return new;
end;
$$;
create trigger web_store_fulfillment_job_review_notification
  after update of state on public.web_store_fulfillment_jobs
  for each row execute function public.enqueue_fulfillment_job_review_notification();

create function public.cancel_web_store_order(p_order_id uuid,p_access_token text)
returns jsonb language plpgsql security definer set search_path='' as $$
declare order_row public.web_store_orders%rowtype;changed integer;
begin
  if p_order_id is null or p_access_token is null or p_access_token !~ '^[A-Fa-f0-9]{64}$' then return jsonb_build_object('status','not_found');end if;
  select * into order_row from public.web_store_orders where id=p_order_id for update;
  if not found or order_row.access_token_hash<>encode(extensions.digest(p_access_token,'sha256'),'hex') then return jsonb_build_object('status','not_found');end if;
  if order_row.state<>'pending_payment' then return jsonb_build_object('status','not_cancellable');end if;
  update public.web_store_payment_intents set status='cancelled' where order_id=p_order_id and status='pending';
  update public.web_store_orders set state='cancelled',updated_at=now() where id=p_order_id and state='pending_payment';
  update public.web_store_products p set stock_reserved=greatest(0,p.stock_reserved-r.quantity),updated_at=now()
    from (select product_id,sum(quantity)::integer quantity from public.web_store_order_items
      where order_id=p_order_id group by product_id) r where p.id=r.product_id;
  get diagnostics changed=row_count;
  return jsonb_build_object('status',case when changed>0 then 'cancelled' else 'not_cancellable' end,'order_id',p_order_id);
end;
$$;

-- Serialize per-product reservations and allocate the nearest non-expired
-- batch first. Orders without encrypted units continue to use the legacy MOCK
-- inventory rows; they never mix the two allocators.
create function public.reserve_encrypted_local_inventory()
returns trigger language plpgsql security definer set search_path='' as $$
declare unit_row record;required_count integer;reserved_count integer:=0;
begin
  if not exists(select 1 from public.web_store_products where id=new.product_id and source_type='LOCAL_INVENTORY')
     or not exists(select 1 from public.web_store_inventory_units where product_id=new.product_id) then return new;end if;
  required_count:=new.quantity;
  for unit_row in select id from public.web_store_inventory_units
    where product_id=new.product_id and state='available' and (expires_at is null or expires_at>now())
    order by expires_at nulls last,created_at,id for update skip locked limit required_count loop
    update public.web_store_inventory_units set state='reserved',reservation_order_id=new.order_id,reserved_at=now()
      where id=unit_row.id and state='available';
    insert into public.web_store_inventory_movements(idempotency_key,product_id,unit_id,order_id,movement_type)
      values('inventory-reserve:'||new.order_id::text||':'||unit_row.id::text,new.product_id,unit_row.id,new.order_id,'reserved')
      on conflict(idempotency_key) do nothing;
    reserved_count:=reserved_count+1;
  end loop;
  if reserved_count<>required_count then raise exception using errcode='P0001',message='LOCAL_INVENTORY_UNAVAILABLE';end if;
  return new;
end;
$$;
create trigger web_store_reserve_encrypted_inventory
  after insert on public.web_store_order_items for each row execute function public.reserve_encrypted_local_inventory();

create function public.release_encrypted_local_inventory_on_expiry()
returns trigger language plpgsql security definer set search_path='' as $$
declare unit_row record;
begin
  if new.state in ('expired','cancelled') and old.state='pending_payment' then
    for unit_row in update public.web_store_inventory_units set
      state=case when expires_at is not null and expires_at<=now() then 'expired' else 'available' end,
      reservation_order_id=null,reserved_at=null
      where reservation_order_id=new.id and state='reserved'
      returning id,product_id,batch_id,state loop
      insert into public.web_store_inventory_movements(idempotency_key,product_id,unit_id,batch_id,order_id,movement_type)
        values('inventory-release:'||new.id::text||':'||unit_row.id::text,unit_row.product_id,unit_row.id,
          unit_row.batch_id,new.id,case when unit_row.state='expired' then 'expired' else 'released' end)
        on conflict(idempotency_key) do nothing;
      if unit_row.state='expired' then
        update public.web_store_products set stock_on_hand=greatest(0,stock_on_hand-1) where id=unit_row.product_id;
      end if;
    end loop;
  end if;
  return new;
end;
$$;
create trigger web_store_release_encrypted_inventory_on_expiry
  after update of state on public.web_store_orders for each row execute function public.release_encrypted_local_inventory_on_expiry();

revoke all on function public.admin_preview_local_inventory_import(uuid,jsonb),
  public.admin_import_inventory_batch(uuid,bigint,uuid,bigint,timestamptz,jsonb),
  public.admin_list_inventory_batches(),public.admin_list_inventory_units(),public.admin_list_inventory_movements(),
  public.admin_list_fulfillment_jobs(),public.admin_quarantine_inventory_unit(uuid,bigint,uuid,boolean),
  public.admin_record_supplier_sync(bigint,text,text,integer,integer,integer,integer,text),
  public.admin_list_supplier_sync_runs(),public.admin_sync_supplier_catalog(uuid,bigint,jsonb),
  public.expire_local_inventory(),public.record_mock_manual_service_cost(),public.reserve_encrypted_local_inventory(),
  public.release_encrypted_local_inventory_on_expiry(),public.process_web_store_fulfillment(),
  public.claim_web_store_customer_delivery(),public.finish_web_store_customer_delivery(uuid,boolean),
  public.finish_web_store_customer_delivery_v2(uuid,text,text,integer),
  public.cancel_web_store_order(uuid,text),public.claim_web_store_owner_notification(bigint),
  public.enqueue_fulfillment_review_notification(),public.enqueue_fulfillment_job_review_notification()
  from public,anon,authenticated,service_role;
grant execute on function public.admin_preview_local_inventory_import(uuid,jsonb),
  public.admin_import_inventory_batch(uuid,bigint,uuid,bigint,timestamptz,jsonb),
  public.admin_list_inventory_batches(),public.admin_list_inventory_units(),public.admin_list_inventory_movements(),
  public.admin_list_fulfillment_jobs(),public.admin_quarantine_inventory_unit(uuid,bigint,uuid,boolean),
  public.admin_record_supplier_sync(bigint,text,text,integer,integer,integer,integer,text),
  public.admin_list_supplier_sync_runs(),public.admin_sync_supplier_catalog(uuid,bigint,jsonb),
  public.expire_local_inventory(),public.process_web_store_fulfillment(),
  public.claim_web_store_customer_delivery(),public.finish_web_store_customer_delivery(uuid,boolean),
  public.finish_web_store_customer_delivery_v2(uuid,text,text,integer),
  public.cancel_web_store_order(uuid,text),public.claim_web_store_owner_notification(bigint) to service_role;

commit;
