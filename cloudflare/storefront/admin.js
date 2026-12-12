const $ = (selector, root = document) => root.querySelector(selector);
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]);
const money = (value) => new Intl.NumberFormat("vi-VN").format(Number(value || 0)) + " ₫";
const state = { view: "overview", products: [], categories: [], orders: [], fulfillmentJobs: [], manualJobs: [], inventory: [], inventoryBatches: [], inventoryUnits: [], inventoryMovements: [], audit: [], ledger: [], starsPrices: [], starsRefunds: [], canReconcileStarsRefunds: false, sepayEvents: [], canReconcileSePay: false, overview: null };
const labels = { overview: "Tổng quan", products: "Sản phẩm", categories: "Danh mục", orders: "Đơn hàng", manual: "Dịch vụ xử lý thủ công", inventory: "Kho riêng", supplier: "Nguồn hàng", finance: "Báo cáo tài chính", audit: "Audit log" };
const status = (message, bad = false) => { const el = $("#status"); el.textContent = message || ""; el.className = `status-line${bad ? " error" : ""}`; };

async function api(path, options = {}) {
  const multipart = typeof FormData !== "undefined" && options.body instanceof FormData;
  const response = await fetch(path, { credentials: "same-origin", cache: "no-store", ...options,
    headers: { ...(options.body && !multipart ? { "content-type": "application/json" } : {}), ...(options.headers || {}) } });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || `http_${response.status}`);
  return body;
}

function showLogin(message = "") {
  $("#sign-in").hidden = false; $("#app").hidden = true;
  if (message) { $("#login-status").textContent = message; $("#login-status").classList.add("error"); }
}
function showApp() { $("#sign-in").hidden = true; $("#app").hidden = false; render(); }

window.onTelegramAuth = async (user) => {
  const el = $("#login-status"); el.textContent = "Đang xác minh Telegram với Worker…"; el.classList.remove("error");
  try {
    await api("/api/admin/session", { method: "POST", body: JSON.stringify(user) });
    showApp();
  } catch (error) { el.textContent = "Không xác minh được tài khoản owner. Kiểm tra quyền owner và BotFather domain."; el.classList.add("error"); }
};

async function load(view) {
  if (view === "overview") {
    const [overview, orders] = await Promise.all([
      api("/api/admin/overview"),
      api("/api/admin/orders").catch(() => null),
    ]);
    state.overview = overview;
    state.overviewOrders = orders?.orders ?? null;
  }
  if (view === "products") {
    const [products, categories] = await Promise.all([api("/api/admin/products"), api("/api/admin/categories")]);
    state.products = products.products || [];
    state.categories = categories.categories || [];
  }
  if (view === "categories") state.categories = (await api("/api/admin/categories")).categories || [];
  if (view === "orders") {
    const [orders, fulfillment] = await Promise.all([api("/api/admin/orders"), api("/api/admin/fulfillment")]);
    state.orders = orders.orders || [];
    state.fulfillmentJobs = fulfillment.jobs || [];
  }
  if (view === "manual") state.manualJobs = (await api("/api/admin/manual-services")).jobs || [];
  if (view === "inventory") {
    const result = await api("/api/admin/inventory");
    state.inventory = result.products || [];
    state.inventoryBatches = result.batches || [];
    state.inventoryUnits = result.units || [];
    state.inventoryMovements = result.movements || [];
  }
  if (view === "audit") state.audit = (await api("/api/admin/audit")).entries || [];
  if (view === "finance") {
    const [ledger, prices, refunds, reconciliation] = await Promise.all([
      api("/api/admin/ledger"), api("/api/admin/stars/prices"), api("/api/admin/stars/refunds"), api("/api/admin/sepay/reconciliation"),
    ]);
    state.ledger = ledger.entries || [];
    state.starsPrices = prices.products || [];
    state.starsRefunds = refunds.requests || [];
    state.canReconcileStarsRefunds = refunds.can_reconcile === true;
    state.sepayEvents = reconciliation.events || [];
    state.canReconcileSePay = reconciliation.can_reconcile === true;
  }
}

function orderActivityView(orders) {
  if (!orders) return '<p role="status">Chưa tải được hoạt động đơn hàng.</p>';
  const orderStates = new Map();
  for (const order of orders) {
    const state = order.state || "—";
    orderStates.set(state, (orderStates.get(state) || 0) + 1);
  }
  if (!orderStates.size) return '<p>Chưa có đơn hàng trong danh sách gần đây.</p>';
  const bars = Array.from(orderStates, ([state, count]) => `
    <div class="activity-bar"><span>${esc(state)}</span>
      <meter min="0" max="${orders.length}" value="${count}" aria-label="${esc(state)}">${count}</meter>
      <strong>${count}</strong></div>`);
  return `<p>Phân bố trạng thái của ${orders.length} đơn trong danh sách gần đây.</p>${bars.join("")}`;
}

function overviewView() {
  const d = state.overview || {};
  const cards = [["Sản phẩm", d.products], ["Đơn hàng", d.orders], ["Chờ owner review", d.orders_needing_review], ["Doanh thu ghi nhận", money(d.gross_revenue_vnd)]];
  return `<div class="stats">${cards.map(([title,value]) => `<article class="stat"><span>${title}</span><strong>${value ?? "—"}</strong><small>Supabase staging</small></article>`).join("")}</div>
    <section class="panel"><div class="panel-head"><h2>Financial snapshot</h2><span class="pill gold">MOCK · checkout tắt</span></div><div class="stats">
      <article class="stat"><span>Giá vốn mock tổng</span><strong>${money(d.supplier_cost_vnd)}</strong></article><article class="stat"><span>Supplier MOCK</span><strong>${money(d.mock_supplier_cost_vnd)}</strong></article><article class="stat"><span>Kho MOCK</span><strong>${money(d.mock_inventory_cost_vnd)}</strong></article><article class="stat"><span>Dịch vụ MOCK</span><strong>${money(d.mock_manual_service_cost_vnd)}</strong></article><article class="stat"><span>Hoàn tiền</span><strong>${money(d.refunds_vnd)}</strong></article><article class="stat"><span>Bồi thường</span><strong>${money(d.compensation_vnd)}</strong></article><article class="stat"><span>Danh mục hoạt động</span><strong>${d.categories ?? 0}</strong></article></div></section>
    <section class="panel"><div class="panel-head"><h2>Hoạt động đơn hàng</h2><button id="overview-orders" class="btn secondary" type="button">Xem đơn hàng</button></div>${orderActivityView(state.overviewOrders)}</section>`;
}

