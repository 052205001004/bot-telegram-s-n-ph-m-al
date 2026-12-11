begin;

-- Owner-only Admin API uses narrowly scoped SECURITY DEFINER RPCs. Browser
-- roles and service_role table access remain revoked.
create table public.web_store_categories (
  category_key text primary key check (category_key ~ '^[a-z0-9][a-z0-9_-]{0,59}$'),
  title_vi text not null check (length(title_vi) between 1 and 120),
  title_en text not null check (length(title_en) between 1 and 120),
  sort_order integer not null default 0 check (sort_order between -100000 and 100000),
  active boolean not null default true,
  updated_at timestamptz not null default now()
);
insert into public.web_store_categories(category_key,title_vi,title_en)
select distinct category_key, category_key, category_key
from public.web_store_products where category_key is not null
on conflict do nothing;
alter table public.web_store_categories enable row level security;
revoke all on public.web_store_categories from public, anon, authenticated, service_role;

alter table public.web_store_products
  add column markup_percent numeric(5,2) not null default 13.00
    check (markup_percent between 0 and 500);
alter table public.web_store_product_audit
  drop constraint web_store_product_audit_action_check,
  add constraint web_store_product_audit_action_check
    check (action in ('create','state_change','admin_create','admin_update','admin_state'));

create table public.web_store_admin_mutations (
  request_key uuid primary key,
  actor_telegram_id bigint not null check (actor_telegram_id > 0),
  request_hash text not null check (request_hash ~ '^[a-f0-9]{64}$'),
  result jsonb not null,
  created_at timestamptz not null default now()
);
alter table public.web_store_admin_mutations enable row level security;
revoke all on public.web_store_admin_mutations from public, anon, authenticated, service_role;

create function public.admin_dashboard_snapshot()
returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'products', (select count(*) from public.web_store_products),
    'published_products', (select count(*) from public.web_store_products where active),
    'categories', (select count(*) from public.web_store_categories where active),
    'orders', (select count(*) from public.web_store_orders),
    'orders_needing_review', (select count(*) from public.web_store_orders where state in ('review','waiting_owner','owner_processing','awaiting_customer')),
    'gross_revenue_vnd', coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='customer_payment'),0),
    'supplier_cost_vnd', coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='mock_supplier_cost'),0),
    'refunds_vnd', coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='refund'),0),
    'compensation_vnd', coalesce((select sum(amount_vnd) from public.web_store_financial_ledger where entry_type='compensation'),0),
    'checkout_enabled', false,
    'supplier_mode', 'MOCK'
  );
$$;

create function public.admin_list_hybrid_products()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',p.id,'sku',p.sku,'title',p.title,'title_en',p.title_en,
    'description',p.description,'description_en',p.description_en,
    'price_vnd',p.price_vnd,'cost_vnd',p.cost_vnd,'markup_percent',p.markup_percent,
    'stock_on_hand',p.stock_on_hand,'stock_reserved',p.stock_reserved,
    'source_type',p.source_type,'source_product_key',p.source_product_key,'category_key',p.category_key,'image_url',p.image_url,
    'processing_window',p.processing_window,'duration_label',p.duration_label,
    'warranty_policy',p.warranty_policy,'quantity_limit',p.quantity_limit,
    'show_website',p.show_website,'show_telegram',p.show_telegram,'sort_order',p.sort_order,
    'featured',p.featured,'publication_state',p.publication_state,'updated_at',p.updated_at
  ) order by p.sort_order,p.sku),'[]'::jsonb)
  from (select * from public.web_store_products order by sort_order,sku limit 500) p;
$$;

create function public.admin_list_categories()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object('category_key',category_key,'title_vi',title_vi,
    'title_en',title_en,'sort_order',sort_order,'active',active) order by sort_order,category_key),'[]'::jsonb)
  from (select * from public.web_store_categories order by sort_order,category_key limit 200) c;
$$;

create function public.admin_list_orders()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',o.id,'state',o.state,'sales_channel',o.sales_channel,'locale',o.locale,
    'amount_vnd',o.amount_vnd,'created_at',o.created_at,'paid_at',o.paid_at,'fulfilled_at',o.fulfilled_at,
    'items',(select coalesce(jsonb_agg(jsonb_build_object('sku',i.sku_snapshot,'title',i.title_snapshot,
       'quantity',i.quantity,'unit_price_vnd',i.unit_price_vnd,'unit_cost_vnd',i.unit_cost_vnd)),'[]'::jsonb)
       from public.web_store_order_items i where i.order_id=o.id)
  ) order by o.created_at desc),'[]'::jsonb)
  from (select * from public.web_store_orders order by created_at desc limit 100) o;
