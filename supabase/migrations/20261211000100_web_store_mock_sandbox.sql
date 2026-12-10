begin;
create extension if not exists pgcrypto with schema extensions;
create table public.web_store_settings(singleton boolean primary key default true check(singleton),mode text not null default 'MOCK' check(mode='MOCK'),checkout_enabled boolean not null default false,payment_code_prefix text check(payment_code_prefix is null or payment_code_prefix~'^[A-Z0-9]{3,9}$'),payment_intent_ttl interval not null default interval '20 minutes' check(payment_intent_ttl between interval '1 minute' and interval '24 hours'));
insert into public.web_store_settings(singleton) values(true);
create table public.web_store_products(id uuid primary key default gen_random_uuid(),sku text not null unique,title text not null,description text not null default '',price_vnd bigint not null check(price_vnd>0),cost_vnd bigint not null default 0 check(cost_vnd>=0),stock_on_hand integer not null default 0 check(stock_on_hand>=0),stock_reserved integer not null default 0 check(stock_reserved between 0 and stock_on_hand),active boolean not null default false,source_mode text not null default 'MOCK' check(source_mode='MOCK'),created_at timestamptz not null default now(),updated_at timestamptz not null default now());
create table public.web_store_orders(id uuid primary key default gen_random_uuid(),idempotency_key_hash text not null unique,access_token_hash text not null,locale text not null check(locale in('vi','en')),accepted_terms_version text not null,terms_accepted_at timestamptz not null,state text not null default 'pending_payment' check(state in('pending_payment','paid','fulfilling','fulfilled','expired','review')),amount_vnd bigint not null check(amount_vnd>0),created_at timestamptz not null default now(),paid_at timestamptz,fulfilled_at timestamptz,expires_at timestamptz not null,updated_at timestamptz not null default now());
create table public.web_store_order_items(id uuid primary key default gen_random_uuid(),order_id uuid not null references public.web_store_orders(id),product_id uuid not null references public.web_store_products(id),sku_snapshot text not null,title_snapshot text not null,quantity integer not null check(quantity between 1 and 20),unit_price_vnd bigint not null check(unit_price_vnd>0),unit_cost_vnd bigint not null check(unit_cost_vnd>=0),unique(order_id,product_id));
create table public.web_store_payment_intents(id uuid primary key default gen_random_uuid(),order_id uuid not null unique references public.web_store_orders(id),reference text not null unique,amount_vnd bigint not null check(amount_vnd>0),status text not null default 'pending' check(status in('pending','confirmed','expired','review')),expires_at timestamptz not null,created_at timestamptz not null default now(),confirmed_at timestamptz);
-- Payload encrypted by Worker before storage; raw owner account/VA never stored.
create table public.web_store_payment_events(id uuid primary key default gen_random_uuid(),transaction_id bigint not null unique,reference text,amount_vnd bigint not null,gateway text not null,transfer_type text not null,transaction_at timestamptz,payload_sha256 text not null check(payload_sha256~'^[0-9a-f]{64}$'),encrypted_payload bytea not null,account_last4 text check(account_last4 is null or account_last4~'^[0-9]{4}$'),sub_account_hash text check(sub_account_hash is null or sub_account_hash~'^[0-9a-f]{64}$'),bank_reference text,outcome text not null check(outcome in('received','confirmed','duplicate','review')),reason text,created_at timestamptz not null default now());
create table public.web_store_financial_ledger(id bigint generated always as identity primary key,order_id uuid references public.web_store_orders(id),entry_type text not null check(entry_type in('customer_payment','mock_supplier_cost','refund','compensation')),amount_vnd bigint not null check(amount_vnd>0),currency text not null default 'VND' check(currency='VND'),idempotency_key text not null unique,metadata jsonb not null default '{}'::jsonb,created_at timestamptz not null default now());
create table public.web_store_mock_inventory(id uuid primary key default gen_random_uuid(),product_id uuid not null references public.web_store_products(id),delivery_payload text not null check(delivery_payload like 'MOCK:%'),cost_vnd bigint not null check(cost_vnd>=0),state text not null default 'available' check(state in('available','reserved','delivered')),delivered_order_id uuid references public.web_store_orders(id),delivered_at timestamptz,created_at timestamptz not null default now(),check((state='delivered')=(delivered_order_id is not null)));
-- Isolated acceptance fixture: one clearly labeled mock product and mock-only delivery payload.
with seeded as (
 insert into public.web_store_products(sku,title,description,price_vnd,cost_vnd,stock_on_hand,stock_reserved,active,source_mode)
 values('V10-MOCK-159K','V10 Test Product (MOCK only)','Staging fixture. Never a real supplier product.',180000,159000,1,0,true,'MOCK')
 on conflict(sku) do nothing returning id
)
insert into public.web_store_mock_inventory(product_id,delivery_payload,cost_vnd,state)
select id,'MOCK:V10-TEST-ONLY',159000,'available' from seeded;
create table public.web_store_fulfillment_jobs(id uuid primary key default gen_random_uuid(),order_id uuid not null unique references public.web_store_orders(id),state text not null default 'pending' check(state in('pending','processing','delivered','review')),mode text not null default 'MOCK' check(mode='MOCK'),attempts integer not null default 0 check(attempts>=0),delivery_payload text check(delivery_payload is null or delivery_payload like 'MOCK:%'),created_at timestamptz not null default now(),updated_at timestamptz not null default now(),delivered_at timestamptz);
create table public.web_store_review_events(id bigint generated always as identity primary key,order_id uuid references public.web_store_orders(id),payment_event_id uuid references public.web_store_payment_events(id),reason text not null,details jsonb not null default '{}'::jsonb,created_at timestamptz not null default now());
create function public.web_store_reject_ledger_mutation() returns trigger language plpgsql set search_path='' as $$ begin raise exception 'web_store_financial_ledger is append-only'; end $$;
create trigger web_store_financial_ledger_append_only before update or delete on public.web_store_financial_ledger for each row execute function public.web_store_reject_ledger_mutation();
create function public.create_web_store_order(p_lines jsonb,p_locale text,p_idempotency_key text,p_access_token text,p_terms_version text,p_terms_accepted boolean)
returns jsonb language plpgsql security definer set search_path='' as $$
declare s public.web_store_settings%rowtype;p public.web_store_products%rowtype;l jsonb;q integer;total bigint:=0;oid uuid;ref text;expiry timestamptz;old_order public.web_store_orders%rowtype;token_hash text;
begin
if p_idempotency_key is null or length(p_idempotency_key) not between 8 and 200 or p_access_token is null or p_access_token !~ '^[A-Fa-f0-9]{64}$' then return jsonb_build_object('status','invalid_request');end if;
token_hash:=encode(extensions.digest(p_access_token,'sha256'),'hex');
select * into old_order from public.web_store_orders where idempotency_key_hash=encode(extensions.digest(p_idempotency_key,'sha256'),'hex');
if found then
 if old_order.access_token_hash<>token_hash then return jsonb_build_object('status','idempotency_conflict');end if;
 if p_terms_version is distinct from old_order.accepted_terms_version or p_terms_accepted is distinct from true then return jsonb_build_object('status','terms_required');end if;
 select reference,amount_vnd,expires_at into ref,total,expiry from public.web_store_payment_intents where order_id=old_order.id;
 return jsonb_build_object('status','already_created','id',old_order.id,'access_token',p_access_token,'state',old_order.state,'payment',jsonb_build_object('reference',ref,'amount_vnd',total,'expires_at',expiry));
