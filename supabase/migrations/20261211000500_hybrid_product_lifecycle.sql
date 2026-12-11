begin;

alter table public.web_store_products
  add column publication_state text not null default 'draft'
    check (publication_state in ('draft','published','hidden','archived'));
update public.web_store_products
set publication_state = case when active then 'published' else 'draft' end;

alter table public.web_store_product_audit
  drop constraint web_store_product_audit_action_check,
  add constraint web_store_product_audit_action_check
    check (action in ('create','state_change'));

create function public.sync_web_store_product_publication_state()
returns trigger language plpgsql set search_path = '' as $$
begin
  if tg_op = 'INSERT' then
    new.publication_state := case when new.active then 'published' else 'draft' end;
  elsif new.publication_state is distinct from old.publication_state then
    new.active := (new.publication_state = 'published');
  elsif new.active is distinct from old.active then
    new.publication_state := case when new.active then 'published' else 'draft' end;
  end if;
  return new;
end;
$$;
create trigger web_store_product_publication_state
before insert or update of active, publication_state on public.web_store_products
for each row execute function public.sync_web_store_product_publication_state();
revoke all on function public.sync_web_store_product_publication_state() from public, anon, authenticated;

create function public.set_hybrid_product_state(
  p_update_id bigint, p_chat_id bigint, p_actor_telegram_id bigint,
  p_product_id uuid, p_state text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare inserted integer; product_row public.web_store_products%rowtype;
begin
  if p_update_id is null or p_update_id < 0 or p_chat_id is null or p_chat_id <= 0
     or p_actor_telegram_id is null or p_actor_telegram_id <= 0 or p_product_id is null
     or p_state is null or p_state not in ('draft','published','hidden','archived') then
    return jsonb_build_object('status','invalid_request');
  end if;
  insert into public.telegram_update_receipts(update_id) values (p_update_id) on conflict do nothing;
  get diagnostics inserted = row_count;
  if inserted = 0 then return jsonb_build_object('status','duplicate'); end if;

  select * into product_row from public.web_store_products where id=p_product_id for update;
  if not found then
    insert into public.telegram_outbox(update_id,chat_id,locale,message_text)
      values(p_update_id,p_chat_id,'en','Product not found.');
    return jsonb_build_object('status','not_found');
  end if;
  if p_state = 'published' and product_row.source_type = 'SUPPLIER_API' then
    insert into public.telegram_outbox(update_id,chat_id,locale,message_text)
      values(p_update_id,p_chat_id,'en','Supplier products remain unpublished until the supplier contract is verified.');
    return jsonb_build_object('status','source_unverified');
  end if;
  if product_row.publication_state = p_state then
    insert into public.telegram_outbox(update_id,chat_id,locale,message_text)
      values(p_update_id,p_chat_id,'en','Product is already in state · '||p_state);
    return jsonb_build_object('status','unchanged','state',p_state);
  end if;
  update public.web_store_products set publication_state=p_state,updated_at=now() where id=p_product_id;
  insert into public.web_store_product_audit(product_id,actor_telegram_id,action,source_type)
    values(p_product_id,p_actor_telegram_id,'state_change',product_row.source_type);
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text)
    values(p_update_id,p_chat_id,'en','Product state updated · '||product_row.sku||' · '||p_state);
  return jsonb_build_object('status','updated','state',p_state,'active',p_state='published');
end;
$$;

revoke all on function public.set_hybrid_product_state(bigint,bigint,bigint,uuid,text)
  from public,anon,authenticated;
grant execute on function public.set_hybrid_product_state(bigint,bigint,bigint,uuid,text)
  to service_role;

commit;
