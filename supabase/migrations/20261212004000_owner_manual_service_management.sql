begin;

-- Owner-run services stay in the canonical product/order system. Capacity is
-- the number of concurrently active jobs (accepted/processing/awaiting customer),
-- not a supplier stock count.
alter table public.web_store_products
  add column manual_concurrency_limit integer not null default 5
    check (manual_concurrency_limit between 1 and 50);
-- Service capacity is tracked by active jobs. This non-consumable stock figure
-- only keeps legacy order-creation validators from treating services as zero stock.
update public.web_store_products set stock_on_hand=500
  where source_type='MANUAL_SERVICE' and stock_on_hand=0 and stock_reserved=0;
create function public.preserve_manual_service_catalog_stock()
returns trigger language plpgsql set search_path = '' as $$
begin
  if old.source_type='MANUAL_SERVICE' then new.stock_on_hand:=old.stock_on_hand; end if;
  return new;
end;
$$;
create trigger web_store_manual_service_catalog_stock
before update of stock_on_hand on public.web_store_products
for each row execute function public.preserve_manual_service_catalog_stock();
revoke all on function public.preserve_manual_service_catalog_stock() from public,anon,authenticated;

alter table public.web_store_manual_service_jobs
  drop constraint if exists web_store_manual_service_jobs_state_check,
  add constraint web_store_manual_service_jobs_state_check check (state in (
    'waiting_owner','accepted','processing','owner_processing','awaiting_customer',
    'completed','rejected','review','refund_requested','refund_approved','refund_declined'
  ));
alter table public.web_store_manual_service_jobs
  add column resolution_state text,
  add column resolved_at timestamptz,
  add column refund_resume_state text check (refund_resume_state is null or refund_resume_state in
    ('accepted','processing','owner_processing','awaiting_customer','completed','rejected','review'));

create table public.web_store_manual_service_audit (
  id bigint generated always as identity primary key,
  order_id uuid not null references public.web_store_manual_service_jobs(order_id),
  actor_telegram_id bigint not null check (actor_telegram_id > 0),
  prior_state text not null,
  next_state text not null,
  owner_note text not null default '' check (length(owner_note) <= 400),
  created_at timestamptz not null default now()
);
alter table public.web_store_manual_service_audit enable row level security;
revoke all on public.web_store_manual_service_audit from public,anon,authenticated,service_role;

create table public.web_store_customer_service_notifications (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.web_store_orders(id),
  mutation_key uuid not null unique,
  state text not null,
  status text not null default 'queued' check (status in ('queued','sending','sent','review')),
  attempts integer not null default 0 check (attempts between 0 and 1),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  sent_at timestamptz
);
create index web_store_customer_service_notifications_queue
  on public.web_store_customer_service_notifications(created_at,id) where status='queued';
alter table public.web_store_customer_service_notifications enable row level security;
revoke all on public.web_store_customer_service_notifications from public,anon,authenticated,service_role;

create function public.enqueue_initial_manual_service_customer_notice()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  insert into public.web_store_customer_service_notifications(order_id,mutation_key,state)
    select new.order_id,gen_random_uuid(),'waiting_owner'
    from public.web_store_orders o where o.id=new.order_id and o.channel='TELEGRAM' and o.telegram_chat_id is not null;
  return new;
end;
$$;
create trigger web_store_manual_service_customer_notice
after insert on public.web_store_manual_service_jobs
for each row execute function public.enqueue_initial_manual_service_customer_notice();
revoke all on function public.enqueue_initial_manual_service_customer_notice() from public,anon,authenticated;