end if;
select * into strict s from public.web_store_settings where singleton for share;
if not s.checkout_enabled then return jsonb_build_object('status','disabled');end if;
if s.mode<>'MOCK' or s.payment_code_prefix is null then return jsonb_build_object('status','not_configured');end if;
if p_locale is null or p_locale not in('vi','en') or p_lines is null or jsonb_typeof(p_lines)<>'array' then return jsonb_build_object('status','invalid_request');end if;
if p_terms_version is null or p_terms_version !~ '^[A-Za-z0-9._-]{1,80}$' or p_terms_accepted is distinct from true then return jsonb_build_object('status','terms_required');end if;
if jsonb_array_length(p_lines) not between 1 and 20 then return jsonb_build_object('status','invalid_request');end if;
for l in select value from jsonb_array_elements(p_lines) loop
 if jsonb_typeof(l)<>'object' or (l-'product_id'-'quantity')<>'{}'::jsonb or not(l?'product_id') or not(l?'quantity') or jsonb_typeof(l->'product_id')<>'string' or jsonb_typeof(l->'quantity')<>'number' then return jsonb_build_object('status','invalid_lines');end if;
 if l->>'product_id' !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' then return jsonb_build_object('status','invalid_lines');end if;
 begin q:=(l->>'quantity')::integer;exception when others then return jsonb_build_object('status','invalid_lines');end;
 if q not between 1 and 20 or (l->>'quantity') !~ '^[0-9]+$' then return jsonb_build_object('status','invalid_lines');end if;