$$;

create function public.admin_save_category(p_actor_telegram_id bigint,p_category jsonb)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare k text; vi text; en text; s integer; is_active boolean;
begin
  if p_actor_telegram_id is null or p_actor_telegram_id<=0 or jsonb_typeof(p_category)<>'object' then
    return jsonb_build_object('status','invalid_request'); end if;
  k:=p_category->>'category_key'; vi:=p_category->>'title_vi'; en:=p_category->>'title_en';
  if k is null or k !~ '^[a-z0-9][a-z0-9_-]{0,59}$' or vi is null or length(vi) not between 1 and 120
     or en is null or length(en) not between 1 and 120 then return jsonb_build_object('status','invalid_request'); end if;
  begin s:=coalesce((p_category->>'sort_order')::integer,0); exception when others then return jsonb_build_object('status','invalid_request'); end;
  if s not between -100000 and 100000 then return jsonb_build_object('status','invalid_request'); end if;
  is_active:=coalesce((p_category->>'active')::boolean,true);
  insert into public.web_store_categories(category_key,title_vi,title_en,sort_order,active,updated_at)
    values(k,vi,en,s,is_active,now()) on conflict(category_key) do update
    set title_vi=excluded.title_vi,title_en=excluded.title_en,sort_order=excluded.sort_order,
        active=excluded.active,updated_at=now();
  return jsonb_build_object('status','saved','category_key',k);
end;
$$;

create function public.admin_save_product(p_request_key uuid,p_actor_telegram_id bigint,p_product jsonb)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  product_id uuid; sku_value text; title_value text; title_en_value text; source_value text;
  key_value text; category_value text; price_value bigint; cost_value bigint; markup_value numeric;
  computed_price bigint; state_value text; inserted boolean; old_hash text; old_result jsonb;
  result_value jsonb; p jsonb; image_value text; qty_limit integer; sort_value integer;
  active_web boolean; active_tg boolean; featured_value boolean;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0
     or jsonb_typeof(p_product)<>'object' then return jsonb_build_object('status','invalid_request'); end if;
  p:=p_product;
  if exists(select 1 from jsonb_object_keys(p) as keys(key) where key not in
    ('id','sku','title','title_en','description','description_en','price_vnd','cost_vnd','markup_percent',
     'source_type','source_product_key','category_key','image_url','processing_window','duration_label',
     'warranty_policy','quantity_limit','show_website','show_telegram','sort_order','featured')) then
    return jsonb_build_object('status','invalid_request'); end if;
  perform pg_advisory_xact_lock(hashtextextended(p_request_key::text,0));
  old_hash:=encode(extensions.digest(p::text,'sha256'),'hex');
  select request_hash,result into old_hash,old_result from public.web_store_admin_mutations where request_key=p_request_key for update;
  if found then
    if old_hash<>encode(extensions.digest(p::text,'sha256'),'hex') then return jsonb_build_object('status','idempotency_conflict'); end if;
    return old_result || jsonb_build_object('status','replayed');
  end if;
  product_id:=nullif(p->>'id','')::uuid;
  sku_value:=upper(p->>'sku'); title_value:=p->>'title'; title_en_value:=coalesce(p->>'title_en','');
  source_value:=coalesce(p->>'source_type','LOCAL_INVENTORY'); key_value:=nullif(p->>'source_product_key','');
  category_value:=nullif(p->>'category_key',''); image_value:=nullif(p->>'image_url','');
  if sku_value is null or sku_value !~ '^[A-Z0-9][A-Z0-9._-]{1,79}$'
     or title_value is null or length(title_value) not between 1 and 180 or length(title_en_value)>180
     or source_value not in ('SUPPLIER_API','MANUAL_SERVICE','LOCAL_INVENTORY') then
    return jsonb_build_object('status','invalid_request'); end if;
  if category_value is not null and not exists(select 1 from public.web_store_categories where category_key=category_value and active) then
    return jsonb_build_object('status','invalid_request'); end if;
  if image_value is not null and (image_value !~ '^https://' or length(image_value)>2048) then return jsonb_build_object('status','invalid_request'); end if;
  begin
    cost_value:=coalesce((p->>'cost_vnd')::bigint,0);
    markup_value:=coalesce((p->>'markup_percent')::numeric,13.00);
    price_value:=coalesce((p->>'price_vnd')::bigint,0);
    qty_limit:=coalesce((p->>'quantity_limit')::integer,20);
    sort_value:=coalesce((p->>'sort_order')::integer,0);
    active_web:=coalesce((p->>'show_website')::boolean,true);
    active_tg:=coalesce((p->>'show_telegram')::boolean,true);
    featured_value:=coalesce((p->>'featured')::boolean,false);
  exception when others then return jsonb_build_object('status','invalid_request'); end;
  if cost_value<0 or markup_value not between 0 and 500 or qty_limit not between 1 and 20
     or sort_value not between -100000 and 100000 then return jsonb_build_object('status','invalid_request'); end if;
  if source_value='SUPPLIER_API' then
    if key_value is null or key_value !~ '^[A-Za-z0-9._:-]{1,120}$' then return jsonb_build_object('status','supplier_unverified'); end if;
    computed_price:=ceil(cost_value*(1+markup_value/100))::bigint;
    if computed_price<1 then return jsonb_build_object('status','invalid_request'); end if;
    price_value:=computed_price;
  elsif price_value<1 then return jsonb_build_object('status','invalid_request'); end if;
  if product_id is null then
    insert into public.web_store_products(sku,title,title_en,description,description_en,price_vnd,cost_vnd,
      stock_on_hand,stock_reserved,active,source_mode,source_type,source_product_key,category_key,image_url,
      processing_window,duration_label,warranty_policy,quantity_limit,show_website,show_telegram,sort_order,
      featured,publication_state,markup_percent)
    values(sku_value,title_value,title_en_value,coalesce(p->>'description',''),coalesce(p->>'description_en',''),price_value,cost_value,
      0,0,false,'MOCK',source_value,key_value,category_value,image_value,coalesce(p->>'processing_window',''),
      coalesce(p->>'duration_label',''),coalesce(p->>'warranty_policy',''),qty_limit,active_web,active_tg,sort_value,
      featured_value,'draft',markup_value) returning id into product_id;
    insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type)
      values(product_id,p_actor_telegram_id,'admin_create',source_value);
    result_value:=jsonb_build_object('status','created','id',product_id,'sku',sku_value,'publication_state','draft');
  else
    if not exists(select 1 from public.web_store_products where id=product_id) then return jsonb_build_object('status','not_found'); end if;
    if exists(select 1 from public.web_store_products where id=product_id and source_type<>source_value) then return jsonb_build_object('status','invalid_request'); end if;
    update public.web_store_products set sku=sku_value,title=title_value,title_en=title_en_value,
      description=coalesce(p->>'description',''),description_en=coalesce(p->>'description_en',''),price_vnd=price_value,
      cost_vnd=cost_value,markup_percent=markup_value,source_product_key=key_value,category_key=category_value,
      image_url=image_value,processing_window=coalesce(p->>'processing_window',''),duration_label=coalesce(p->>'duration_label',''),
      warranty_policy=coalesce(p->>'warranty_policy',''),quantity_limit=qty_limit,show_website=active_web,
      show_telegram=active_tg,sort_order=sort_value,featured=featured_value,updated_at=now()
      where id=product_id;
    insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type)
      values(product_id,p_actor_telegram_id,'admin_update',source_value);
    result_value:=jsonb_build_object('status','updated','id',product_id,'sku',sku_value);
  end if;
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,encode(extensions.digest(p::text,'sha256'),'hex'),result_value);
  return result_value;