function productsView() {
  const rows = state.products.map(p => {
    const stateAction = p.publication_state === "archived"
      ? `<button class="btn secondary" data-state="${esc(p.id)}" data-next="draft">Khôi phục bản nháp</button>`
      : `<button class="btn ${p.publication_state === "published" ? "warn" : "secondary"}" data-state="${esc(p.id)}" data-next="${p.publication_state === "published" ? "hidden" : "published"}">${p.publication_state === "published" ? "Ẩn" : "Xuất bản"}</button> <button class="btn secondary" data-state="${esc(p.id)}" data-next="archived">Lưu trữ</button>`;
    const channels = [p.show_website && "WEBSITE", p.show_telegram && "TELEGRAM"].filter(Boolean).join(" + ") || "Không hiển thị";
    return `<tr><td><b>${esc(p.title)}</b><small style="display:block;color:#aaa6bc;margin-top:4px">${esc(p.sku)}</small></td><td>${esc(p.category_key || "—")}</td><td>${esc(p.source_type)}</td><td>${money(p.promo_price_vnd || p.price_vnd)}</td><td>${money(Number(p.cost_vnd||0)+Number(p.direct_cost_vnd||0))}</td><td>${esc(channels)}</td><td><span class="pill ${p.publication_state === "published" ? "green" : "gold"}">${esc(p.publication_state)}</span></td><td><button class="btn secondary" data-edit="${esc(p.id)}">Sửa</button> <button class="btn secondary" data-copy="${esc(p.id)}">Sao chép</button> ${stateAction}</td></tr>`;
  }).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Product catalog</h2><p>Catalog dùng chung với Telegram. Supplier API chỉ là mapping; chưa đồng bộ hay mua hàng live.</p></div><button class="btn" id="new-product">＋ Tạo sản phẩm</button></div><div class="table-wrap"><table><thead><tr><th>Sản phẩm</th><th>Danh mục</th><th>Nguồn</th><th>Giá bán</th><th>Giá vốn + phí trực tiếp</th><th>Kênh</th><th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>${rows || `<tr><td colspan="8">Chưa có sản phẩm.</td></tr>`}</tbody></table></div></section><section class="panel" id="editor" hidden></section>`;
}

function productForm(product = {}) {
  const edit = Boolean(product.id);
  const categoryOptions = state.categories.map(c => `<option value="${esc(c.category_key)}" ${product.category_key === c.category_key ? "selected" : ""}>${esc(c.title_vi)}</option>`).join("");
  const f = (name,label,value="",type="text",attrs="") => `<label class="field">${label}<input name="${name}" type="${type}" value="${esc(value)}" ${attrs}></label>`;
  $("#editor").hidden = false;
  $("#editor").innerHTML = `<div class="panel-head"><h2>${edit ? "Chỉnh sửa sản phẩm" : "Tạo sản phẩm bản nháp"}</h2><button type="button" class="btn secondary" id="close-editor">Đóng</button></div>
    ${product.source_type === "SUPPLIER_API" ? `<p>Buyer API product type: ${esc(product.supplier_product_type || "chưa rõ")} · yêu cầu: ${esc(JSON.stringify(product.supplier_purchase_requirements || {}))}. Các lựa chọn thời hạn đã đồng bộ: ${esc(product.duration_label || "không có")}.</p>` : ""}
    <form id="product-form"><div class="form-grid">${f("sku","SKU",product.sku||"","text","required maxlength=80")}${f("title","Tên tiếng Việt",product.title||"","text","required maxlength=180")}${f("title_en","Tên tiếng Anh",product.title_en||"")}
    <label class="field">Danh mục<select name="category_key"><option value="">— Chưa phân loại —</option>${categoryOptions}</select></label>
    <label class="field">Nguồn sản phẩm<select name="source_type" ${edit?"disabled":""}>${["MANUAL_SERVICE","LOCAL_INVENTORY","SUPPLIER_API"].map(s=>`<option value="${s}" ${product.source_type===s?"selected":""}>${s}</option>`).join("")}</select></label>
    ${f("price_vnd","Giá bán VND",product.price_vnd||"","number","min=1 step=1 required")}${f("promo_price_vnd","Giá khuyến mãi VND (để trống nếu không dùng)",product.promo_price_vnd||"","number","min=1 step=1")}${f("cost_vnd","Giá vốn VND",product.cost_vnd||0,"number","min=0 step=1 required")}${f("direct_cost_vnd","Chi phí trực tiếp VND",product.direct_cost_vnd||0,"number","min=0 step=1 required")}${f("markup_percent","Markup nguồn API (%)",product.markup_percent??13,"number","min=0 max=500 step=0.01 required")}${f("source_product_key","Supplier product key",product.source_product_key||"","text","maxlength=120")}
    ${f("duration_label","Thời hạn",product.duration_label||"")}${f("processing_window","Thời gian xử lý dự kiến",product.processing_window||"")}${f("quantity_limit","Giới hạn số lượng mỗi đơn",product.quantity_limit??20,"number","min=1 max=20")}${f("manual_concurrency_limit","Số đơn dịch vụ đang xử lý tối đa (mặc định 5)",product.manual_concurrency_limit??5,"number","min=1 max=50")}${f("sort_order","Thứ tự hiển thị",product.sort_order??0,"number","min=-100000 max=100000")}
    ${f("image_url","Ảnh HTTPS",product.image_url||"")}<label class="field">Bảo hành<input name="warranty_policy" value="${esc(product.warranty_policy||"")}"></label>
    <label class="field">Mô tả<textarea name="description">${esc(product.description||"")}</textarea></label><label class="field">Description<textarea name="description_en">${esc(product.description_en||"")}</textarea></label></div>
    <section class="panel"><h3>Thông tin cần thiết từ khách</h3><p>Chỉ chọn thông tin liên hệ cơ bản. Không yêu cầu mật khẩu, OTP, cookie hoặc token phiên đăng nhập.</p><div class="checks">
      ${[["email","Email"],["display_name","Tên hiển thị"],["order_note","Ghi chú không nhạy cảm"]].map(([key,label])=>`<label><input type="checkbox" name="customer_field" value="${key}" ${(product.customer_fields||[]).includes(key)?"checked":""}> ${label}</label>`).join("")}
    </div></section>
    <div class="checks"><label>Kênh hiển thị<select name="channel"><option value="BOTH" ${product.show_website!==false&&product.show_telegram!==false?"selected":""}>Website + Telegram</option><option value="WEBSITE" ${product.show_website===true&&product.show_telegram===false?"selected":""}>Website</option><option value="TELEGRAM" ${product.show_website===false&&product.show_telegram===true?"selected":""}>Telegram</option></select></label><label><input name="featured" type="checkbox" ${product.featured?"checked":""}> Nổi bật</label></div><button class="btn" type="submit">Lưu sản phẩm</button></form>`;
  $("#close-editor").onclick = () => { $("#editor").hidden = true; };
  $("#product-form").onsubmit = async (event) => {
    event.preventDefault(); const form = new FormData(event.currentTarget); const data = Object.fromEntries(form);
    for (const key of ["price_vnd","cost_vnd","direct_cost_vnd","markup_percent","quantity_limit","manual_concurrency_limit","sort_order"]) data[key] = Number(data[key]);
    data.customer_fields = form.getAll("customer_field");
    data.promo_price_vnd = data.promo_price_vnd === "" ? null : Number(data.promo_price_vnd);
    data.show_website = data.channel !== "TELEGRAM"; data.show_telegram = data.channel !== "WEBSITE"; delete data.channel; data.featured = form.has("featured");
    if (data.category_key === "") data.category_key = null; if (data.image_url === "") data.image_url = null; if (data.source_product_key === "") data.source_product_key = null;
    if (edit) { data.id = product.id; data.source_type = product.source_type; }
    try { await api("/api/admin/products", { method: "POST", headers: { "idempotency-key": crypto.randomUUID() }, body: JSON.stringify(data) }); status("Đã lưu sản phẩm vào catalog dùng chung."); await refresh(); }
    catch (error) { status(error.message === "supplier_unverified" ? "Supplier API chưa được xác minh; product mapping chưa thể lưu/publish." : `Không lưu được: ${error.message}`, true); }
  };
}

function categoriesView() {
  const rows = state.categories.map(c=>`<tr><td>${esc(c.category_key)}</td><td>${esc(c.title_vi)}</td><td>${esc(c.title_en)}</td><td>${c.markup_percent===null||c.markup_percent===undefined?"Theo sản phẩm":`${esc(c.markup_percent)}%`}${Number(c.markup_fixed_vnd||0)?` + ${money(c.markup_fixed_vnd)}`:""}${c.fixed_price_vnd?` · giá cố định ${money(c.fixed_price_vnd)}`:""}</td><td>${c.active?"Hoạt động":"Ẩn"}</td><td><button class="btn secondary" data-category-edit="${esc(c.category_key)}">Sửa</button> <button class="btn secondary" data-category-state="${esc(c.category_key)}">${c.active?"Ẩn":"Khôi phục"}</button></td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Quản lý danh mục</h2><p>Tạo, sửa, ẩn/khôi phục; phần trăm trống dùng markup từng sản phẩm, sau đó cộng khoản cố định. Giá bán cố định sẽ ưu tiên công thức markup cho sản phẩm supplier đã gán danh mục.</p></div></div><form id="category-form" class="form-grid"><label class="field">Key<input name="category_key" required pattern="[a-z0-9][a-z0-9_-]{0,59}"></label><label class="field">Tên tiếng Việt<input name="title_vi" required maxlength="120"></label><label class="field">Tên tiếng Anh<input name="title_en" required maxlength="120"></label><label class="field">Thứ tự<input name="sort_order" type="number" value="0"></label><label class="field">Markup % (trống = theo sản phẩm)<input name="markup_percent" type="number" min="0" max="500" step="0.01"></label><label class="field">Cộng giá cố định VND<input name="markup_fixed_vnd" type="number" min="0" step="1" value="0"></label><label class="field">Giá bán cố định VND (tùy chọn)<input name="fixed_price_vnd" type="number" min="1" step="1"></label><label class="field">Trạng thái<select name="active"><option value="true">Hoạt động</option><option value="false">Ẩn</option></select></label><button class="btn" type="submit">Lưu danh mục</button></form></section><section class="panel"><div class="table-wrap"><table><thead><tr><th>Key</th><th>Tiếng Việt</th><th>English</th><th>Định giá supplier</th><th>Trạng thái</th><th></th></tr></thead><tbody>${rows||"<tr><td colspan='6'>Chưa có danh mục.</td></tr>"}</tbody></table></div></section>`;
}

function orderRows(orders) {
  return orders.map(order => {
    const items = (order.items || []).map(item =>
      `<li>${esc(item.title || item.sku)} · ${esc(item.sku)} × ${Number(item.quantity)} · ${money(item.unit_price_vnd)}/đv</li>`).join("");
    return `<tr><td><code>${esc(order.id)}</code></td><td>${esc(order.state)}</td><td>${esc(order.sales_channel)}</td><td>${money(order.amount_vnd)}</td><td>${esc(new Date(order.created_at).toLocaleString("vi-VN"))}</td><td><details><summary>Chi tiết đơn</summary><p>Ghi nhận thanh toán: ${order.paid_at ? esc(new Date(order.paid_at).toLocaleString("vi-VN")) : "Chưa ghi nhận"}</p><ul>${items}</ul></details></td></tr>`;
  }).join("") || "<tr><td colspan='6'>Không có đơn hàng phù hợp.</td></tr>";
}

function filterOrders(orders, query, status) {
  const keyword = query.trim().toLocaleLowerCase("vi");
  return orders.filter(order => {
    if (status && order.state !== status) return false;
    return [order.id, ...(order.items || []).flatMap(item => [item.sku, item.title])]
      .some(value => String(value || "").toLocaleLowerCase("vi").includes(keyword));
  });
}

function orderStateOptions() {
  return [...new Set(state.orders.map(order => order.state).filter(Boolean))].sort()
    .map(value => `<option value="${esc(value)}">${esc(value)}</option>`).join("");
}

function ordersView() {
  const rows = orderRows(state.orders);
  const jobs=state.fulfillmentJobs.map(job=>`<tr><td><code>${esc(job.order_id)}</code></td><td>${esc(job.source_type||"—")}</td><td>${esc(job.fulfillment_state||"—")} · ${Number(job.fulfillment_attempts||0)}</td><td>${esc(job.supplier_state||"—")} · ${Number(job.supplier_attempts||0)}</td><td>${esc(job.delivery_state||"—")} · ${Number(job.delivery_attempts||0)}</td><td>${job.delivery_next_attempt_at?esc(new Date(job.delivery_next_attempt_at).toLocaleString("vi-VN")):"—"}</td><td>${esc(job.delivery_error_code||"—")}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Lịch sử đơn hàng</h2><p>Không có email, token truy cập hoặc thông tin giao hàng trong danh sách Admin.</p></div></div><div class="table-wrap"><table><thead><tr><th>Mã đơn</th><th>Trạng thái</th><th>Kênh</th><th>Tổng</th><th>Tạo lúc</th><th>Sản phẩm</th></tr></thead><tbody>${rows||"<tr><td colspan='6'>Chưa có đơn hàng.</td></tr>"}</tbody></table></div></section><section class="panel"><div class="panel-head"><div><h2>Fulfillment & delivery outbox</h2><p>Trạng thái, lần thử tiếp theo và mã lỗi an toàn; không hiển thị payload giao hàng.</p></div></div><div class="table-wrap"><table><thead><tr><th>Mã đơn</th><th>Nguồn</th><th>Fulfillment · lần thử</th><th>Supplier · lần thử</th><th>Delivery · lần thử</th><th>Thử tiếp theo</th><th>Mã lỗi</th></tr></thead><tbody>${jobs||"<tr><td colspan='7'>Chưa có job fulfillment.</td></tr>"}</tbody></table></div></section>`;
}

function manualServicesView() {
  const actions = {
    waiting_owner: [["accepted", "Tiếp nhận"], ["rejected", "Từ chối"], ["review", "Cần xem xét"]],
    accepted: [["processing", "Đang xử lý"], ["rejected", "Từ chối"], ["refund_requested", "Ghi nhận yêu cầu hoàn tiền"]],
    owner_processing: [["processing", "Đang xử lý"], ["awaiting_customer", "Yêu cầu bổ sung"], ["completed", "Hoàn thành"], ["rejected", "Từ chối"], ["refund_requested", "Ghi nhận yêu cầu hoàn tiền"]],
    processing: [["awaiting_customer", "Yêu cầu bổ sung"], ["completed", "Hoàn thành"], ["rejected", "Từ chối"], ["refund_requested", "Ghi nhận yêu cầu hoàn tiền"]],
    awaiting_customer: [["processing", "Tiếp tục xử lý"], ["completed", "Hoàn thành"], ["rejected", "Từ chối"], ["refund_requested", "Ghi nhận yêu cầu hoàn tiền"]],
    completed: [["refund_requested", "Ghi nhận yêu cầu hoàn tiền"]],
    rejected: [["refund_requested", "Ghi nhận yêu cầu hoàn tiền"]],
    refund_requested: [["refund_approved", "Owner duyệt yêu cầu"], ["refund_declined", "Từ chối yêu cầu"]],
    review: [["processing", "Tiếp tục xử lý"], ["rejected", "Từ chối"], ["refund_requested", "Ghi nhận yêu cầu hoàn tiền"]],
  };
  const rows = state.manualJobs.map(job => `<tr><td><code>${esc(job.order_id)}</code></td><td><span class="pill gold">${esc(job.state)}</span>${job.resolution_state?`<small style="display:block">Yêu cầu: ${esc(job.resolution_state)}</small>`:""}</td><td>${esc(job.order_state)}</td><td>${esc(job.sales_channel)}</td><td>${money(job.amount_vnd)}</td><td>${(job.items||[]).map(i=>`${esc(i.title)} · ${esc(i.sku)} × ${Number(i.quantity)}<small style="display:block">Đang xử lý ${Number(i.active_count||0)} / ${Number(i.concurrency_limit||5)} · cần khách: ${esc((i.required_customer_fields||[]).join(", ")||"không yêu cầu thêm")}</small>`).join("<br>")}</td><td>${(actions[job.state]||[]).map(([next,label])=>`<button class="btn secondary" data-manual-state="${esc(job.order_id)}" data-next="${next}">${label}</button>`).join(" ")||"—"}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Owner xử lý dịch vụ riêng</h2><p>Không có thông tin khách được hiển thị trong hàng đợi. Thay đổi trạng thái được audit và thông báo cho khách Telegram. Duyệt yêu cầu hoàn tiền chỉ ghi quyết định owner; không tự chuyển tiền hoặc sửa ledger.</p></div><button class="btn secondary" id="manual-refresh">Làm mới</button></div><div class="table-wrap"><table><thead><tr><th>Mã đơn</th><th>Hàng đợi</th><th>Đơn hàng</th><th>Kênh</th><th>Tổng</th><th>Dịch vụ / capacity</th><th>Owner</th></tr></thead><tbody>${rows||"<tr><td colspan='7'>Không có yêu cầu dịch vụ thủ công.</td></tr>"}</tbody></table></div></section>`;
}

function supplierView() {
  return `${supplierProfilesView()}${hitMeowView()}`;
}

function supplierProfilesView() {
  return `<section class="panel"><details><summary>Thêm nhà cung cấp</summary>
    <form id="supplier-profile-form" class="form-grid" autocomplete="off">
      <label class="field">Tên nhà cung cấp<input name="name" required maxlength="80"></label>
      <label class="field">URL API (HTTPS)<input name="base_url" type="url" required maxlength="512" placeholder="https://canboso.com"></label>
      <label class="field">API key<input name="api_key" type="password" required maxlength="1000" autocomplete="new-password"></label>
      <label class="field" id="supplier-adapter-field" hidden>Adapter<select name="adapter"><option value="UNSUPPORTED">Chờ hỗ trợ</option><option value="CANBOSO_BUYER">CanBoSo Buyer API</option></select></label>
      <button class="btn" type="submit">Lưu nhà cung cấp</button>
      <button class="btn secondary" type="button" id="supplier-profile-cancel" hidden>Hủy chỉnh sửa</button>
    </form><p id="supplier-profile-status" role="status"></p>
    </details><h3>Hồ sơ đã lưu</h3><div id="supplier-profile-list" aria-live="polite"></div><div id="supplier-profile-preview" aria-live="polite"></div></section>`;
}

async function loadSupplierProfiles(list, onEdit, onArchive) {
  try {
    const { profiles } = await api("/api/admin/supplier/profiles");
    list.innerHTML = profiles.length
      ? `<ul>${profiles.map((profile, index) => `<li><strong>${esc(profile.name)}</strong> · ${esc(profile.base_url)} · ${esc(profile.adapter || "UNSUPPORTED")} · ${profile.archived_at ? "Đã lưu trữ" : `Chờ liên kết <button type="button" class="btn secondary" data-profile-edit="${index}">Sửa</button> <button type="button" class="btn secondary" data-profile-archive="${index}">Lưu trữ</button>`}</li>`).join("")}</ul>`
      : "<p>Chưa có hồ sơ nhà cung cấp.</p>";
    list.querySelectorAll("[data-profile-edit]").forEach(button => {
      button.onclick = () => onEdit(profiles[Number(button.dataset.profileEdit)]);
    });
    list.querySelectorAll("[data-profile-archive]").forEach(button => {
      button.onclick = () => onArchive(profiles[Number(button.dataset.profileArchive)]);
    });
    profiles.forEach((profile, index) => {
      if (profile.archived_at || profile.adapter !== "CANBOSO_BUYER") return;
      const row = list.querySelectorAll("li")[index];
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn secondary";
      button.textContent = "Đọc ví và xem trước danh mục";
      button.onclick = () => previewSupplierProfile(profile, button);
      row.append(" ", button);
    });
  } catch { list.textContent = "Chưa tải được hồ sơ nhà cung cấp."; }
}

async function previewSupplierProfile(profile, button) {
  const result = $("#supplier-profile-preview");
  button.disabled = true;
  result.textContent = "Đang xác thực Buyer API…";
  try {
    const path = `/api/admin/supplier/profiles/${encodeURIComponent(profile.id)}`;
    const { data: wallet } = await api(`${path}/balance`, { method: "POST" });
    result.textContent = `Số dư Buyer API: ${wallet.balance} ${wallet.currency}. Đang đọc danh mục…`;
    const { data: products } = await api(`${path}/products`, { method: "POST" });
    if (!result.isConnected) return;
    const rows = products.map(product => `<tr><td>${esc(product.product_id)}</td><td>${esc(product.title)}</td><td>${money(product.cost_vnd)}</td><td>${esc(product.stock ?? "Chưa rõ")}</td></tr>`).join("");
    result.innerHTML = `<p>Số dư Buyer API: ${esc(wallet.balance)} ${esc(wallet.currency)}${wallet.currency === "VND" && wallet.balance < 200000 ? " · dưới 200.000 ₫" : ""}.</p><p>Đối chiếu số dư và tài khoản trong @Premikey_bot. Danh mục này chưa được nhập vào kho.</p><div class="table-wrap"><table><thead><tr><th>Mã</th><th>Sản phẩm</th><th>Giá nhập</th><th>Tồn</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  } catch (error) {
    result.textContent = `Chưa hoàn tất đọc Buyer API: ${error.message}`;
  } finally { button.disabled = false; }
}

