begin;
create function public.admin_get_canboso_profile_credential(p_id uuid)
returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('key_ciphertext', key_ciphertext)
  from public.supplier_connection_profiles
  where id = p_id and archived_at is null
    and adapter = 'CANBOSO_BUYER' and base_url = 'https://canboso.com/';
$$;
revoke all on function public.admin_get_canboso_profile_credential(uuid)
  from public, anon, authenticated, service_role;
grant execute on function public.admin_get_canboso_profile_credential(uuid) to service_role;
commit;
