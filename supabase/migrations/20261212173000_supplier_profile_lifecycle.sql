begin;
alter table public.supplier_connection_profiles
  add column enabled boolean not null default false,
  add column archived_at timestamptz,
  add column adapter text not null default 'UNSUPPORTED'
    check (adapter in ('UNSUPPORTED','CANBOSO_BUYER'));

create function public.admin_update_supplier_profile(
  p_id uuid, p_name text, p_base_url text, p_adapter text,
  p_key_ciphertext text, p_archive boolean
) returns jsonb language sql security definer set search_path = '' as $$
  update public.supplier_connection_profiles as profile
     set name = p_name, base_url = p_base_url, adapter = p_adapter,
         key_ciphertext = coalesce(p_key_ciphertext, profile.key_ciphertext),
         enabled = false,
         archived_at = case when p_archive then now() else null end
   where profile.id = p_id and profile.archived_at is null
     and (profile.base_url = p_base_url or p_key_ciphertext is not null)
   returning jsonb_build_object('id',profile.id,'name',profile.name,'base_url',profile.base_url,
     'adapter',profile.adapter,'enabled',profile.enabled,'archived_at',profile.archived_at);
$$;

create or replace function public.admin_list_supplier_profiles()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object('id', id, 'name', name, 'base_url', base_url,
    'adapter', adapter, 'enabled', enabled, 'archived_at', archived_at) order by created_at desc), '[]'::jsonb)
  from (select id, name, base_url, adapter, enabled, archived_at, created_at
        from public.supplier_connection_profiles order by created_at desc limit 100) recent;
$$;
revoke all on function public.admin_update_supplier_profile(uuid,text,text,text,text,boolean)
  from public, anon, authenticated, service_role;
grant execute on function public.admin_update_supplier_profile(uuid,text,text,text,text,boolean) to service_role;
commit;