create or replace function public.claim_web_store_owner_notification(p_owner_chat_id bigint)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare n public.web_store_owner_notifications%rowtype; message text; order_value uuid; markup jsonb;
begin
  if p_owner_chat_id is null or p_owner_chat_id <= 0 then return null; end if;
  select * into n from public.web_store_owner_notifications where status='queued'
    order by created_at for update skip locked limit 1;
  if not found then return null; end if;
  update public.web_store_owner_notifications set status='sending',attempts=1,updated_at=now() where id=n.id;
  select o.id,
    'Dịch vụ owner cần tiếp nhận' || E'\nMã đơn: ' || o.id::text || E'\nDịch vụ: ' || p.title
      || E'\nSố tiền: ' || o.amount_vnd::text || ' VND'
      || E'\nYêu cầu khách: ' || coalesce(array_to_string(array(select jsonb_array_elements_text(p.customer_fields)), ', '),'không yêu cầu thêm')
      || E'\nKhông yêu cầu mật khẩu, OTP, cookie hoặc token.'
  into order_value,message
  from public.web_store_orders o join public.web_store_order_items i on i.order_id=o.id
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
    'warranty_policy',p.warranty_policy,'quantity_limit',p.quantity_limit,'customer_fields',p.customer_fields,
    'manual_concurrency_limit',p.manual_concurrency_limit,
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
  computed_price bigint; old_hash text; old_result jsonb; result_value jsonb; p jsonb; image_value text;
  qty_limit integer; sort_value integer; concurrency_value integer; fields_value jsonb;
  active_web boolean; active_tg boolean; featured_value boolean;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0
     or jsonb_typeof(p_product)<>'object' then return jsonb_build_object('status','invalid_request'); end if;
  p:=p_product;
  if exists(select 1 from jsonb_object_keys(p) as keys(key) where key not in
    ('id','sku','title','title_en','description','description_en','price_vnd','cost_vnd','direct_cost_vnd','promo_price_vnd','markup_percent',
     'source_type','source_product_key','category_key','image_url','processing_window','duration_label',
     'warranty_policy','quantity_limit','customer_fields','manual_concurrency_limit','show_website','show_telegram','sort_order','featured')) then
    return jsonb_build_object('status','invalid_request'); end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_request_key::text,0));
  select request_hash,result into old_hash,old_result from public.web_store_admin_mutations where request_key=p_request_key for update;
  if found then
    if old_hash<>encode(extensions.digest(p::text,'sha256'),'hex') then return jsonb_build_object('status','idempotency_conflict'); end if;
    return old_result || jsonb_build_object('status','replayed');
  end if;
  begin product_id:=nullif(p->>'id','')::uuid;
  exception when others then return jsonb_build_object('status','invalid_request'); end;
  sku_value:=upper(p->>'sku'); title_value:=p->>'title'; title_en_value:=coalesce(p->>'title_en','');
  source_value:=coalesce(p->>'source_type','LOCAL_INVENTORY'); key_value:=nullif(p->>'source_product_key','');
  category_value:=nullif(p->>'category_key',''); image_value:=nullif(p->>'image_url','');
  if sku_value is null or sku_value !~ '^[A-Z0-9][A-Z0-9._-]{1,79}$'
     or title_value is null or length(title_value) not between 1 and 180 or length(title_en_value)>180
     or source_value not in ('SUPPLIER_API','MANUAL_SERVICE','LOCAL_INVENTORY') then return jsonb_build_object('status','invalid_request'); end if;
  if category_value is not null and not exists(select 1 from public.web_store_categories where category_key=category_value and active) then return jsonb_build_object('status','invalid_request'); end if;
  if image_value is not null and (image_value !~ '^https://' or length(image_value)>2048) then return jsonb_build_object('status','invalid_request'); end if;
  begin
    cost_value:=coalesce((p->>'cost_vnd')::bigint,0); direct_cost_value:=coalesce((p->>'direct_cost_vnd')::bigint,0);
    promo_value:=nullif(p->>'promo_price_vnd','')::bigint; markup_value:=coalesce((p->>'markup_percent')::numeric,13.00);
    price_value:=coalesce((p->>'price_vnd')::bigint,0); qty_limit:=coalesce((p->>'quantity_limit')::integer,20);
    sort_value:=coalesce((p->>'sort_order')::integer,0); concurrency_value:=coalesce((p->>'manual_concurrency_limit')::integer,5);
    active_web:=coalesce((p->>'show_website')::boolean,true); active_tg:=coalesce((p->>'show_telegram')::boolean,true);
    featured_value:=coalesce((p->>'featured')::boolean,false); fields_value:=coalesce(p->'customer_fields','[]'::jsonb);
  exception when others then return jsonb_build_object('status','invalid_request'); end;
  if cost_value<0 or direct_cost_value<0 or (promo_value is not null and promo_value<1)
     or markup_value not between 0 and 500 or qty_limit not between 1 and 20
     or sort_value not between -100000 and 100000 or concurrency_value not between 1 and 50
     or jsonb_typeof(fields_value)<>'array' or jsonb_array_length(fields_value)>3
     or exists(select 1 from jsonb_array_elements_text(fields_value) f(value) where f.value not in ('email','display_name','order_note'))
     or (source_value<>'MANUAL_SERVICE' and fields_value<>'[]'::jsonb) then return jsonb_build_object('status','invalid_request'); end if;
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
      processing_window,duration_label,warranty_policy,quantity_limit,customer_fields,manual_concurrency_limit,
      show_website,show_telegram,sort_order,featured,publication_state,markup_percent)
    values(sku_value,title_value,title_en_value,coalesce(p->>'description',''),coalesce(p->>'description_en',''),price_value,cost_value,direct_cost_value,promo_value,
      case when source_value='MANUAL_SERVICE' then 500 else 0 end,0,false,'MOCK',source_value,key_value,category_value,image_value,coalesce(p->>'processing_window',''),
      coalesce(p->>'duration_label',''),coalesce(p->>'warranty_policy',''),qty_limit,fields_value,concurrency_value,
      active_web,active_tg,sort_value,featured_value,'draft',markup_value) returning id into product_id;
    insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type) values(product_id,p_actor_telegram_id,'admin_create',source_value);
    result_value:=jsonb_build_object('status','created','id',product_id,'sku',sku_value,'publication_state','draft');
  else
    if not exists(select 1 from public.web_store_products where id=product_id) or exists(select 1 from public.web_store_products where id=product_id and source_type<>source_value) then return jsonb_build_object('status','invalid_request'); end if;
    update public.web_store_products set sku=sku_value,title=title_value,title_en=title_en_value,
      description=coalesce(p->>'description',''),description_en=coalesce(p->>'description_en',''),price_vnd=price_value,
      cost_vnd=cost_value,direct_cost_vnd=direct_cost_value,promo_price_vnd=promo_value,markup_percent=markup_value,source_product_key=key_value,
      category_key=category_value,image_url=image_value,processing_window=coalesce(p->>'processing_window',''),duration_label=coalesce(p->>'duration_label',''),
      warranty_policy=coalesce(p->>'warranty_policy',''),quantity_limit=qty_limit,customer_fields=fields_value,manual_concurrency_limit=concurrency_value,
      show_website=active_web,show_telegram=active_tg,sort_order=sort_value,featured=featured_value,updated_at=now() where id=product_id;
    insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type) values(product_id,p_actor_telegram_id,'admin_update',source_value);
    result_value:=jsonb_build_object('status','updated','id',product_id,'sku',sku_value);
  end if;
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,encode(extensions.digest(p::text,'sha256'),'hex'),result_value);
  return result_value;
