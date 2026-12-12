begin;

create table public.supplier_connection_profiles (
  id uuid primary key,
  name text not null check (length(name) between 1 and 80),
  base_url text not null check (length(base_url) between 9 and 512 and base_url like 'https://%'),
  key_ciphertext text not null check (length(key_ciphertext) between 40 and 1500),
  created_by bigint not null check (created_by > 0),
  created_at timestamptz not null default now()
);
alter table public.supplier_connection_profiles enable row level security;
revoke all on public.supplier_connection_profiles from public, anon, authenticated, service_role;

create function public.admin_add_supplier_profile(
  p_id uuid, p_name text, p_base_url text, p_key_ciphertext text, p_actor bigint
) returns jsonb language sql security definer set search_path = '' as $$
  insert into public.supplier_connection_profiles as profile (id,name,base_url,key_ciphertext,created_by)
  values (p_id,p_name,p_base_url,p_key_ciphertext,p_actor)
  returning jsonb_build_object('id',profile.id,'name',profile.name,'base_url',profile.base_url);
$$;

create function public.admin_list_supplier_profiles()
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object('id', id, 'name', name, 'base_url', base_url)
    order by created_at desc), '[]'::jsonb)
  from (select id, name, base_url, created_at from public.supplier_connection_profiles
        order by created_at desc limit 100) recent;
$$;

revoke all on function public.admin_add_supplier_profile(uuid,text,text,text,bigint),
  public.admin_list_supplier_profiles() from public, anon, authenticated, service_role;
grant execute on function public.admin_add_supplier_profile(uuid,text,text,text,bigint),
  public.admin_list_supplier_profiles() to service_role;

commit;