function bindSupplierProfiles(form) {
  const list = $("#supplier-profile-list");
  const status = $("#supplier-profile-status");
  const button = form.querySelector("button");
  const cancel = $("#supplier-profile-cancel");
  const adapterField = $("#supplier-adapter-field");
  let editing = null;
  const reset = () => {
    form.reset();
    editing = null;
    form.elements.api_key.required = true;
    adapterField.hidden = cancel.hidden = true;
  };
  cancel.onclick = reset;
  const reload = () => loadSupplierProfiles(list, profile => {
    editing = profile.id;
    form.closest("details").open = true;
    form.elements.name.value = profile.name;
    form.elements.base_url.value = profile.base_url;
    form.elements.adapter.value = profile.adapter || "UNSUPPORTED";
    form.elements.api_key.value = "";
    form.elements.api_key.required = false;
    adapterField.hidden = cancel.hidden = false;
    form.elements.name.focus();
  }, async profile => {
    if (!window.confirm(`Lưu trữ nhà cung cấp ${profile.name}?`)) return;
    try {
      await api("/api/admin/supplier/profiles", {
        method: "PATCH", body: JSON.stringify({ ...profile, archive: true }),
      });
      if (editing === profile.id) reset();
      await reload();
    } catch { status.textContent = "Chưa lưu trữ được nhà cung cấp."; }
  });
  reload();
  form.addEventListener("submit", async event => {
    event.preventDefault();
    button.disabled = true;
    try {
      await api("/api/admin/supplier/profiles", {
        method: editing ? "PATCH" : "POST",
        body: JSON.stringify({ ...Object.fromEntries(new FormData(form)), ...(editing ? { id: editing } : {}) }),
      });
      reset();
      status.textContent = "Đã lưu hồ sơ và key mã hóa. Hồ sơ chưa được kích hoạt để đồng bộ.";
      await reload();
    } catch {
      status.textContent = "Chưa lưu được. Khi đổi URL, hãy nhập key mới cho URL đó.";
    } finally { button.disabled = false; }
  });
}