end loop;
if (select count(*) from jsonb_array_elements(p_lines))<>(select count(distinct (value->>'product_id')::uuid) from jsonb_array_elements(p_lines)) then return jsonb_build_object('status','invalid_lines');end if;
-- Validate and lock all product rows in canonical UUID order to avoid reversed-cart deadlocks.
for l in select value from jsonb_array_elements(p_lines) order by (value->>'product_id')::uuid loop
 q:=(l->>'quantity')::integer;select * into p from public.web_store_products where id=(l->>'product_id')::uuid and active and source_mode='MOCK' for update;
 if not found or p.stock_on_hand-p.stock_reserved<q then return jsonb_build_object('status','unavailable');end if;total:=total+p.price_vnd*q;
end loop;
oid:=gen_random_uuid();expiry:=now()+s.payment_intent_ttl;ref:=s.payment_code_prefix||upper(substr(encode(extensions.gen_random_bytes(10),'hex'),1,16));
insert into public.web_store_orders(id,idempotency_key_hash,access_token_hash,locale,accepted_terms_version,terms_accepted_at,amount_vnd,expires_at) values(oid,encode(extensions.digest(p_idempotency_key,'sha256'),'hex'),token_hash,p_locale,p_terms_version,now(),total,expiry);
for l in select value from jsonb_array_elements(p_lines) order by (value->>'product_id')::uuid loop q:=(l->>'quantity')::integer;select * into p from public.web_store_products where id=(l->>'product_id')::uuid for update;update public.web_store_products set stock_reserved=stock_reserved+q,updated_at=now() where id=p.id;insert into public.web_store_order_items(order_id,product_id,sku_snapshot,title_snapshot,quantity,unit_price_vnd,unit_cost_vnd) values(oid,p.id,p.sku,p.title,q,p.price_vnd,p.cost_vnd);end loop;
insert into public.web_store_payment_intents(order_id,reference,amount_vnd,expires_at) values(oid,ref,total,expiry);
return jsonb_build_object('status','created','id',oid,'access_token',p_access_token,'state','pending_payment','payment',jsonb_build_object('reference',ref,'amount_vnd',total,'expires_at',expiry));
exception when unique_violation then
 select * into old_order from public.web_store_orders where idempotency_key_hash=encode(extensions.digest(p_idempotency_key,'sha256'),'hex');
 if found and old_order.access_token_hash=token_hash then
  if p_terms_version is distinct from old_order.accepted_terms_version or p_terms_accepted is distinct from true then return jsonb_build_object('status','terms_required');end if;
  select reference,amount_vnd,expires_at into ref,total,expiry from public.web_store_payment_intents where order_id=old_order.id;return jsonb_build_object('status','already_created','id',old_order.id,'access_token',p_access_token,'state',old_order.state,'payment',jsonb_build_object('reference',ref,'amount_vnd',total,'expires_at',expiry));end if;
 if found then return jsonb_build_object('status','idempotency_conflict');end if;
 return jsonb_build_object('status','creation_conflict');
end $$;

-- Returns the recorded SePay verdict on an exact retry. A changed digest for
-- the same transaction ID is explicitly audited and can never be acknowledged.
create function public.web_store_payment_replay(p_transaction_id bigint,p_payload_sha256 text)
returns jsonb language plpgsql security definer set search_path='' as $$
declare e public.web_store_payment_events%rowtype;oid uuid;
begin
 select * into e from public.web_store_payment_events where transaction_id=p_transaction_id;
 if not found then return jsonb_build_object('success',false,'outcome','transaction_id_conflict');end if;
 if e.payload_sha256=p_payload_sha256 then
  select order_id into oid from public.web_store_payment_intents where reference=e.reference;
  return jsonb_build_object('success',e.outcome='confirmed','outcome',case when e.outcome='confirmed' then 'duplicate_confirmed' else 'duplicate_'||e.outcome end,'transaction_id',p_transaction_id,'order_id',oid);
 end if;
 insert into public.web_store_review_events(payment_event_id,reason,details) values(e.id,'transaction_id_payload_conflict',jsonb_build_object('received_payload_sha256',p_payload_sha256));
 return jsonb_build_object('success',false,'outcome','transaction_id_payload_conflict','transaction_id',p_transaction_id);
