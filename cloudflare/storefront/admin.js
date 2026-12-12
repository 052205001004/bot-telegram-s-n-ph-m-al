const $ = (selector, root = document) => root.querySelector(selector);
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]);
const money = (value) => new Intl.NumberFormat("vi-VN").format(Number(value || 0)) + " ₫";
const state = { view: "overview", products: [], categories: [], orders: [], manualJobs: [], inventory: [], audit: [], ledger: [], overview: null };
const labels = { overview: "Tổng quan", products: "Sản phẩm", categories: "Danh mục", orders: "Đơn hàng", manual: "Dịch vụ xử lý thủ công", inventory: "Kho riêng", supplier: "Nguồn hàng", finance: "Báo cáo tài chính", audit: "Audit log" };
const status = (message, bad = false) => { const el = $("#status"); el.textContent = message || ""; el.className = `status-line${bad ? " error" : ""}`; };

async function api(path, options = {}) {
  const response = await fetch(path, { credentials: "same-origin", cache: "no-store", ...options,
    headers: { ...(options.body ? { "content-type": "application/json" } : {}), ...(options.headers || {}) } });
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
  if (view === "overview") state.overview = await api("/api/admin/overview");
  if (view === "products") {
    const [products, categories] = await Promise.all([api("/api/admin/products"), api("/api/admin/categories")]);
    state.products = products.products || [];
    state.categories = categories.categories || [];
  }
  if (view === "categories") state.categories = (await api("/api/admin/categories")).categories || [];
  if (view === "orders") state.orders = (await api("/api/admin/orders")).orders || [];
  if (view === "manual") state.manualJobs = (await api("/api/admin/manual-services")).jobs || [];
  if (view === "inventory") state.inventory = (await api("/api/admin/inventory")).products || [];
  if (view === "audit") state.audit = (await api("/api/admin/audit")).entries || [];
  if (view === "finance") state.ledger = (await api("/api/admin/ledger")).entries || [];
}