function hitMeowView() {
  return '<section class="panel"><h2>HitMeow · CanBoSo Buyer API</h2><p>Chỉ GET catalog và balance sau khi đã xác minh độc lập đúng ví đại lý. Purchase luôn bị khóa; sản phẩm mới vào bản nháp.</p><button class="btn" id="supplier-refresh">Kiểm tra và đồng bộ catalog read-only</button> <button class="btn secondary" id="supplier-connectivity">Kiểm tra kết nối Worker</button><p id="supplier-connectivity-result" role="status"></p><div id="supplier-result" aria-live="polite"></div></section>';
}

async function checkSupplierConnectivity(event) {
  const button = event.currentTarget;
  const result = $("#supplier-connectivity-result");
  button.disabled = true;
  result.textContent = "Đang kiểm tra kết nối không kèm API key…";
  try {
    const { probes } = await api("/api/admin/supplier/connectivity", { method: "POST" });
    result.textContent = probes.map(probe =>
      `${probe.resource}: ${probe.status}${probe.http_status ? " · HTTP " + probe.http_status : ""} (${probe.elapsed_ms} ms)`)
      .join(" · ");
  } catch (error) {
    result.textContent = `Không kiểm tra được kết nối: ${error.message}`;
  } finally { button.disabled = false; }
}

