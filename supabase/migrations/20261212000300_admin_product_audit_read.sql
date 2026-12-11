begin;

create function public.admin_list_product_audit()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',a.id,
    'product_id',a.product_id,
    'sku',p.sku,
    'title',p.title,
    'action',a.action,
    'source_type',a.source_type,
    'created_at',a.created_at
  ) order by a.created_at desc,a.id desc),'[]'::jsonb)
  from (
    select id,product_id,action,source_type,created_at
    from public.web_store_product_audit
    order by created_at desc,id desc
    limit 200
  ) a
  join public.web_store_products p on p.id=a.product_id;
$$;

revoke all on function public.admin_list_product_audit() from public,anon,authenticated;
grant execute on function public.admin_list_product_audit() to service_role;

commit;