exception when unique_violation then return jsonb_build_object('status','invalid_request');
end;
$$;

create or replace function public.admin_list_manual_service_jobs()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'order_id',j.order_id,'state',j.state,'order_state',o.state,'sales_channel',o.sales_channel,
    'resolution_state',j.resolution_state,
    'amount_vnd',o.amount_vnd,'created_at',j.created_at,'updated_at',j.updated_at,
    'items',(select coalesce(jsonb_agg(jsonb_build_object(
      'product_id',p.id,'sku',i.sku_snapshot,'title',i.title_snapshot,'quantity',i.quantity,
      'concurrency_limit',p.manual_concurrency_limit,
      'active_count',(select count(*) from public.web_store_manual_service_jobs aj
        join public.web_store_order_items ai on ai.order_id=aj.order_id
        where ai.product_id=p.id and aj.state in ('accepted','processing','awaiting_customer','owner_processing')),
      'required_customer_fields',p.customer_fields
    ) order by i.sku_snapshot),'[]'::jsonb)
      from public.web_store_order_items i join public.web_store_products p on p.id=i.product_id
      where i.order_id=j.order_id)
  ) order by j.created_at desc),'[]'::jsonb)
  from (select order_id,state,resolution_state,created_at,updated_at from public.web_store_manual_service_jobs order by created_at desc limit 100) j
  join public.web_store_orders o on o.id=j.order_id;
$$;