async function refreshSupplier(event) {
  const button = event.currentTarget;
  const result = $("#supplier-result");
  button.disabled = true;
  result.textContent = "Đang ghi nhận lần kiểm tra MOCK…";
  try {
    const sync = await api("/api/admin/supplier/sync", { method: "POST", headers: { "idempotency-key": crypto.randomUUID() } });
    const state = await api("/api/admin/supplier/status");
    const history = await api("/api/admin/supplier/sync-history");
    if (!result.isConnected) return;
    const doc = state.contract?.documentation || "https://canboso.com/api/swagger/";
    const runs = (history.runs || []).map(run => `<tr><td>${esc(new Date(run.started_at).toLocaleString("vi-VN"))}</td><td>${esc(run.mode)}</td><td>${esc(run.status)}</td><td>${Number(run.received_count || 0)}</td><td>${Number(run.cost_changed_count || 0)}</td><td>${Number(run.price_changed_count || 0)}</td><td>${Number(run.stock_changed_count || 0)}</td><td>${esc(run.error_code || "—")}</td></tr>`).join("");
    if (state.state === "READ_ONLY_VERIFIED") {
      const [wallet, catalog] = await Promise.all([api("/api/admin/supplier/balance"), api("/api/admin/supplier/products")]);
      const balance = new Intl.NumberFormat("vi-VN", { style: "currency", currency: wallet.currency }).format(wallet.balance);
      const items = catalog.products || [];
      const productRows = items.map(item => `<tr><td>${esc(item.product_id)}</td><td>${esc(item.title)}</td><td>${esc(item.product_type || "chưa rõ")} · ${esc(item.duration_label || "không có")}</td><td>${money(item.cost_vnd)}</td><td>${item.stock ?? "Chưa rõ"}</td><td>${item.automatic_purchase_supported ? "Yêu cầu nhận dạng · purchase khóa" : "Owner review · purchase khóa"}</td></tr>`).join("");
      result.innerHTML = `<p><strong>${esc(sync.status || "synchronized")}</strong> · đã đọc ${Number(sync.received_count || 0)} sản phẩm.</p><p>Số dư Buyer API: ${esc(balance)}${wallet.low_balance_warning ? " · Cảnh báo dưới 200.000 ₫" : ""}</p><p>Sản phẩm mới luôn ở bản nháp; purchase luôn tắt.</p><p><a href="${esc(doc)}" target="_blank" rel="noopener noreferrer">Tài liệu API chính thức</a></p><div class="table-wrap"><table><thead><tr><th>Mã nguồn</th><th>Sản phẩm</th><th>Loại · thời hạn</th><th>Giá vốn</th><th>Tồn</th><th>Kiểm tra contract</th></tr></thead><tbody>${productRows || "<tr><td colspan='6'>Danh mục trống.</td></tr>"}</tbody></table></div><h3>Lịch sử đồng bộ</h3><div class="table-wrap"><table><thead><tr><th>Thời điểm</th><th>Chế độ</th><th>Kết quả</th><th>Sản phẩm</th><th>Đổi vốn</th><th>Đổi giá</th><th>Đổi tồn</th><th>Mã lỗi</th></tr></thead><tbody>${runs || "<tr><td colspan='8'>Chưa có lần kiểm tra.</td></tr>"}</tbody></table></div>`;
    } else {
      result.innerHTML = `<p><strong>${esc(sync.status || state.state || "BLOCKED_WALLET_VERIFICATION")}</strong></p><p>Chưa có xác nhận độc lập rằng Buyer API key hiện tại thuộc đúng ví đại lý HitMeow. Lần kiểm tra này không gọi upstream và không gửi khóa.</p><p><a href="${esc(doc)}" target="_blank" rel="noopener noreferrer">Tài liệu API chính thức</a></p><p>MOCK · checkout tắt · không có lệnh mua hàng.</p><h3>Lịch sử đồng bộ an toàn</h3><div class="table-wrap"><table><thead><tr><th>Thời điểm</th><th>Chế độ</th><th>Kết quả</th><th>Sản phẩm</th><th>Đổi vốn</th><th>Đổi giá</th><th>Đổi tồn</th><th>Mã lỗi</th></tr></thead><tbody>${runs || "<tr><td colspan='8'>Chưa có lần kiểm tra.</td></tr>"}</tbody></table></div>`;
    }
  } catch (error) {
    if (result.isConnected) result.innerHTML = `<p><strong>${esc(error.message || "supplier_unavailable")}</strong></p><p>Không hiển thị credential, balance hay dữ liệu upstream trong log.</p>`;
  } finally {
    button.disabled = false;
  }
}