exception when unique_violation then
  return jsonb_build_object('status','invalid_request');
end;
$$;

create function public.admin_set_product_state(p_request_key uuid,p_actor_telegram_id bigint,p_product_id uuid,p_state text)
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
  if p_state='published' and current_row.source_type='SUPPLIER_API' then return jsonb_build_object('status','supplier_unverified'); end if;
  if current_row.publication_state=p_state then result_value:=jsonb_build_object('status','unchanged','state',p_state);
  else
    update public.web_store_products set publication_state=p_state,updated_at=now() where id=p_product_id;
    insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type)
      values(p_product_id,p_actor_telegram_id,'admin_state',current_row.source_type);
    result_value:=jsonb_build_object('status','updated','state',p_state);
  end if;
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,hash_value,result_value);
  return result_value;
end;
$$;

revoke all on function public.admin_dashboard_snapshot(),public.admin_list_hybrid_products(),
  public.admin_list_categories(),public.admin_list_orders(),
  public.admin_save_category(bigint,jsonb),public.admin_save_product(uuid,bigint,jsonb),
  public.admin_set_product_state(uuid,bigint,uuid,text) from public,anon,authenticated;
grant execute on function public.admin_dashboard_snapshot(),public.admin_list_hybrid_products(),
  public.admin_list_categories(),public.admin_list_orders(),
  public.admin_save_category(bigint,jsonb),public.admin_save_product(uuid,bigint,jsonb),
  public.admin_set_product_state(uuid,bigint,uuid,text) to service_role;

commit;