create or replace function public.admin_set_manual_service_state_v2(
  p_request_key uuid,p_actor_telegram_id bigint,p_order_id uuid,p_state text,p_note text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  job public.web_store_manual_service_jobs%rowtype; order_row public.web_store_orders%rowtype;
  manual_product_id uuid; capacity_limit integer; active_count integer; target_order_state text;
  fulfillment_state_value text; target_job_state text; clean_note text:=left(btrim(coalesce(p_note,'')),400);
  computed_hash text; old_hash text; old_result jsonb; result_value jsonb;
begin
  if p_request_key is null or p_actor_telegram_id is null or p_actor_telegram_id<=0 or p_order_id is null
     or p_state is null or p_state not in ('accepted','processing','awaiting_customer','completed','rejected','review','refund_requested','refund_approved','refund_declined')
     or length(coalesce(p_note,''))>400
     or (p_state in ('awaiting_customer','rejected','refund_requested','refund_approved','refund_declined') and clean_note='')
     or clean_note ~* '(password|passcode|one.time|otp|2fa|cookie|session|token|mật khẩu|mã xác thực|phiên đăng nhập)' then
    return jsonb_build_object('status','invalid_request');
  end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_request_key::text,0));
  computed_hash:=encode(extensions.digest(jsonb_build_object('order_id',p_order_id,'state',p_state,'note',clean_note)::text,'sha256'),'hex');
  select m.request_hash,m.result into old_hash,old_result from public.web_store_admin_mutations m where m.request_key=p_request_key for update;
  if found then
    if old_hash<>computed_hash then return jsonb_build_object('status','idempotency_conflict'); end if;
    return old_result || jsonb_build_object('status','replayed');
  end if;
  select * into job from public.web_store_manual_service_jobs where order_id=p_order_id for update;
  if not found then return jsonb_build_object('status','not_found'); end if;
  select * into order_row from public.web_store_orders where id=p_order_id for update;
  if not found then return jsonb_build_object('status','invalid_transition'); end if;
  select i.product_id,p.manual_concurrency_limit into manual_product_id,capacity_limit
    from public.web_store_order_items i join public.web_store_products p on p.id=i.product_id
    where i.order_id=p_order_id and p.source_type='MANUAL_SERVICE' order by i.product_id limit 1;
  if manual_product_id is null then return jsonb_build_object('status','not_found'); end if;

  if job.state='waiting_owner' and p_state not in ('accepted','rejected','review')
     or job.state in ('accepted','owner_processing') and p_state not in ('processing','awaiting_customer','completed','rejected','review','refund_requested')
     or job.state='processing' and p_state not in ('awaiting_customer','completed','rejected','review','refund_requested')
     or job.state='awaiting_customer' and p_state not in ('processing','rejected','review','refund_requested')
     or job.state='review' and p_state not in ('processing','rejected','refund_requested')
     or job.state in ('completed','rejected') and p_state<>'refund_requested'
     or job.state='refund_requested' and p_state not in ('refund_approved','refund_declined')
     or job.state in ('refund_approved','refund_declined') then
    return jsonb_build_object('status','invalid_transition');
  end if;

  if p_state='accepted' then
    perform 1 from public.web_store_products where id=manual_product_id for update;
    select count(*) into active_count from public.web_store_manual_service_jobs aj
      join public.web_store_order_items ai on ai.order_id=aj.order_id
      where ai.product_id=manual_product_id and aj.order_id<>p_order_id
        and aj.state in ('accepted','processing','awaiting_customer','owner_processing');
    if active_count>=capacity_limit then return jsonb_build_object('status','capacity_full','capacity_limit',capacity_limit); end if;
  end if;
  target_job_state:=case when p_state='refund_declined' then coalesce(job.refund_resume_state,'processing') else p_state end;
  target_order_state:=case
    when target_job_state in ('accepted','processing','owner_processing') then 'owner_processing'
    when target_job_state='awaiting_customer' then 'awaiting_customer'
    when target_job_state='completed' then 'manual_completed'
    when target_job_state='rejected' then 'manual_rejected'
    when p_state in ('review','refund_requested','refund_approved') then 'review'
    else 'waiting_owner' end;
  fulfillment_state_value:=case when target_job_state='completed' then 'manual_completed'
    when target_job_state='rejected' then 'manual_rejected' when target_order_state='review' then 'review' else 'waiting_owner' end;
  update public.web_store_manual_service_jobs set state=target_job_state,owner_note=clean_note,updated_at=now(),
    completed_at=case when target_job_state='completed' then coalesce(completed_at,now()) else null end,
    resolution_state=case when p_state in ('refund_approved','refund_declined') then p_state else resolution_state end,
    resolved_at=case when p_state in ('refund_approved','refund_declined') then now() else resolved_at end,
    refund_resume_state=case when p_state='refund_requested' then job.state when p_state in ('refund_approved','refund_declined') then null else refund_resume_state end
    where order_id=p_order_id;
  update public.web_store_orders set state=target_order_state,updated_at=now(),
    fulfilled_at=case when p_state='completed' then now() else fulfilled_at end where id=p_order_id;
  update public.web_store_fulfillment_jobs set state=fulfillment_state_value,updated_at=now()
    where order_id=p_order_id and mode='MOCK';
  insert into public.web_store_manual_service_audit(order_id,actor_telegram_id,prior_state,next_state,owner_note)
    values(p_order_id,p_actor_telegram_id,job.state,p_state,clean_note);
  if order_row.channel='TELEGRAM' and order_row.telegram_chat_id is not null then
    insert into public.web_store_customer_service_notifications(order_id,mutation_key,state)
      values(p_order_id,p_request_key,p_state) on conflict(mutation_key) do nothing;
  end if;
  result_value:=jsonb_build_object('status','updated','order_id',p_order_id,'state',p_state,
    'order_state',target_order_state,'customer_notice_queued',order_row.channel='TELEGRAM');
  insert into public.web_store_admin_mutations(request_key,actor_telegram_id,request_hash,result)
    values(p_request_key,p_actor_telegram_id,computed_hash,result_value);
  return result_value;