function financeView() {
  const typeLabels = { customer_payment: "Thanh toán khách", mock_supplier_cost: "Giá vốn supplier MOCK", mock_inventory_cost: "Giá vốn kho MOCK", mock_manual_service_cost: "Chi phí dịch vụ MOCK", refund: "Hoàn tiền", compensation: "Bồi thường" };
  const rows = state.ledger.map(entry => {
    const amount = entry.currency === "XTR" ? `${Number(entry.amount_xtr || 0)} XTR` : money(entry.amount_vnd);
    return `<tr><td>${esc(new Date(entry.created_at).toLocaleString("vi-VN"))}</td><td><span class="pill gold">${esc(typeLabels[entry.entry_type] || entry.entry_type)}</span></td><td>${esc(entry.order_id || "—")}</td><td>${amount}</td><td>${esc(entry.currency || "VND")}</td></tr>`;
  }).join("");
  const prices = state.starsPrices.map(item => `<tr><td><code>${esc(item.sku)}</code></td><td>${esc(item.title)}</td><td>${item.active && item.publication_state === "published" ? "Đang hiển thị" : "Ẩn / bản nháp"}</td><td><label class="field"><span>Giá XTR</span><input data-stars-price="${esc(item.product_id)}" type="number" min="1" max="1000000000" step="1" value="${item.amount_stars ?? ""}" placeholder="Chưa cấu hình" aria-label="Giá Stars XTR ${esc(item.sku)}"></label></td><td><button class="btn secondary" data-save-stars-price="${esc(item.product_id)}">Lưu giá XTR</button></td></tr>`).join("");
  const refunds = state.starsRefunds.map(item => {
    const review = item.state === "requested" ? `<button class="btn secondary" data-stars-refund="${esc(item.id)}" data-decision="approve">Duyệt</button> <button class="btn warn" data-stars-refund="${esc(item.id)}" data-decision="decline">Từ chối</button>` : "";
    const reconcile = state.canReconcileStarsRefunds && ["sending", "needs_review"].includes(item.state)
      ? `<button class="btn secondary" data-stars-refund-reconcile="${esc(item.id)}" data-decision="confirmed_refunded">Xác nhận đã hoàn bên ngoài</button> <button class="btn warn" data-stars-refund-reconcile="${esc(item.id)}" data-decision="unresolved">Giữ chờ đối soát</button>` : "";
    return `<tr><td><code>${esc(item.order_id || "—")}</code></td><td>${Number(item.amount)} ${esc(item.currency)}</td><td>${esc(item.state)}</td><td>${esc(item.reason || "—")}</td><td>${review || reconcile || "—"}</td></tr>`;
  }).join("");
  const reconciliations = state.sepayEvents.map(item => `<tr><td>${esc(item.transaction_id)}</td><td>${esc(item.reason)}</td><td>${esc(item.reference || "—")}</td><td>${money(item.amount_vnd)}</td><td>${esc(item.account_last4 ? `•••• ${item.account_last4}` : "—")}</td><td>${item.manual_match_allowed && state.canReconcileSePay ? `<label class="field"><span>Order UUID</span><input data-sepay-order="${esc(item.transaction_id)}" maxlength="36" placeholder="Order UUID"></label> <button class="btn secondary" data-sepay-match="${esc(item.transaction_id)}">Đối soát</button>` : "Chỉ xem"}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Financial Ledger · đọc từ backend</h2><p>Tối đa 100 bút toán. Stars dùng số XTR riêng; không chuyển đổi từ VND. MOCK hiện tại không xác nhận giao dịch thật.</p></div><button class="btn secondary" id="ledger-refresh">Làm mới</button></div><div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>Loại bút toán</th><th>Mã đơn</th><th>Số tiền</th><th>Tiền tệ</th></tr></thead><tbody>${rows || "<tr><td colspan='5'>Chưa có bút toán.</td></tr>"}</tbody></table></div></section>
    <section class="panel"><div class="panel-head"><div><h2>Giá Telegram Stars (XTR)</h2><p>Owner tự đặt giá theo XTR cho từng sản phẩm. Giá trống nghĩa là chưa thể thanh toán; không có tỷ giá thương mại mặc định. Invoice đang bị khóa.</p></div></div><div class="table-wrap"><table><thead><tr><th>SKU</th><th>Sản phẩm</th><th>Trạng thái</th><th>Giá XTR</th><th></th></tr></thead><tbody>${prices || "<tr><td colspan='5'>Chưa có sản phẩm Telegram.</td></tr>"}</tbody></table></div></section>
    <section class="panel"><div class="panel-head"><div><h2>Yêu cầu refund Stars</h2><p>Provider refund bị khóa. Owner reconciliation chỉ ghi nhận kết quả đã xác minh bên ngoài; không gọi Telegram và không tạo refund tự động.</p></div></div><div class="table-wrap"><table><thead><tr><th>Đơn</th><th>Khoản</th><th>Trạng thái</th><th>Lý do</th><th>Owner</th></tr></thead><tbody>${refunds || "<tr><td colspan='5'>Chưa có yêu cầu.</td></tr>"}</tbody></table></div></section>
    <section class="panel"><div class="panel-head"><div><h2>SePay OCB · hàng chờ đối soát</h2><p>Chỉ cho phép ghép thủ công ở SANDBOX khi checkout vẫn tắt và nhà cung cấp vẫn MOCK. Staging hiện MOCK; không ghi nhận thanh toán mới.</p></div></div><div class="table-wrap"><table><thead><tr><th>Transaction</th><th>Lý do</th><th>Reference</th><th>Số tiền</th><th>Tài khoản</th><th>Tác vụ</th></tr></thead><tbody>${reconciliations || "<tr><td colspan='6'>Không có event đang chờ.</td></tr>"}</tbody></table></div></section>`;
}

function inventoryView() {
  const rows=state.inventory.map(p=>`<tr><td><code>${esc(p.sku)}</code></td><td>${esc(p.title)}</td><td>${Number(p.stock_on_hand||0)}</td><td>${Number(p.stock_reserved||0)}</td><td><b>${Number(p.available_stock||0)}</b></td><td>${new Date(p.updated_at).toLocaleString("vi-VN")}</td></tr>`).join("");
  const batches=state.inventoryBatches.map(b=>`<tr><td><code>${esc(b.sku)}</code></td><td>${esc(b.title)}</td><td>${money(b.unit_cost_vnd)}</td><td>${esc(b.state)}</td><td>${Number(b.available_count||0)} / ${Number(b.reserved_count||0)} / ${Number(b.delivered_count||0)} / ${Number(b.quarantined_count||0)}</td><td>${b.expires_at?esc(new Date(b.expires_at).toLocaleString("vi-VN")):"Không hết hạn"}</td><td>${esc(new Date(b.created_at).toLocaleString("vi-VN"))}</td></tr>`).join("");
  const products=state.inventory.map(p=>`<option value="${esc(p.id)}">${esc(p.sku)} · ${esc(p.title)}</option>`).join("");
  const units=state.inventoryUnits.map(u=>`<tr><td><code>${esc(u.sku)}</code></td><td><code>${esc(u.id)}</code></td><td>${esc(u.state)}</td><td>${u.expires_at?esc(new Date(u.expires_at).toLocaleString("vi-VN")):"Không hết hạn"}</td><td>${["available","quarantined"].includes(u.state)?`<button class="btn secondary" data-inventory-unit="${esc(u.id)}" data-quarantine="${u.state==="available"}">${u.state==="available"?"Cách ly":"Khôi phục"}</button>`:"—"}</td></tr>`).join("");
  const movements=state.inventoryMovements.map(m=>`<tr><td>${esc(m.sku)}</td><td>${esc(m.movement_type)}</td><td><code>${esc(m.unit_id||"—")}</code></td><td><code>${esc(m.batch_id||"—")}</code></td><td><code>${esc(m.order_id||"—")}</code></td><td>${esc(m.actor_telegram_id||"—")}</td><td>${esc(new Date(m.created_at).toLocaleString("vi-VN"))}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Tồn kho riêng · payload được mã hóa</h2><p>Nhập thủ công từng mã hoặc import CSV/XLSX một cột <code>payload</code>/<code>code</code>; tối đa 250 mã, 4 KB mỗi mã. Preview chỉ trả số lượng; payload được mã hóa trước khi lưu và không ghi vào log.</p></div><button class="btn secondary" id="inventory-refresh">Làm mới</button></div><div class="table-wrap"><table><thead><tr><th>SKU</th><th>Sản phẩm</th><th>Trong kho</th><th>Đã giữ</th><th>Khả dụng</th><th>Cập nhật</th></tr></thead><tbody>${rows||"<tr><td colspan='6'>Chưa có sản phẩm kho riêng.</td></tr>"}</tbody></table></div></section>
    <section class="panel"><h3>Nhập lô kho nội bộ</h3><form id="inventory-import-form" class="form-grid"><label class="field">Sản phẩm kho<select name="product_id" required><option value="">Chọn sản phẩm</option>${products}</select></label><label class="field">Giá vốn mỗi đơn vị (VND)<input name="cost_vnd" type="number" min="0" step="1" required value="0"></label><label class="field">Hết hạn (tùy chọn)<input name="expires_at" type="datetime-local"></label><label class="field">Tệp CSV/XLSX<input name="file" type="file" accept=".csv,.xlsx"></label><label class="field">Hoặc dán mã thủ công, mỗi dòng một mã<textarea name="manual_payloads" rows="5" maxlength="1100000" placeholder="Chỉ nhập mã hàng được phép phân phối"></textarea></label><div class="checks"><button class="btn secondary" type="button" id="inventory-preview">Xem trước</button><button class="btn" type="button" id="inventory-import" disabled>Nhập lô đã xem trước</button></div><p id="inventory-preview-result" role="status" aria-live="polite"></p></form></section>
    <section class="panel"><h3>Lịch sử lô</h3><div class="table-wrap"><table><thead><tr><th>SKU</th><th>Sản phẩm</th><th>Giá vốn/đv</th><th>Trạng thái</th><th>Khả dụng / giữ / giao / cách ly</th><th>Hết hạn</th><th>Nhập lúc</th></tr></thead><tbody>${batches||"<tr><td colspan='7'>Chưa có lô.</td></tr>"}</tbody></table></div></section><section class="panel"><h3>Đơn vị kho · không hiển thị payload</h3><div class="table-wrap"><table><thead><tr><th>SKU</th><th>Unit ID</th><th>Trạng thái</th><th>Hết hạn</th><th>Thao tác</th></tr></thead><tbody>${units||"<tr><td colspan='5'>Chưa có đơn vị kho.</td></tr>"}</tbody></table></div></section><section class="panel"><h3>Lịch sử movement kho</h3><div class="table-wrap"><table><thead><tr><th>SKU</th><th>Thao tác</th><th>Unit ID</th><th>Batch ID</th><th>Order ID</th><th>Owner</th><th>Thời gian</th></tr></thead><tbody>${movements||"<tr><td colspan='7'>Chưa có movement.</td></tr>"}</tbody></table></div></section>`;
}

function auditView() {
  const rows=state.audit.map(entry=>`<tr><td>${new Date(entry.created_at).toLocaleString("vi-VN")}</td><td><code>${esc(entry.sku)}</code></td><td>${esc(entry.title)}</td><td>${esc(entry.action)}</td><td>${esc(entry.source_type)}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Product audit log</h2><p>Tối đa 200 thay đổi sản phẩm gần nhất. Chỉ đọc; không chứa thông tin khách hàng hay payload giao hàng.</p></div></div><div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>SKU</th><th>Sản phẩm</th><th>Thao tác</th><th>Nguồn</th></tr></thead><tbody>${rows||"<tr><td colspan='5'>Chưa có thay đổi được ghi nhận.</td></tr>"}</tbody></table></div></section>`;
}

let renderGeneration = 0;

async function render() {
  const generation = ++renderGeneration;
  const view = state.view;
  $("#page-title").textContent = labels[view];
  document.querySelectorAll(".nav-item").forEach(button => {
    const current = button.dataset.view === view;
    button.classList.toggle("active", current);
    button.setAttribute("aria-pressed", String(current));
  });
  const panel = $("#view");
  panel.innerHTML = '<p role="status">Đang tải dữ liệu…</p>';
  status("Đang tải dữ liệu từ backend…");
  try {
    await load(view);
    if (generation !== renderGeneration) return;
    const views = { overview: overviewView, products: productsView, categories: categoriesView, orders: ordersView, manual: manualServicesView, audit: auditView, inventory: inventoryView, finance: financeView, supplier: supplierView };
    $("#view").innerHTML = views[view]();
    status("");
    bind();
  }
  catch (error) {
    if (generation !== renderGeneration) return;
    $("#view").innerHTML = `<section class="panel"><h2>Dữ liệu chưa khả dụng</h2><p>${esc(error.message)}</p><p>Worker/API hoặc migration Admin chưa sẵn sàng.</p></section>`;
    status("Không tải được dữ liệu Admin.", true);
  }
}
function bind() {
  const supplierProfileForm = $("#supplier-profile-form");
  if (supplierProfileForm) bindSupplierProfiles(supplierProfileForm);
    if (state.view === "orders") {
      const table = $("#view table");
      table.insertAdjacentHTML("beforebegin", `<div class="form-grid"><label class="field">Tìm trong 100 đơn gần nhất<input id="order-search" type="search" placeholder="Mã đơn, SKU hoặc tên sản phẩm"></label><label class="field">Trạng thái<select id="order-state-filter"><option value="">Tất cả</option>${orderStateOptions()}</select></label></div>`);
      const search = $("#order-search"), filter = $("#order-state-filter");
      const update = () => { table.tBodies[0].innerHTML = orderRows(filterOrders(state.orders, search.value, filter.value)); };
      search.addEventListener("input", update);
      filter.addEventListener("change", update);
    }
  $("#supplier-refresh")?.addEventListener("click", refreshSupplier);
  $("#supplier-connectivity")?.addEventListener("click", checkSupplierConnectivity);
  $("#overview-orders")?.addEventListener("click", () => openView("orders"));
  $("#new-product")?.addEventListener("click",()=>productForm());
  document.querySelectorAll("[data-edit]").forEach(b=>b.addEventListener("click",()=>productForm(state.products.find(p=>p.id===b.dataset.edit))));
  document.querySelectorAll("[data-copy]").forEach(b=>b.addEventListener("click",()=>{const product={...state.products.find(p=>p.id===b.dataset.copy)};delete product.id;product.sku=`${product.sku}-COPY`.slice(0,80);product.publication_state="draft";productForm(product)}));
  document.querySelectorAll("[data-state]").forEach(b=>b.addEventListener("click",async()=>{try{await api(`/api/admin/products/${b.dataset.state}/state`,{method:"POST",headers:{"idempotency-key":crypto.randomUUID()},body:JSON.stringify({state:b.dataset.next})});await refresh()}catch(e){status(`Không đổi được trạng thái: ${e.message}`,true)}}));
  $("#category-form")?.addEventListener("submit",async e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.currentTarget));d.sort_order=Number(d.sort_order);d.markup_percent=d.markup_percent===""?null:Number(d.markup_percent);d.markup_fixed_vnd=Number(d.markup_fixed_vnd||0);d.fixed_price_vnd=d.fixed_price_vnd===""?null:Number(d.fixed_price_vnd);d.active=d.active==="true";try{await api("/api/admin/categories",{method:"PUT",body:JSON.stringify(d)});await refresh()}catch(error){status(`Không lưu được danh mục: ${error.message}`,true)}});
  document.querySelectorAll("[data-category-edit]").forEach(button=>button.addEventListener("click",()=>{const c=state.categories.find(item=>item.category_key===button.dataset.categoryEdit);if(!c)return;const form=$("#category-form");for(const key of ["category_key","title_vi","title_en","sort_order","active","markup_percent","markup_fixed_vnd","fixed_price_vnd"])form.elements[key].value=c[key]===null||c[key]===undefined?"":String(c[key]);form.scrollIntoView({behavior:"smooth",block:"center"})}));
  document.querySelectorAll("[data-category-state]").forEach(button=>button.addEventListener("click",async()=>{const c=state.categories.find(item=>item.category_key===button.dataset.categoryState);if(!c)return;try{await api("/api/admin/categories",{method:"PUT",body:JSON.stringify({...c,active:!c.active})});await refresh()}catch(error){status(`Không cập nhật được danh mục: ${error.message}`,true)}}));
  $("#manual-refresh")?.addEventListener("click",refresh);
  $("#inventory-refresh")?.addEventListener("click",refresh);
  document.querySelectorAll("[data-inventory-unit]").forEach(button => button.addEventListener("click", async () => {
    const quarantine = button.dataset.quarantine === "true";
    try {
      await api(`/api/admin/inventory/units/${button.dataset.inventoryUnit}/${quarantine ? "quarantine" : "restore"}`, {
        method: "POST", headers: { "idempotency-key": crypto.randomUUID() },
      });
      status(quarantine ? "Đã cách ly đơn vị kho." : "Đã khôi phục đơn vị kho."); await refresh();
    } catch (error) { status(`Không cập nhật được đơn vị kho: ${error.message}`, true); }
  }));
  const inventoryForm = $("#inventory-import-form");
  if (inventoryForm) {
    let previewStamp = "";
    const previewButton = $("#inventory-preview"), importButton = $("#inventory-import"), previewResult = $("#inventory-preview-result");
    const stamp = async () => {
      const form = new FormData(inventoryForm), file = form.get("file");
      const manual = String(form.get("manual_payloads") || "");
      const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(manual));
      const manualHash = [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2, "0")).join("");
      return JSON.stringify([form.get("product_id"), form.get("cost_vnd"), form.get("expires_at"), file?.name, file?.size, file?.lastModified, manualHash]);
    };
    const submission = () => {
      const form = new FormData(inventoryForm), file = form.get("file"), manual = String(form.get("manual_payloads") || "");
      if (file?.size && manual.trim()) throw new Error("Chọn tệp hoặc nhập mã thủ công, không dùng cả hai.");
      if (file?.size) return { body: form, manual: false };
      return { body: JSON.stringify({ product_id: form.get("product_id"), cost_vnd: form.get("cost_vnd"),
        expires_at: form.get("expires_at") || null, payloads: manual }), manual: true };
    };
    inventoryForm.addEventListener("input", () => { previewStamp = ""; importButton.disabled = true; previewResult.textContent = "Tệp hoặc thông tin thay đổi. Xem trước lại trước khi nhập."; });
    previewButton.addEventListener("click", async () => {
      previewButton.disabled = true; importButton.disabled = true; previewResult.textContent = "Đang kiểm tra tệp…";
      try {
        const request = submission();
        if (request.manual && !JSON.parse(request.body).payloads.trim()) throw new Error("Chọn tệp hoặc nhập tối thiểu một mã.");
        const result = await api(`/api/admin/inventory/${request.manual ? "manual-preview" : "preview"}`, { method: "POST", body: request.body });
        previewStamp = await stamp(); importButton.disabled = false;
        previewResult.textContent = `Nhận ${Number(result.received_count)} · mã duy nhất ${Number(result.unique_count)} · trùng trong tệp ${Number(result.duplicate_in_file)} · đã có ${Number(result.already_imported)} · sẽ nhập ${Number(result.will_import)}. Payload không được hiển thị.`;
      } catch (error) { previewStamp = ""; previewResult.textContent = `Không xem trước được: ${error.message}`; }
      finally { previewButton.disabled = false; }
    });
    importButton.addEventListener("click", async () => {
      if (!previewStamp || await stamp() !== previewStamp) { importButton.disabled = true; status("Thông tin đã đổi. Xem trước lại trước khi nhập.", true); return; }
      importButton.disabled = true; previewButton.disabled = true; previewResult.textContent = "Đang mã hóa và ghi lô kho…";
      try {
        const request = submission();
        const result = await api(`/api/admin/inventory/${request.manual ? "manual-import" : "import"}`, { method: "POST", headers: { "idempotency-key": crypto.randomUUID() }, body: request.body });
        previewStamp = ""; previewResult.textContent = `Đã nhập ${Number(result.imported_count)} / ${Number(result.received_count)} đơn vị; trùng ${Number(result.duplicate_count)}. Payload không được hiển thị.`;
        inventoryForm.reset(); await refresh();
      } catch (error) { previewResult.textContent = `Không nhập được lô: ${error.message}`; }
      finally { previewButton.disabled = false; importButton.disabled = !previewStamp; }
    });
  }
  $("#ledger-refresh")?.addEventListener("click",refresh);
  document.querySelectorAll("[data-save-stars-price]").forEach(button => button.addEventListener("click", async () => {
    const productId = button.dataset.saveStarsPrice;
    const input = document.querySelector(`[data-stars-price="${CSS.escape(productId)}"]`);
    const amount = input.value.trim() === "" ? null : Number(input.value);
    if (!(amount === null || (Number.isSafeInteger(amount) && amount >= 1 && amount <= 1000000000))) {
      status("Nhập số Stars nguyên dương, hoặc để trống để xóa giá.", true); return;
    }
    try {
      await api(`/api/admin/stars/prices/${productId}`, { method: "PUT", headers: { "idempotency-key": crypto.randomUUID() }, body: JSON.stringify({ amount_stars: amount }) });
      status("Đã lưu giá XTR riêng cho sản phẩm."); await refresh();
    } catch (error) { status(`Không lưu được giá Stars: ${error.message}`, true); }
  }));
  document.querySelectorAll("[data-stars-refund]").forEach(button => button.addEventListener("click", async () => {
    const note = prompt(button.dataset.decision === "approve" ? "Ghi chú owner khi duyệt yêu cầu Stars:" : "Lý do từ chối yêu cầu Stars:");
    if (!note?.trim()) return;
    try {
      const result = await api(`/api/admin/stars/refunds/${button.dataset.starsRefund}/review`, { method: "POST", headers: { "idempotency-key": crypto.randomUUID() }, body: JSON.stringify({ decision: button.dataset.decision, note }) });
      status(result.refund_status === "provider_disabled" ? "Đã ghi quyết định owner; refund provider vẫn tắt, chưa hoàn Stars." : "Đã ghi quyết định owner."); await refresh();
    } catch (error) { status(`Không cập nhật được yêu cầu: ${error.message}`, true); }
  }));
  document.querySelectorAll("[data-stars-refund-reconcile]").forEach(button => button.addEventListener("click", async () => {
    const confirmed = button.dataset.decision === "confirmed_refunded";
    const note = prompt(confirmed ? "Chỉ xác nhận sau khi đã đối chiếu bằng chứng refund bên ngoài:" : "Ghi chú vì sao yêu cầu vẫn cần đối soát:");
    if (!note?.trim()) return;
    try {
      const result = await api(`/api/admin/stars/refunds/${button.dataset.starsRefundReconcile}/reconcile`, {
        method: "POST", headers: { "idempotency-key": crypto.randomUUID() },
        body: JSON.stringify({ decision: button.dataset.decision, note }),
      });
      status(result.status === "refunded" ? "Đã ghi nhận kết quả refund đã xác minh; không gọi Telegram." : "Yêu cầu vẫn ở trạng thái cần owner đối soát.");
      await refresh();
    } catch (error) { status(`Không đối soát được refund: ${error.message}`, true); }
  }));
  document.querySelectorAll("[data-sepay-match]").forEach(button => button.addEventListener("click", async () => {
    const transactionId = button.dataset.sepayMatch;
    const input = document.querySelector(`[data-sepay-order="${CSS.escape(transactionId)}"]`);
    const orderId = input.value.trim();
    if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(orderId)) { status("Nhập Order UUID hợp lệ để owner đối chiếu.", true); return; }
    const note = prompt("Ghi căn cứ owner xác nhận đúng giao dịch và đơn:");
    if (!note?.trim()) return;
    try {
      await api(`/api/admin/sepay/reconciliation/${transactionId}`, { method: "POST", headers: { "idempotency-key": crypto.randomUUID() }, body: JSON.stringify({ order_id: orderId, note }) });
      status("Đã đối soát event SePay với đơn đã chọn."); await refresh();
    } catch (error) { status(`Không đối soát được: ${error.message}`, true); }
  }));
  document.querySelectorAll("[data-manual-state]").forEach(button=>button.addEventListener("click",async()=>{const needsNote=["awaiting_customer","rejected","refund_requested","refund_approved","refund_declined"].includes(button.dataset.next);const note=needsNote?prompt(button.dataset.next==="rejected"?"Lý do từ chối (không ghi thông tin bí mật):":"Ghi chú owner (không yêu cầu mật khẩu, OTP, cookie hoặc token):"):"";if(needsNote&&!note)return;try{await api(`/api/admin/manual-services/${button.dataset.manualState}/state`,{method:"POST",headers:{"idempotency-key":crypto.randomUUID()},body:JSON.stringify({state:button.dataset.next,note:note||""})});status("Đã cập nhật trạng thái owner.");await refresh()}catch(error){status(`Không cập nhật được: ${error.message}`,true)}}));
}
async function refresh(){await render()}
const sidebar = $("#sidebar"), menuToggle = $("#menu-toggle"), backdrop = $("#admin-backdrop"), mainPanel = $("#main-panel");
function setMenuOpen(open, restoreFocus = false) {
  const mobile = matchMedia("(max-width: 700px)").matches;
  const active = mobile && open;
  sidebar.dataset.open = String(active);
  sidebar.inert = mobile && !active;
  mainPanel.inert = active;
  backdrop.hidden = !active;
  menuToggle.setAttribute("aria-expanded", String(active));
  menuToggle.setAttribute("aria-label", active ? "Đóng menu Admin" : "Mở menu Admin");
  document.body.classList.toggle("admin-menu-open", active);
  if (active) sidebar.querySelector("[data-view]")?.focus({ preventScroll: true });
  else if (restoreFocus && mobile) menuToggle.focus({ preventScroll: true });
}
function trapMenuFocus(event) {
  if (!matchMedia("(max-width: 700px)").matches || sidebar.dataset.open !== "true") return;
  if (event.key === "Escape") { event.preventDefault(); setMenuOpen(false, true); return; }
  if (event.key !== "Tab") return;
  const focusable = [...sidebar.querySelectorAll("button:not([disabled]),a[href],input:not([disabled]),select:not([disabled]),textarea:not([disabled])")].filter(el => !el.hidden);
  if (!focusable.length) return;
  const first = focusable[0], last = focusable.at(-1);
  if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
  else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
}
menuToggle.addEventListener("click", () => setMenuOpen(sidebar.dataset.open !== "true"));
$("#menu-close").addEventListener("click", () => setMenuOpen(false, true));
backdrop.addEventListener("click", () => setMenuOpen(false, true));
document.addEventListener("keydown", trapMenuFocus);
window.addEventListener("resize", () => setMenuOpen(false));
function openView(view) {
  state.view = view;
  setMenuOpen(false, sidebar.dataset.open === "true");
  render();
}

