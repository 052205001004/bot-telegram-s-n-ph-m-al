begin;

-- Telegram owner control uses the existing canonical Admin RPCs and durable
-- Telegram outbox. No customer PII or delivery payload is returned here.
create function public.accept_telegram_admin_action(
  p_update_id bigint, p_actor_telegram_id bigint, p_chat_id bigint,
  p_locale text, p_action text, p_target_id uuid default null,
  p_value text default null, p_page integer default 1
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  inserted integer;
  body text;
  markup jsonb;
  rows_json jsonb := '[]'::jsonb;
  data jsonb;
  item jsonb;
  product_row public.web_store_products%rowtype;
  result_value jsonb;
  state_value text;
  request_key uuid;
begin
  if p_update_id is null or p_update_id < 0 or p_actor_telegram_id is null
     or p_actor_telegram_id <= 0 or p_chat_id is null or p_chat_id <> p_actor_telegram_id
     or p_locale is null or p_locale not in ('vi','en') or p_page is null or p_page not between 1 and 1000
     or p_action is null
     or p_action not in ('home','overview','products','product','categories','orders','services','inventory','finance','audit','state') then
    return jsonb_build_object('status','invalid_request');
  end if;
  insert into public.telegram_update_receipts(update_id) values(p_update_id) on conflict do nothing;
  get diagnostics inserted = row_count;
  if inserted = 0 then return jsonb_build_object('status','duplicate'); end if;

  if p_action='home' then
    body := case p_locale when 'vi' then '👑 LHBAppPremiumAI Shop · Admin\nChọn nghiệp vụ đã kết nối.' else '👑 LHBAppPremiumAI Shop · Admin\nChoose a connected workflow.' end;
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(
      jsonb_build_array(jsonb_build_object('text','📊 Tổng quan','callback_data','admin:overview'),jsonb_build_object('text','📦 Sản phẩm','callback_data','admin:products')),
      jsonb_build_array(jsonb_build_object('text','📂 Danh mục','callback_data','admin:categories'),jsonb_build_object('text','🧾 Đơn hàng','callback_data','admin:orders')),
      jsonb_build_array(jsonb_build_object('text','🧑‍🔧 Đơn dịch vụ','callback_data','admin:services'),jsonb_build_object('text','📦 Tồn catalog','callback_data','admin:inventory')),
      jsonb_build_array(jsonb_build_object('text','💰 Ledger','callback_data','admin:finance'),jsonb_build_object('text','🧾 Audit','callback_data','admin:audit'))));
  elsif p_action='overview' then
    data := public.admin_dashboard_snapshot();
    body := '📊 Tổng quan · MOCK'||E'\nSản phẩm: '||coalesce(data->>'products','0')||E'\nĐang xuất bản: '||coalesce(data->>'published_products','0')||E'\nĐơn: '||coalesce(data->>'orders','0')||E'\nCần owner review: '||coalesce(data->>'orders_needing_review','0')||E'\nDoanh thu ledger: '||coalesce(data->>'gross_revenue_vnd','0')||' VND'||E'\nGiá vốn ledger: '||coalesce(data->>'supplier_cost_vnd','0')||' VND'||E'\nCheckout tắt; đây không phải lợi nhuận ròng.';
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','↩ Admin','callback_data','admin:home'))));
  elsif p_action in ('products','product') then
    if p_action='products' then
      data := public.admin_list_hybrid_products();
      select coalesce(jsonb_agg(jsonb_build_array(jsonb_build_object(
        'text',left(coalesce(e.value->>'title',e.value->>'sku','Sản phẩm'),36)||' · '||coalesce(e.value->>'price_vnd','?')||'đ · '||coalesce(e.value->>'publication_state','draft'),
        'callback_data','admin:product:'||(e.value->>'id'))) order by e.ord),'[]'::jsonb)
        into rows_json from jsonb_array_elements(data) with ordinality as e(value,ord)
        where e.ord > ((p_page-1)*6) and e.ord <= (p_page*6);
      body := '📦 Sản phẩm · trang '||p_page::text;
      rows_json := rows_json || jsonb_build_array(jsonb_build_array(
        case when p_page>1 then jsonb_build_object('text','◀','callback_data','admin:products:'||(p_page-1)::text) else jsonb_build_object('text',' ','callback_data','admin:home') end,
        jsonb_build_object('text','↩ Admin','callback_data','admin:home'),
        jsonb_build_object('text','▶','callback_data','admin:products:'||(p_page+1)::text)));
      markup := jsonb_build_object('inline_keyboard',rows_json);
    else
      select * into product_row from public.web_store_products where id=p_target_id;
      if not found then body := 'Không tìm thấy sản phẩm.';
        markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','↩ Sản phẩm','callback_data','admin:products'))));
      else
        body := '📦 '||product_row.title||E'\nSKU: '||product_row.sku||E'\nNguồn: '||product_row.source_type||E'\nGiá bán: '||product_row.price_vnd::text||' VND'||E'\nGiá vốn: '||product_row.cost_vnd::text||' VND'||E'\nMarkup: '||product_row.markup_percent::text||'%'||E'\nTồn catalog: '||greatest(product_row.stock_on_hand-product_row.stock_reserved,0)::text||E'\nTrạng thái: '||product_row.publication_state;
        markup := jsonb_build_object('inline_keyboard',jsonb_build_array(
          jsonb_build_array(jsonb_build_object('text','🙈 Ẩn','callback_data','admin:state:'||p_target_id::text||':hidden'),jsonb_build_object('text','🚀 Xuất bản','callback_data','admin:state:'||p_target_id::text||':published')),
          jsonb_build_array(jsonb_build_object('text','↩ Sản phẩm','callback_data','admin:products'))));
      end if;
    end if;
  elsif p_action='categories' then
    data := public.admin_list_categories();
    select '📂 Danh mục'||E'\n'||coalesce(string_agg(coalesce(e.value->>'title_vi','')||' · '||coalesce(e.value->>'category_key',''),E'\n' order by e.value->>'category_key'),'Chưa có danh mục.') into body
      from jsonb_array_elements(data) as e(value);
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','↩ Admin','callback_data','admin:home'))));
  elsif p_action='orders' then
    data := public.admin_list_orders();
    select coalesce(string_agg(left(e.value->>'id',8)||' · '||coalesce(e.value->>'state','?')||' · '||coalesce(e.value->>'amount_vnd','?')||' VND',E'\n'),'Chưa có đơn.') into body
      from (select value from jsonb_array_elements(data) limit 12) as e(value);
    body := '🧾 Đơn gần đây'||E'\n'||body||E'\nThông tin khách/payload được ẩn.';
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','↩ Admin','callback_data','admin:home'))));
  elsif p_action='services' then
    data := public.admin_list_manual_service_jobs();
    select coalesce(string_agg(left(e.value->>'order_id',8)||' · '||coalesce(e.value->>'state','?')||' · '||coalesce(e.value->>'amount_vnd','?')||' VND',E'\n'),'Chưa có đơn dịch vụ.') into body
      from (select value from jsonb_array_elements(data) limit 10) as e(value);
    body := '🧑‍🔧 Đơn dịch vụ'||E'\n'||body||E'\nDùng nút tiếp nhận từ thông báo đơn để cập nhật trạng thái.';
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','↩ Admin','callback_data','admin:home'))));
  elsif p_action='inventory' then
    select coalesce(string_agg(sku||' · '||title||' · catalog '||greatest(stock_on_hand-stock_reserved,0)::text,E'\n' order by sku),'Chưa có sản phẩm kho riêng.') into body
      from (select sku,title,stock_on_hand,stock_reserved from public.web_store_products where source_type='LOCAL_INVENTORY' order by sku limit 15) p;
    body := '📦 Tồn catalog kho riêng'||E'\n'||body||E'\nKhông xác nhận có payload giao hàng.';
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','↩ Admin','callback_data','admin:home'))));
  elsif p_action='finance' then
    data := public.admin_dashboard_snapshot();
    body := '💰 Ledger · MOCK'||E'\nDoanh thu: '||coalesce(data->>'gross_revenue_vnd','0')||' VND'||E'\nGiá vốn: '||coalesce(data->>'supplier_cost_vnd','0')||' VND'||E'\nRefund: '||coalesce(data->>'refunds_vnd','0')||' VND'||E'\nKhông phải lợi nhuận ròng.';
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','↩ Admin','callback_data','admin:home'))));
  elsif p_action='audit' then
    data := public.admin_list_product_audit();
    select coalesce(string_agg(coalesce(e.value->>'sku','')||' · '||coalesce(e.value->>'action','')||' · '||coalesce(e.value->>'created_at',''),E'\n'),'Chưa có audit.') into body
      from (select value from jsonb_array_elements(data) limit 10) as e(value);
    body := '🧾 Audit'||E'\n'||body;
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','↩ Admin','callback_data','admin:home'))));
  else
    state_value := lower(coalesce(p_value,''));
    if p_target_id is null or state_value not in ('draft','published','hidden','archived') then return jsonb_build_object('status','invalid_request'); end if;
    request_key := md5('telegram-admin-state:'||p_update_id::text)::uuid;
    result_value := public.admin_set_product_state(request_key,p_actor_telegram_id,p_target_id,state_value);
    body := case when result_value->>'status' in ('updated','unchanged','replayed') then 'Đã cập nhật trạng thái và ghi audit.' else 'Không cập nhật được trạng thái: '||coalesce(result_value->>'status','backend_error') end;
    markup := jsonb_build_object('inline_keyboard',jsonb_build_array(jsonb_build_array(jsonb_build_object('text','📦 Sản phẩm','callback_data','admin:products'))));
  end if;
  insert into public.telegram_outbox(update_id,chat_id,locale,message_text,reply_markup)
    values(p_update_id,p_chat_id,p_locale,body,markup);
  return jsonb_build_object('status','queued');
end;
$$;

revoke all on function public.accept_telegram_admin_action(bigint,bigint,bigint,text,text,uuid,text,integer) from public,anon,authenticated;
grant execute on function public.accept_telegram_admin_action(bigint,bigint,bigint,text,text,uuid,text,integer) to service_role;
commit;