end $$;

create function public.confirm_sepay_payment(p_transaction_id bigint,p_reference text,p_amount bigint,p_gateway text,p_account_last4 text,p_sub_account_hash text,p_account_matches boolean,p_sub_account_matches boolean,p_transfer_type text,p_transaction_at timestamptz,p_payload_sha256 text,p_encrypted_payload bytea,p_bank_reference text)
returns jsonb language plpgsql security definer set search_path='' as $$
declare i public.web_store_payment_intents%rowtype;event_id uuid;prefix text;v_outcome text:='review';why text;r record;order_state text;
begin
if p_transaction_id is null or p_amount is null or p_amount<=0 or p_transaction_at is null or p_payload_sha256 is null or p_payload_sha256 !~ '^[0-9a-f]{64}$' or p_encrypted_payload is null or octet_length(p_encrypted_payload)=0 then return jsonb_build_object('success',false,'outcome','invalid_event');end if;
if exists(select 1 from public.web_store_payment_events where transaction_id=p_transaction_id) then return public.web_store_payment_replay(p_transaction_id,p_payload_sha256);end if;
select payment_code_prefix into prefix from public.web_store_settings where singleton;
insert into public.web_store_payment_events(transaction_id,reference,amount_vnd,gateway,transfer_type,transaction_at,payload_sha256,encrypted_payload,account_last4,sub_account_hash,bank_reference,outcome) values(p_transaction_id,p_reference,p_amount,coalesce(p_gateway,''),coalesce(p_transfer_type,''),p_transaction_at,p_payload_sha256,p_encrypted_payload,case when p_account_last4~'^[0-9]{4}$' then p_account_last4 end,case when p_sub_account_hash~'^[0-9a-f]{64}$' then p_sub_account_hash end,nullif(p_bank_reference,''),'received') returning id into event_id;
if p_account_matches is distinct from true then why:='wrong_account';elsif p_sub_account_matches is distinct from true then why:='wrong_virtual_account';elsif p_reference is null or btrim(p_reference)='' then why:='missing_reference';elsif prefix is null or p_reference !~('^'||prefix||'[A-F0-9]{16}$') then why:='reference_prefix_or_format_mismatch';elsif upper(coalesce(p_gateway,''))<>'OCB' then why:='gateway_mismatch';elsif lower(coalesce(p_transfer_type,''))<>'in' then why:='not_incoming_transfer';else
select * into i from public.web_store_payment_intents where reference=p_reference for update;
if not found then why:='unknown_reference';elsif p_transaction_at<i.created_at then why:='transaction_before_intent';elsif p_transaction_at>i.expires_at then
 if i.status='pending' then
  update public.web_store_payment_intents set status='expired' where id=i.id;
  update public.web_store_orders set state='expired',updated_at=now() where id=i.order_id and state='pending_payment';
  update public.web_store_products p set stock_reserved=greatest(0,p.stock_reserved-q.qty) from (select product_id,sum(quantity)::integer qty from public.web_store_order_items where order_id=i.order_id group by product_id) q where p.id=q.product_id;
 end if;
 why:='transaction_after_expiry';
elsif i.status='confirmed' then why:='intent_not_pending';
elsif p_amount<>i.amount_vnd then why:='amount_mismatch';
else
 if i.status='expired' then
  select state into order_state from public.web_store_orders where id=i.order_id for update;
  if order_state<>'expired' then why:='intent_not_pending';
  else
   for r in select product_id,sum(quantity)::integer as quantity from public.web_store_order_items where order_id=i.order_id group by product_id loop
    perform 1 from public.web_store_products where id=r.product_id and stock_on_hand-stock_reserved>=r.quantity for update;
    if not found then why:='expired_stock_unavailable';exit;end if;
   end loop;
   if why is null then
    update public.web_store_products p set stock_reserved=p.stock_reserved+r.quantity from (select product_id,sum(quantity)::integer as quantity from public.web_store_order_items where order_id=i.order_id group by product_id) r where p.id=r.product_id;
    update public.web_store_orders set state='pending_payment',updated_at=now() where id=i.order_id and state='expired';
   end if;
  end if;