$("#nav").addEventListener("click", event => {
  const button = event.target.closest("[data-view]");
  if (button) openView(button.dataset.view);
});

const searchDialog = $("#dash-search-dialog");
const searchInput = $("#dash-search-input");
const searchResults = $("#dash-search-results");

function menuSearchText(text) {
  return text.toLocaleLowerCase("vi").normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/g, "d");
}

function showMenuResults() {
  const query = menuSearchText(searchInput.value.trim());
  const matches = Object.entries(labels).filter(([, label]) => menuSearchText(label).includes(query));
  searchResults.replaceChildren();
  if (!matches.length) {
    searchResults.textContent = "Không tìm thấy mục phù hợp.";
    return;
  }
  for (const [view, label] of matches) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "nav-item";
    button.textContent = label;
    button.addEventListener("click", () => {
      searchDialog.close();
      openView(view);
    });
    searchResults.append(button);
  }
}

$("#dash-search").addEventListener("click", () => {
  searchInput.value = "";
  showMenuResults();
  searchDialog.showModal();
});
searchInput.addEventListener("input", showMenuResults);
setMenuOpen(false);
$("#logout").addEventListener("click",async()=>{try{await api("/api/admin/session",{method:"DELETE"});showLogin("Phiên Admin đã kết thúc.")}catch(error){status(`Không thể kết thúc phiên: ${error.message}`,true)}});
api("/api/admin/session").then(showApp).catch(()=>showLogin(""));