end;
$$;

create function public.claim_web_store_customer_service_notification()
returns jsonb language plpgsql security definer set search_path = '' as $$
declare n public.web_store_customer_service_notifications%rowtype; o public.web_store_orders%rowtype; locale_value text; message_value text;
begin
  select * into n from public.web_store_customer_service_notifications where status='queued'
    order by created_at,id for update skip locked limit 1;
  if not found then return null; end if;
  select * into o from public.web_store_orders where id=n.order_id;
  if not found or o.telegram_chat_id is null then
    update public.web_store_customer_service_notifications set status='review',attempts=1,updated_at=now() where id=n.id;
    return null;
  end if;
  select coalesce(cp.locale,'vi') into locale_value from public.telegram_customer_profiles cp where cp.chat_id=o.telegram_chat_id;
  locale_value:=coalesce(locale_value,'vi');
  update public.web_store_customer_service_notifications set status='sending',attempts=1,updated_at=now() where id=n.id;
  message_value:=case locale_value when 'en' then
    'Order '||left(o.id::text,8)||': your owner-run service is now '||case n.state when 'waiting_owner' then 'waiting for owner' when 'awaiting_customer' then 'waiting for your reply' when 'manual_completed' then 'completed' when 'manual_rejected' then 'declined' when 'refund_approved' then 'refund approved by the owner; no transfer has been sent' when 'refund_declined' then 'refund request declined; service handling resumes' else n.state end||'. For clarification, contact @Lehoaibao09. Do not send passwords, one-time codes, cookies or session tokens.'
    else 'Đơn '||left(o.id::text,8)||': dịch vụ do owner xử lý đang ở trạng thái '||case n.state when 'waiting_owner' then 'chờ owner tiếp nhận' when 'awaiting_customer' then 'chờ bạn phản hồi' when 'manual_completed' then 'hoàn thành' when 'manual_rejected' then 'owner từ chối' when 'refund_approved' then 'owner đã duyệt yêu cầu hoàn tiền; chưa có khoản tiền nào được chuyển' when 'refund_declined' then 'yêu cầu hoàn tiền bị từ chối; dịch vụ tiếp tục được xử lý' else n.state end||'. Nếu cần hỗ trợ, liên hệ @Lehoaibao09. Không gửi mật khẩu, OTP, cookie hoặc token phiên đăng nhập.' end;
  return jsonb_build_object('id',n.id,'chat_id',o.telegram_chat_id,'text',message_value);
end;
$$;

create function public.finish_web_store_customer_service_notification(p_id uuid,p_sent boolean)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare changed integer;
begin
  update public.web_store_customer_service_notifications set status=case when p_sent then 'sent' else 'review' end,
    sent_at=case when p_sent then now() else null end,updated_at=now()
    where id=p_id and status='sending';
  get diagnostics changed=row_count;
  return jsonb_build_object('updated',changed=1);
end;
$$;

revoke all on function public.admin_list_hybrid_products(),
  public.admin_save_product(uuid,bigint,jsonb),public.admin_list_manual_service_jobs(),
  public.admin_set_manual_service_state_v2(uuid,bigint,uuid,text,text),
  public.claim_web_store_owner_notification(bigint),
  public.claim_web_store_customer_service_notification(),
  public.finish_web_store_customer_service_notification(uuid,boolean)
  from public,anon,authenticated;
grant execute on function public.admin_list_hybrid_products(),
  public.admin_save_product(uuid,bigint,jsonb),public.admin_list_manual_service_jobs(),
  public.admin_set_manual_service_state_v2(uuid,bigint,uuid,text,text),
  public.claim_web_store_customer_service_notification(),
  public.finish_web_store_customer_service_notification(uuid,boolean) to service_role;

commit;