function overviewView() {
  const d = state.overview || {};
  const cards = [["Sản phẩm", d.products], ["Đơn hàng", d.orders], ["Chờ owner review", d.orders_needing_review], ["Doanh thu ghi nhận", money(d.gross_revenue_vnd)]];
  return `<div class="stats">${cards.map(([title,value]) => `<article class="stat"><span>${title}</span><strong>${value ?? "—"}</strong><small>Supabase staging</small></article>`).join("")}</div>
    <section class="panel"><div class="panel-head"><h2>Financial snapshot</h2><span class="pill gold">MOCK · checkout tắt</span></div><div class="stats">
      <article class="stat"><span>Giá vốn mock</span><strong>${money(d.supplier_cost_vnd)}</strong></article><article class="stat"><span>Hoàn tiền</span><strong>${money(d.refunds_vnd)}</strong></article><article class="stat"><span>Bồi thường</span><strong>${money(d.compensation_vnd)}</strong></article><article class="stat"><span>Danh mục hoạt động</span><strong>${d.categories ?? 0}</strong></article></div></section>
    <section class="panel"><div class="panel-head"><h2>Backend status</h2><span class="pill green">Shared Worker + Supabase</span></div><p>Admin và Telegram đọc cùng catalog. Nhà cung cấp, thanh toán và checkout thật vẫn bị khóa. Refund, warranty, customer PII, import kho và supplier balance đang chờ RPC riêng.</p></section>`;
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
    <form id="product-form"><div class="form-grid">${f("sku","SKU",product.sku||"","text","required maxlength=80")}${f("title","Tên tiếng Việt",product.title||"","text","required maxlength=180")}${f("title_en","Tên tiếng Anh",product.title_en||"")}
    <label class="field">Danh mục<select name="category_key"><option value="">— Chưa phân loại —</option>${categoryOptions}</select></label>
    <label class="field">Nguồn sản phẩm<select name="source_type" ${edit?"disabled":""}>${["MANUAL_SERVICE","LOCAL_INVENTORY","SUPPLIER_API"].map(s=>`<option value="${s}" ${product.source_type===s?"selected":""}>${s}</option>`).join("")}</select></label>
    ${f("price_vnd","Giá bán VND",product.price_vnd||"","number","min=1 step=1 required")}${f("promo_price_vnd","Giá khuyến mãi VND (để trống nếu không dùng)",product.promo_price_vnd||"","number","min=1 step=1")}${f("cost_vnd","Giá vốn VND",product.cost_vnd||0,"number","min=0 step=1 required")}${f("direct_cost_vnd","Chi phí trực tiếp VND",product.direct_cost_vnd||0,"number","min=0 step=1 required")}${f("markup_percent","Markup nguồn API (%)",product.markup_percent??13,"number","min=0 max=500 step=0.01 required")}${f("source_product_key","Supplier product key",product.source_product_key||"","text","maxlength=120")}
    ${f("duration_label","Thời hạn",product.duration_label||"")}${f("processing_window","Thời gian xử lý",product.processing_window||"")}${f("quantity_limit","Giới hạn số lượng",product.quantity_limit??20,"number","min=1 max=20")}${f("sort_order","Thứ tự hiển thị",product.sort_order??0,"number","min=-100000 max=100000")}
    ${f("image_url","Ảnh HTTPS",product.image_url||"")}<label class="field">Bảo hành<input name="warranty_policy" value="${esc(product.warranty_policy||"")}"></label>
    <label class="field">Mô tả<textarea name="description">${esc(product.description||"")}</textarea></label><label class="field">Description<textarea name="description_en">${esc(product.description_en||"")}</textarea></label></div>
    <div class="checks"><label>Kênh hiển thị<select name="channel"><option value="BOTH" ${product.show_website!==false&&product.show_telegram!==false?"selected":""}>Website + Telegram</option><option value="WEBSITE" ${product.show_website===true&&product.show_telegram===false?"selected":""}>Website</option><option value="TELEGRAM" ${product.show_website===false&&product.show_telegram===true?"selected":""}>Telegram</option></select></label><label><input name="featured" type="checkbox" ${product.featured?"checked":""}> Nổi bật</label></div><button class="btn" type="submit">Lưu sản phẩm</button></form>`;
  $("#close-editor").onclick = () => { $("#editor").hidden = true; };
  $("#product-form").onsubmit = async (event) => {
    event.preventDefault(); const form = new FormData(event.currentTarget); const data = Object.fromEntries(form);
    for (const key of ["price_vnd","cost_vnd","direct_cost_vnd","markup_percent","quantity_limit","sort_order"]) data[key] = Number(data[key]);
    data.promo_price_vnd = data.promo_price_vnd === "" ? null : Number(data.promo_price_vnd);
    data.show_website = data.channel !== "TELEGRAM"; data.show_telegram = data.channel !== "WEBSITE"; delete data.channel; data.featured = form.has("featured");
    if (data.category_key === "") data.category_key = null; if (data.image_url === "") data.image_url = null; if (data.source_product_key === "") data.source_product_key = null;
    if (edit) { data.id = product.id; data.source_type = product.source_type; }
    try { await api("/api/admin/products", { method: "POST", headers: { "idempotency-key": crypto.randomUUID() }, body: JSON.stringify(data) }); status("Đã lưu sản phẩm vào catalog dùng chung."); await refresh(); }
    catch (error) { status(error.message === "supplier_unverified" ? "Supplier API chưa được xác minh; product mapping chưa thể lưu/publish." : `Không lưu được: ${error.message}`, true); }
  };
}

function categoriesView() {
  const rows = state.categories.map(c=>`<tr><td>${esc(c.category_key)}</td><td>${esc(c.title_vi)}</td><td>${esc(c.title_en)}</td><td>${c.active?"Hoạt động":"Ẩn"}</td><td><button class="btn secondary" data-category-edit="${esc(c.category_key)}">Sửa</button></td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Quản lý danh mục</h2><p>Danh mục đồng bộ cho catalog hiển thị.</p></div></div><form id="category-form" class="form-grid"><label class="field">Key<input name="category_key" required pattern="[a-z0-9][a-z0-9_-]{0,59}"></label><label class="field">Tên tiếng Việt<input name="title_vi" required maxlength="120"></label><label class="field">Tên tiếng Anh<input name="title_en" required maxlength="120"></label><label class="field">Thứ tự<input name="sort_order" type="number" value="0"></label><button class="btn" type="submit">Lưu danh mục</button></form></section><section class="panel"><div class="table-wrap"><table><thead><tr><th>Key</th><th>Tiếng Việt</th><th>English</th><th>Trạng thái</th><th></th></tr></thead><tbody>${rows||"<tr><td colspan='5'>Chưa có danh mục.</td></tr>"}</tbody></table></div></section>`;
}

function ordersView() {
  const rows=state.orders.map(o=>`<tr><td><code>${esc(o.id)}</code></td><td><span class="pill ${o.state==='fulfilled'?'green':'gold'}">${esc(o.state)}</span></td><td>${esc(o.sales_channel)}</td><td>${money(o.amount_vnd)}</td><td>${new Date(o.created_at).toLocaleString("vi-VN")}</td><td>${(o.items||[]).map(i=>`${esc(i.sku)} × ${i.quantity}`).join("<br>")}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Lịch sử đơn hàng</h2><p>Không có email, token truy cập hoặc thông tin giao hàng trong danh sách Admin.</p></div></div><div class="table-wrap"><table><thead><tr><th>Mã đơn</th><th>Trạng thái</th><th>Kênh</th><th>Tổng</th><th>Tạo lúc</th><th>Sản phẩm</th></tr></thead><tbody>${rows||"<tr><td colspan='6'>Chưa có đơn hàng.</td></tr>"}</tbody></table></div></section>`;
}

function manualServicesView() {
  const actions = {
    waiting_owner: [["owner_processing", "Bắt đầu xử lý"], ["rejected", "Từ chối"], ["review", "Cần xem xét"]],
    owner_processing: [["awaiting_customer", "Chờ khách phản hồi"], ["completed", "Hoàn tất"], ["rejected", "Từ chối"], ["review", "Cần xem xét"]],
    awaiting_customer: [["owner_processing", "Tiếp tục xử lý"], ["completed", "Hoàn tất"], ["rejected", "Từ chối"], ["review", "Cần xem xét"]],
    review: [["owner_processing", "Tiếp tục xử lý"], ["rejected", "Từ chối"]],
  };
  const rows = state.manualJobs.map(job => `<tr><td><code>${esc(job.order_id)}</code></td><td><span class="pill gold">${esc(job.state)}</span></td><td>${esc(job.order_state)}</td><td>${esc(job.sales_channel)}</td><td>${money(job.amount_vnd)}</td><td>${(job.items||[]).map(i=>`${esc(i.title)} · ${esc(i.sku)} × ${Number(i.quantity)}`).join("<br>")}</td><td>${(actions[job.state]||[]).map(([next,label])=>`<button class="btn secondary" data-manual-state="${esc(job.order_id)}" data-next="${next}">${label}</button>`).join(" ")||"—"}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Owner xử lý dịch vụ riêng</h2><p>Danh sách chỉ chứa mã đơn, trạng thái, mặt hàng và số tiền. Không có thông tin khách, thông tin giao hàng hoặc credential. Thao tác này không gọi supplier và không tự hoàn tiền.</p></div><button class="btn secondary" id="manual-refresh">Làm mới</button></div><div class="table-wrap"><table><thead><tr><th>Mã đơn</th><th>Hàng đợi</th><th>Đơn hàng</th><th>Kênh</th><th>Tổng</th><th>Sản phẩm</th><th>Owner</th></tr></thead><tbody>${rows||"<tr><td colspan='7'>Không có yêu cầu dịch vụ thủ công.</td></tr>"}</tbody></table></div></section>`;
}

function placeholderView(view) {
  const statusMap={supplier:"HitMeow API chưa được xác minh. Không có balance, sync hoặc purchase live; mọi thao tác mua nhà cung cấp đều khóa."};
  return `<section class="panel muted-block"><div class="panel-head"><h2>${labels[view]}</h2><span class="pill gold">Chưa bật · fail closed</span></div><p>${statusMap[view]}</p></section>`;
}

function financeView() {
  const typeLabels = { customer_payment: "Thanh toán khách", mock_supplier_cost: "Giá vốn MOCK", refund: "Hoàn tiền", compensation: "Bồi thường" };
  const rows = state.ledger.map(entry => `<tr><td>${esc(new Date(entry.created_at).toLocaleString("vi-VN"))}</td><td><span class="pill gold">${esc(typeLabels[entry.entry_type] || entry.entry_type)}</span></td><td>${esc(entry.order_id || "—")}</td><td>${money(entry.amount_vnd)}</td><td>${esc(entry.currency || "VND")}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Financial Ledger · chỉ đọc</h2><p>Tối đa 100 bút toán mới nhất từ backend. Dữ liệu hiện thuộc chế độ MOCK; đây không phải xác nhận giao dịch ngân hàng hoặc lợi nhuận thực tế.</p></div><button class="btn secondary" id="ledger-refresh">Làm mới</button></div><div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>Loại bút toán</th><th>Mã đơn</th><th>Số tiền</th><th>Tiền tệ</th></tr></thead><tbody>${rows || "<tr><td colspan='5'>Chưa có bút toán.</td></tr>"}</tbody></table></div></section>`;
}

function inventoryView() {
  const rows=state.inventory.map(p=>`<tr><td><code>${esc(p.sku)}</code></td><td>${esc(p.title)}</td><td>${Number(p.stock_on_hand||0)}</td><td>${Number(p.stock_reserved||0)}</td><td><b>${Number(p.available_stock||0)}</b></td><td>${new Date(p.updated_at).toLocaleString("vi-VN")}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Tồn kho riêng · chỉ đọc</h2><p>Số lượng lấy từ catalog chung. Payload giao hàng không được đọc hoặc hiển thị; nhập kho sẽ chỉ mở sau RPC ledger an toàn.</p></div><button class="btn secondary" id="inventory-refresh">Làm mới</button></div><div class="table-wrap"><table><thead><tr><th>SKU</th><th>Sản phẩm</th><th>Trong kho</th><th>Đã giữ</th><th>Khả dụng</th><th>Cập nhật</th></tr></thead><tbody>${rows||"<tr><td colspan='6'>Chưa có sản phẩm kho riêng.</td></tr>"}</tbody></table></div></section>`;
}

function auditView() {
  const rows=state.audit.map(entry=>`<tr><td>${new Date(entry.created_at).toLocaleString("vi-VN")}</td><td><code>${esc(entry.sku)}</code></td><td>${esc(entry.title)}</td><td>${esc(entry.action)}</td><td>${esc(entry.source_type)}</td></tr>`).join("");
  return `<section class="panel"><div class="panel-head"><div><h2>Product audit log</h2><p>Tối đa 200 thay đổi sản phẩm gần nhất. Chỉ đọc; không chứa thông tin khách hàng hay payload giao hàng.</p></div></div><div class="table-wrap"><table><thead><tr><th>Thời gian</th><th>SKU</th><th>Sản phẩm</th><th>Thao tác</th><th>Nguồn</th></tr></thead><tbody>${rows||"<tr><td colspan='5'>Chưa có thay đổi được ghi nhận.</td></tr>"}</tbody></table></div></section>`;
}

async function render() {
  $("#page-title").textContent = labels[state.view];
  document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.view===state.view));
  status("Đang tải dữ liệu từ backend…");
  try { await load(state.view); $("#view").innerHTML = state.view==="overview"?overviewView():state.view==="products"?productsView():state.view==="categories"?categoriesView():state.view==="orders"?ordersView():state.view==="manual"?manualServicesView():state.view==="audit"?auditView():state.view==="inventory"?inventoryView():state.view==="finance"?financeView():placeholderView(state.view); status(""); bind(); }
  catch (error) { $("#view").innerHTML = `<section class="panel"><h2>Dữ liệu chưa khả dụng</h2><p>${esc(error.message)}</p><p>Worker/API hoặc migration Admin chưa sẵn sàng. Không dùng dữ liệu mock trong trình duyệt.</p></section>`; status("Không tải được dữ liệu Admin.",true); }
}
function bind() {
  $("#new-product")?.addEventListener("click",()=>productForm());
  document.querySelectorAll("[data-edit]").forEach(b=>b.addEventListener("click",()=>productForm(state.products.find(p=>p.id===b.dataset.edit))));
  document.querySelectorAll("[data-copy]").forEach(b=>b.addEventListener("click",()=>{const product={...state.products.find(p=>p.id===b.dataset.copy)};delete product.id;product.sku=`${product.sku}-COPY`.slice(0,80);product.publication_state="draft";productForm(product)}));
  document.querySelectorAll("[data-state]").forEach(b=>b.addEventListener("click",async()=>{try{await api(`/api/admin/products/${b.dataset.state}/state`,{method:"POST",headers:{"idempotency-key":crypto.randomUUID()},body:JSON.stringify({state:b.dataset.next})});await refresh()}catch(e){status(`Không đổi được trạng thái: ${e.message}`,true)}}));
  $("#category-form")?.addEventListener("submit",async e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.currentTarget));d.sort_order=Number(d.sort_order);d.active=true;try{await api("/api/admin/categories",{method:"PUT",body:JSON.stringify(d)});await refresh()}catch(error){status(`Không lưu được danh mục: ${error.message}`,true)}});
  document.querySelectorAll("[data-category-edit]").forEach(button=>button.addEventListener("click",()=>{const c=state.categories.find(item=>item.category_key===button.dataset.categoryEdit);if(!c)return;const form=$("#category-form");for(const key of ["category_key","title_vi","title_en","sort_order"])form.elements[key].value=c[key];form.scrollIntoView({behavior:"smooth",block:"center"})}));
  $("#manual-refresh")?.addEventListener("click",refresh);
  $("#inventory-refresh")?.addEventListener("click",refresh);
  $("#ledger-refresh")?.addEventListener("click",refresh);
  document.querySelectorAll("[data-manual-state]").forEach(button=>button.addEventListener("click",async()=>{try{await api(`/api/admin/manual-services/${button.dataset.manualState}/state`,{method:"POST",headers:{"idempotency-key":crypto.randomUUID()},body:JSON.stringify({state:button.dataset.next})});status("Đã cập nhật trạng thái owner.");await refresh()}catch(error){status(`Không cập nhật được: ${error.message}`,true)}}));
}
async function refresh(){await render()}
$("#nav").addEventListener("click",e=>{const button=e.target.closest("[data-view]");if(!button)return;state.view=button.dataset.view;render()});
$("#logout").addEventListener("click",async()=>{try{await api("/api/admin/session",{method:"DELETE"})}finally{showLogin("Phiên Admin đã kết thúc.")}});
api("/api/admin/session").then(showApp).catch(()=>showLogin(""));
