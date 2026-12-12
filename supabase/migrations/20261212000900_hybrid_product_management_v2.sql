begin;

-- Extend the one canonical product record. Selling costs stay behind the owner RPC.
alter table public.web_store_products
  add column direct_cost_vnd bigint not null default 0 check (direct_cost_vnd >= 0),
  add column promo_price_vnd bigint check (promo_price_vnd is null or promo_price_vnd > 0),
  add constraint web_store_products_promo_price_below_price
    check (promo_price_vnd is null or promo_price_vnd < price_vnd);
create or replace function public.admin_list_hybrid_products()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',p.id,'sku',p.sku,'title',p.title,'title_en',p.title_en,
    'description',p.description,'description_en',p.description_en,
    'price_vnd',p.price_vnd,'promo_price_vnd',p.promo_price_vnd,'cost_vnd',p.cost_vnd,
    'direct_cost_vnd',p.direct_cost_vnd,'markup_percent',p.markup_percent,
    'stock_on_hand',p.stock_on_hand,'stock_reserved',p.stock_reserved,
    'source_type',p.source_type,'source_product_key',p.source_product_key,'category_key',p.category_key,'image_url',p.image_url,
    'processing_window',p.processing_window,'duration_label',p.duration_label,
    'warranty_policy',p.warranty_policy,'quantity_limit',p.quantity_limit,
    'show_website',p.show_website,'show_telegram',p.show_telegram,'sort_order',p.sort_order,
    'featured',p.featured,'publication_state',p.publication_state,'updated_at',p.updated_at
  ) order by p.sort_order,p.sku),'[]'::jsonb)
  from (select * from public.web_store_products order by sort_order,sku limit 500) p;
$$;
create or replace function public.admin_save_product(p_request_key uuid,p_actor_telegram_id bigint,p_product jsonb)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  product_id uuid; sku_value text; title_value text; title_en_value text; source_value text;
  key_value text; category_value text; price_value bigint; cost_value bigint; direct_cost_value bigint; promo_value bigint; markup_value numeric;
  computed_price bigint; state_value text; inserted boolean; old_hash text; old_result jsonb;
  result_value jsonb; p jsonb; image_value text; qty_limit integer; sort_value integer;
  active_web boolean; active_tg boolean; featured_value boolean;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0
     or jsonb_typeof(p_product)<>'object' then return jsonb_build_object('status','invalid_request'); end if;
  p:=p_product;
  if exists(select 1 from jsonb_object_keys(p) as keys(key) where key not in
    ('id','sku','title','title_en','description','description_en','price_vnd','cost_vnd','direct_cost_vnd','promo_price_vnd','markup_percent',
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
    direct_cost_value:=coalesce((p->>'direct_cost_vnd')::bigint,0);
    promo_value:=nullif(p->>'promo_price_vnd','')::bigint;
    markup_value:=coalesce((p->>'markup_percent')::numeric,13.00);
    price_value:=coalesce((p->>'price_vnd')::bigint,0);
    qty_limit:=coalesce((p->>'quantity_limit')::integer,20);
    sort_value:=coalesce((p->>'sort_order')::integer,0);
    active_web:=coalesce((p->>'show_website')::boolean,true);
    active_tg:=coalesce((p->>'show_telegram')::boolean,true);
    featured_value:=coalesce((p->>'featured')::boolean,false);
  exception when others then return jsonb_build_object('status','invalid_request'); end;
  if cost_value<0 or direct_cost_value<0 or (promo_value is not null and promo_value<1) or markup_value not between 0 and 500 or qty_limit not between 1 and 20
     or sort_value not between -100000 and 100000 then return jsonb_build_object('status','invalid_request'); end if;
  if source_value='SUPPLIER_API' then
    if key_value is null or key_value !~ '^[A-Za-z0-9._:-]{1,120}$' then return jsonb_build_object('status','supplier_unverified'); end if;
    computed_price:=ceil(cost_value*(1+markup_value/100))::bigint;
    if computed_price<1 then return jsonb_build_object('status','invalid_request'); end if;
    price_value:=computed_price;
  elsif price_value<1 then return jsonb_build_object('status','invalid_request'); end if;
  if promo_value is not null and promo_value>=price_value then return jsonb_build_object('status','invalid_request'); end if;
  if product_id is null then
    insert into public.web_store_products(sku,title,title_en,description,description_en,price_vnd,cost_vnd,direct_cost_vnd,promo_price_vnd,
      stock_on_hand,stock_reserved,active,source_mode,source_type,source_product_key,category_key,image_url,
      processing_window,duration_label,warranty_policy,quantity_limit,show_website,show_telegram,sort_order,
      featured,publication_state,markup_percent)
    values(sku_value,title_value,title_en_value,coalesce(p->>'description',''),coalesce(p->>'description_en',''),price_value,cost_value,direct_cost_value,promo_value,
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
      cost_vnd=cost_value,direct_cost_vnd=direct_cost_value,promo_price_vnd=promo_value,markup_percent=markup_value,source_product_key=key_value,category_key=category_value,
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
-- The public Worker may read the optional sale price, never supplier/direct cost.
grant select (promo_price_vnd) on public.web_store_products to service_role;

commit;