elsif i.status<>'pending' then why:='intent_not_pending';end if;
if why is null then
 update public.web_store_orders set state='paid',paid_at=now(),updated_at=now() where id=i.order_id and state='pending_payment';
 if not found then why:='order_state_mismatch';
 else
  update public.web_store_payment_intents set status='confirmed',confirmed_at=now() where id=i.id;
  insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,idempotency_key) values(i.order_id,'customer_payment',p_amount,'sepay:'||p_transaction_id::text);
  insert into public.web_store_fulfillment_jobs(order_id,state,mode) values(i.order_id,'pending','MOCK') on conflict(order_id) do nothing;
  v_outcome:='confirmed';
 end if;
end if;
end if;
end if;
if v_outcome<>'confirmed' then insert into public.web_store_review_events(payment_event_id,reason) values(event_id,coalesce(why,'review_required'));end if;
update public.web_store_payment_events set outcome=v_outcome,reason=coalesce(why,'') where id=event_id;
return jsonb_build_object('success',v_outcome='confirmed','outcome',v_outcome,'transaction_id',p_transaction_id,'order_id',case when v_outcome='confirmed' then i.order_id else null end,'reason',why);
exception when unique_violation then return public.web_store_payment_replay(p_transaction_id,p_payload_sha256);end $$;

create function public.get_web_store_order(p_order_id uuid,p_access_token text) returns jsonb language plpgsql security definer set search_path='' as $$ declare o public.web_store_orders%rowtype;begin select * into o from public.web_store_orders where id=p_order_id;if not found or p_access_token is null or o.access_token_hash<>encode(extensions.digest(p_access_token,'sha256'),'hex') then return jsonb_build_object('status','not_found');end if;return jsonb_build_object('status','ok','id',o.id,'state',o.state,'amount_vnd',o.amount_vnd,'created_at',o.created_at,'expires_at',o.expires_at,'fulfilled_at',o.fulfilled_at,'payment',(select jsonb_build_object('reference',pi.reference,'status',pi.status,'amount_vnd',pi.amount_vnd,'expires_at',pi.expires_at) from public.web_store_payment_intents pi where pi.order_id=o.id),'items',coalesce((select jsonb_agg(jsonb_build_object('sku',x.sku_snapshot,'title',x.title_snapshot,'quantity',x.quantity,'unit_price_vnd',x.unit_price_vnd)) from public.web_store_order_items x where x.order_id=o.id),'[]'::jsonb),'delivery',case when o.state='fulfilled' then(select j.delivery_payload from public.web_store_fulfillment_jobs j where j.order_id=o.id and j.state='delivered') else null end);end $$;
create function public.process_web_store_fulfillment() returns jsonb language plpgsql security definer set search_path='' as $$
declare j public.web_store_fulfillment_jobs%rowtype;item public.web_store_order_items%rowtype;inv public.web_store_mock_inventory%rowtype;item_count integer:=0;cost bigint:=0;payloads jsonb:='[]'::jsonb;n integer;
begin
select f.* into j from public.web_store_fulfillment_jobs f join public.web_store_orders o on o.id=f.order_id where f.state='pending' and f.mode='MOCK' and o.state='paid' order by f.created_at for update of f skip locked limit 1;if not found then return jsonb_build_object('status','idle');end if;
-- Lock products and preflight all mock stock before consuming any item.
for item in select * from public.web_store_order_items where order_id=j.order_id order by product_id loop
 perform 1 from public.web_store_products where id=item.product_id for update;
 if (select count(*) from public.web_store_mock_inventory where product_id=item.product_id and state='available')<item.quantity then
  update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=j.id;
  update public.web_store_orders set state='review',updated_at=now() where id=j.order_id;
  insert into public.web_store_review_events(order_id,reason) values(j.order_id,'mock_inventory_unavailable');
  return jsonb_build_object('status','review','order_id',j.order_id);
 end if;
end loop;
update public.web_store_fulfillment_jobs set state='processing',attempts=attempts+1,updated_at=now() where id=j.id;update public.web_store_orders set state='fulfilling',updated_at=now() where id=j.order_id and state='paid';
for item in select * from public.web_store_order_items where order_id=j.order_id order by id loop for n in 1..item.quantity loop select * into inv from public.web_store_mock_inventory where product_id=item.product_id and state='available' order by created_at for update skip locked limit 1;
if not found then update public.web_store_fulfillment_jobs set state='review',updated_at=now() where id=j.id;update public.web_store_orders set state='review',updated_at=now() where id=j.order_id;insert into public.web_store_review_events(order_id,reason) values(j.order_id,'mock_inventory_unavailable');return jsonb_build_object('status','review','order_id',j.order_id);end if;
update public.web_store_mock_inventory set state='delivered',delivered_order_id=j.order_id,delivered_at=now() where id=inv.id and state='available';update public.web_store_products set stock_reserved=greatest(0,stock_reserved-1),stock_on_hand=greatest(0,stock_on_hand-1) where id=item.product_id;cost:=cost+inv.cost_vnd;payloads:=payloads||jsonb_build_array(inv.delivery_payload);item_count:=item_count+1;end loop;end loop;
update public.web_store_fulfillment_jobs set state='delivered',delivery_payload='MOCK:'||payloads::text,delivered_at=now(),updated_at=now() where id=j.id;update public.web_store_orders set state='fulfilled',fulfilled_at=now(),updated_at=now() where id=j.order_id;if cost>0 then insert into public.web_store_financial_ledger(order_id,entry_type,amount_vnd,idempotency_key) values(j.order_id,'mock_supplier_cost',cost,'mock-cost:'||j.order_id::text) on conflict(idempotency_key) do nothing;end if;return jsonb_build_object('status','delivered','order_id',j.order_id,'mock_item_count',item_count,'cost_vnd',cost);end $$;
create function public.expire_web_store_orders() returns integer language plpgsql security definer set search_path='' as $$ declare c integer;begin with expired as(update public.web_store_payment_intents set status='expired' where status='pending' and expires_at<=now() returning order_id),orders as(update public.web_store_orders o set state='expired',updated_at=now() from expired e where o.id=e.order_id and o.state='pending_payment' returning o.id),released as(select i.product_id,sum(i.quantity)::integer qty from public.web_store_order_items i join orders o on o.id=i.order_id group by i.product_id) update public.web_store_products p set stock_reserved=greatest(0,p.stock_reserved-r.qty) from released r where p.id=r.product_id;get diagnostics c=row_count;return coalesce(c,0);end $$;
-- RLS enabled, intentionally no policies: browser/anon/authenticated have no table access.
alter table public.web_store_settings enable row level security;alter table public.web_store_products enable row level security;alter table public.web_store_orders enable row level security;alter table public.web_store_order_items enable row level security;alter table public.web_store_payment_intents enable row level security;alter table public.web_store_payment_events enable row level security;alter table public.web_store_financial_ledger enable row level security;alter table public.web_store_mock_inventory enable row level security;alter table public.web_store_fulfillment_jobs enable row level security;alter table public.web_store_review_events enable row level security;
revoke all on public.web_store_settings,public.web_store_products,public.web_store_orders,public.web_store_order_items,public.web_store_payment_intents,public.web_store_payment_events,public.web_store_financial_ledger,public.web_store_mock_inventory,public.web_store_fulfillment_jobs,public.web_store_review_events from public,anon,authenticated;
grant select,insert,update,delete on public.web_store_settings,public.web_store_products,public.web_store_orders,public.web_store_order_items,public.web_store_payment_intents,public.web_store_payment_events,public.web_store_mock_inventory,public.web_store_fulfillment_jobs,public.web_store_review_events to service_role;grant select,insert on public.web_store_financial_ledger to service_role;grant usage,select on sequence public.web_store_financial_ledger_id_seq to service_role;
revoke all on function public.create_web_store_order(jsonb,text,text,text,text,boolean),public.get_web_store_order(uuid,text),public.process_web_store_fulfillment(),public.expire_web_store_orders(),public.web_store_payment_replay(bigint,text) from public,anon,authenticated;revoke all on function public.confirm_sepay_payment(bigint,text,bigint,text,text,text,boolean,boolean,text,timestamptz,text,bytea,text) from public,anon,authenticated;
grant execute on function public.create_web_store_order(jsonb,text,text,text,text,boolean),public.get_web_store_order(uuid,text),public.process_web_store_fulfillment(),public.expire_web_store_orders() to service_role;grant execute on function public.confirm_sepay_payment(bigint,text,bigint,text,text,text,boolean,boolean,text,timestamptz,text,bytea,text) to service_role;
commit;
