(() => {
  "use strict";

  const COPY = {
    vi: {
      skip: "Bỏ qua điều hướng", tagline: "AI & Ứng dụng Premium", navProducts: "Sản phẩm", navCart: "Giỏ hàng", navOrders: "Đơn hàng", navSupport: "Hỗ trợ", language: "Ngôn ngữ",
      heroEyebrow: "CỬA HÀNG ĐỘC LẬP", heroTitle: "AI & ứng dụng Premium, gọn trong một cửa hàng.", heroText: "Danh mục và giá sẽ hiển thị khi dịch vụ cửa hàng kết nối. Thanh toán thử nghiệm chỉ mở khi máy chủ cho phép.", browse: "Xem sản phẩm",
      offlineState: "Đang kiểm tra dịch vụ…", offlineNote: "Nếu API chưa kết nối, checkout sẽ luôn bị khóa.", catalogLabel: "DANH MỤC", catalogTitle: "Sản phẩm", searchLabel: "Tìm sản phẩm", searchPlaceholder: "Tìm sản phẩm…", emptyCatalog: "Chưa có danh mục công khai.",
      cartLabel: "GIỎ HÀNG", cartTitle: "Kiểm tra đơn", emptyCart: "Giỏ hàng đang trống.", total: "Tổng cộng", checkout: "Tạo đơn thử nghiệm", checkoutUnavailable: "Checkout và thanh toán đang khóa.", checkoutFine: "Chỉ MOCK/SANDBOX. Không có thanh toán thật hoặc tự động mua hàng thật.",
      termsUnavailable: "Điều khoản và quyền riêng tư cần được chủ cửa hàng cấu hình trước khi bật checkout.", acceptTerms: "Tôi đã đọc và đồng ý với phiên bản điều khoản hiện hành của cửa hàng.", termsLink: "Đọc điều khoản và quyền riêng tư", ordersLabel: "TRA CỨU", ordersTitle: "Theo dõi đơn hàng", orderIdLabel: "Mã đơn", orderTokenLabel: "Mã truy cập riêng", track: "Tra cứu", supportLabel: "HỖ TRỢ", supportTitle: "Cần hỗ trợ đơn hàng?", supportText: "Liên hệ chủ cửa hàng và gửi mã đơn. Không gửi mật khẩu, OTP, cookie hoặc token.", termsLabel: "THÔNG TIN", termsTitle: "Điều khoản & quyền riêng tư", termsPlaceholder: "Điều khoản bán hàng và thông báo quyền riêng tư cần được chủ cửa hàng cấu hình trước khi mở checkout.", starsNote: "Hàng hóa số bán bên trong Telegram tiếp tục thanh toán bằng Telegram Stars.", privacyLink: "Điều khoản & quyền riêng tư",
      loading: "Đang tải…", emptySearch: "Không tìm thấy sản phẩm phù hợp.", outOfStock: "Hết hàng", add: "Thêm", remove: "Xóa", qty: "Số lượng", unavailable: "Dịch vụ chưa sẵn sàng. Vui lòng thử lại sau.", addOk: "Đã thêm vào giỏ.", orderMade: "Đơn thử nghiệm đã được tạo.", orderPrefix: "Mã đơn:", tokenPrefix: "Mã truy cập riêng:", paymentState: "Trạng thái thanh toán:", amountLabel: "Số tiền:", referenceLabel: "Nội dung chuyển khoản:", expiresLabel: "Hết hạn:", qrUnavailable: "QR chưa được cung cấp bởi máy chủ. Không mở QR từ dịch vụ bên ngoài.", qrPayloadLabel: "Dữ liệu QR từ máy chủ:", noPayment: "Máy chủ chưa cung cấp thông tin thanh toán.", tracked: "Trạng thái đơn:", trackError: "Không thể tra cứu đơn bằng thông tin này.",
      modeMock: "MOCK · chỉ thử nghiệm", modeSandbox: "SANDBOX · chỉ thử nghiệm", checkoutOpen: "Checkout thử nghiệm được máy chủ bật.", checkoutClosed: "Checkout đang khóa trên máy chủ.", productsError: "Không tải được danh mục.", requestError: "Không hoàn tất được thao tác. Vui lòng thử lại.", stock: "Còn", currency: "₫", paid: "Đã xác nhận", pending: "Đang chờ thanh toán", unknown: "Cần kiểm tra", copied: "Đã sao chép."
    },
    en: {
      skip: "Skip navigation", tagline: "AI & Premium Apps", navProducts: "Products", navCart: "Cart", navOrders: "Orders", navSupport: "Support", language: "Language",
      heroEyebrow: "INDEPENDENT STOREFRONT", heroTitle: "AI and premium apps in one simple shop.", heroText: "Products and prices appear when the shop service is connected. Test checkout opens only when the server allows it.", browse: "Browse products",
      offlineState: "Checking service…", offlineNote: "Checkout stays locked while the API is unavailable.", catalogLabel: "CATALOG", catalogTitle: "Products", searchLabel: "Search products", searchPlaceholder: "Search products…", emptyCatalog: "No public products are available.",
      cartLabel: "CART", cartTitle: "Review your order", emptyCart: "Your cart is empty.", total: "Total", checkout: "Create test order", checkoutUnavailable: "Checkout and payments are locked.", checkoutFine: "MOCK/SANDBOX only. No real payment or supplier purchase is performed.",
      termsUnavailable: "The shop owner must configure terms and privacy information before enabling checkout.", acceptTerms: "I have read and agree to the shop's current terms version.", termsLink: "Read terms and privacy information", ordersLabel: "LOOKUP", ordersTitle: "Track an order", orderIdLabel: "Order ID", orderTokenLabel: "Private access token", track: "Look up", supportLabel: "SUPPORT", supportTitle: "Need help with an order?", supportText: "Contact the shop owner with your order ID. Never send passwords, OTPs, cookies, or tokens.", termsLabel: "INFORMATION", termsTitle: "Terms & privacy", termsPlaceholder: "The shop owner must configure sales terms and a privacy notice before checkout opens.", starsNote: "Digital goods sold inside Telegram continue to use Telegram Stars.", privacyLink: "Terms & privacy",
      loading: "Loading…", emptySearch: "No matching products found.", outOfStock: "Out of stock", add: "Add", remove: "Remove", qty: "Quantity", unavailable: "The service is unavailable. Please try again later.", addOk: "Added to cart.", orderMade: "Test order created.", orderPrefix: "Order ID:", tokenPrefix: "Private access token:", paymentState: "Payment state:", amountLabel: "Amount:", referenceLabel: "Transfer reference:", expiresLabel: "Expires:", qrUnavailable: "The server did not provide a QR. External QR services are not opened.", qrPayloadLabel: "QR data from server:", noPayment: "The server did not provide payment details.", tracked: "Order state:", trackError: "Could not find an order with those details.",
      modeMock: "MOCK · test only", modeSandbox: "SANDBOX · test only", checkoutOpen: "The server enabled test checkout.", checkoutClosed: "Checkout is locked by the server.", productsError: "Could not load the catalog.", requestError: "The request could not be completed. Please try again.", stock: "In stock", currency: "VND", paid: "Confirmed", pending: "Awaiting payment", unknown: "Needs review", copied: "Copied."
    }
  };

  const state = { locale: "vi", mode: "MOCK", modeValid: false, checkoutEnabled: false, paymentsEnabled: false, termsConfigured: false, termsVersion: null, products: [], cart: new Map(), order: null, idempotencyKey: null, idempotencyLocale: null, accessToken: null };
  const byId = (id) => document.getElementById(id);
  const safeMode = (mode) => mode === "MOCK" || mode === "SANDBOX" ? mode : "MOCK";
  const copy = (key) => COPY[state.locale][key] || COPY.vi[key] || key;
  const money = (value) => `${new Intl.NumberFormat(state.locale === "vi" ? "vi-VN" : "en-US", { maximumFractionDigits: 0 }).format(Number(value) || 0)} ${copy("currency")}`;
  const notify = (message) => { const toast = byId("toast"); toast.textContent = message; toast.hidden = false; window.setTimeout(() => { toast.hidden = true; }, 3200); };

  function setLocale(locale) {
    state.locale = locale === "en" ? "en" : "vi";
    document.documentElement.lang = state.locale;
    document.querySelectorAll("[data-i18n]").forEach((node) => { node.textContent = copy(node.dataset.i18n); });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => { node.placeholder = copy(node.dataset.i18nPlaceholder); });
    byId("language").value = state.locale;
    byId("year").textContent = String(new Date().getFullYear());
    renderMode(); renderProducts(); renderCart();
  }

  async function api(path, options = {}) {
    const { headers: requestHeaders = {}, ...requestOptions } = options;
    const response = await fetch(path, { credentials: "same-origin", ...requestOptions, headers: { "Accept": "application/json", ...(requestOptions.body ? { "Content-Type": "application/json" } : {}), ...requestHeaders } });
    if (!response.ok) throw new Error("request_failed");
    return response.status === 204 ? null : response.json();
  }

  function renderMode() {
    const badge = byId("mode-badge");
    badge.textContent = state.mode === "SANDBOX" ? copy("modeSandbox") : copy("modeMock");
    const termsAccepted = byId("terms-accepted").checked && state.termsConfigured;
    byId("terms-accepted").disabled = !state.termsConfigured;
    const enabled = state.modeValid && state.checkoutEnabled && state.paymentsEnabled && state.termsConfigured && termsAccepted && (state.mode === "MOCK" || state.mode === "SANDBOX");
    byId("checkout-button").disabled = !enabled || state.cart.size === 0;
    byId("checkout-state").textContent = enabled ? copy("checkoutOpen") : copy("checkoutClosed");
    byId("terms-state").textContent = state.termsConfigured ? "" : copy("termsUnavailable");
    byId("service-state").textContent = enabled ? copy("checkoutOpen") : copy("checkoutClosed");
  }

  function normalizedProducts(rows) {
    if (!Array.isArray(rows)) return [];
    return rows.filter((p) => p && (typeof (p.id ?? p.product_id ?? p.sku) === "string" || Number.isSafeInteger(p.id ?? p.product_id)) &&
      String(p.id ?? p.product_id ?? p.sku).length > 0 && String(p.id ?? p.product_id ?? p.sku).length <= 128 &&
      typeof (p.name_vi ?? p.name) === "string" && typeof (p.name_en ?? p.name) === "string" && Number.isSafeInteger(p.price_vnd) && p.price_vnd >= 0 &&
      Number.isSafeInteger(p.stock_count ?? p.stock) && (p.stock_count ?? p.stock) >= 0).map((p) => ({
        ...p,
        product_id: p.id ?? p.product_id ?? p.sku,
        name_vi: p.name_vi ?? p.name,
        name_en: p.name_en ?? p.name,
        description_vi: p.description_vi ?? p.description ?? "",
        description_en: p.description_en ?? p.description ?? "",
        stock: Math.min(p.stock_count ?? p.stock, 9999)
      }));
  }

  function renderProducts() {
    const grid = byId("catalog");
    grid.replaceChildren();
    const query = byId("search").value.trim().toLocaleLowerCase(state.locale);
    const rows = state.products.filter((p) => `${state.locale === "vi" ? p.name_vi : p.name_en} ${state.locale === "vi" ? p.description_vi || "" : p.description_en || ""}`.toLocaleLowerCase(state.locale).includes(query));
    byId("catalog").setAttribute("aria-busy", "false");
    byId("catalog-empty").hidden = rows.length !== 0;
    byId("catalog-empty").textContent = state.products.length && query ? copy("emptySearch") : copy("emptyCatalog");
    for (const product of rows) {
      const card = document.createElement("article"); card.className = "product-card";
      const top = document.createElement("div"); top.className = "product-top";
      const icon = document.createElement("span"); icon.className = "product-icon"; icon.setAttribute("aria-hidden", "true"); icon.textContent = "✦";
      const stock = document.createElement("span"); stock.className = "stock"; stock.textContent = `${copy("stock")}: ${product.stock}`;
      top.append(icon, stock);
      const title = document.createElement("h3"); title.textContent = state.locale === "vi" ? product.name_vi : product.name_en;
      const description = document.createElement("p"); description.className = "product-description"; description.textContent = state.locale === "vi" ? product.description_vi || "" : product.description_en || "";
      const bottom = document.createElement("div"); bottom.className = "product-bottom";
      const price = document.createElement("span"); price.className = "price"; price.textContent = money(product.price_vnd);
      const add = document.createElement("button"); add.type = "button"; add.className = "button button-primary"; add.textContent = product.stock ? copy("add") : copy("outOfStock"); add.disabled = product.stock <= 0;
      add.addEventListener("click", () => addToCart(product.product_id));
      bottom.append(price, add); card.append(top, title, description, bottom); grid.append(card);
    }
  }

  function addToCart(sku) {
    const product = state.products.find((p) => p.product_id === sku); if (!product || product.stock < 1) return;
    const current = state.cart.get(sku) || 0; if (current >= Math.min(product.stock, 99)) return;
    state.cart.set(sku, current + 1); state.idempotencyKey = null; state.idempotencyLocale = null; state.accessToken = null; renderCart(); notify(copy("addOk"));
  }

  function renderCart() {
    const target = byId("cart-lines"); target.replaceChildren();
    let total = 0; let count = 0;
    for (const [sku, qty] of state.cart) {
      const product = state.products.find((p) => p.product_id === sku); if (!product) continue;
      const line = document.createElement("div"); line.className = "cart-line";
      const details = document.createElement("div"); const name = document.createElement("strong"); name.textContent = state.locale === "vi" ? product.name_vi : product.name_en;
      const unit = document.createElement("small"); unit.textContent = `${money(product.price_vnd)} × ${qty}`; details.append(name, unit);
      const subtotal = document.createElement("strong"); subtotal.textContent = money(product.price_vnd * qty);
      const remove = document.createElement("button"); remove.type = "button"; remove.className = "remove-line"; remove.textContent = copy("remove"); remove.addEventListener("click", () => { state.cart.delete(sku); state.idempotencyKey = null; state.idempotencyLocale = null; state.accessToken = null; renderCart(); });
      line.append(details, subtotal, remove); target.append(line); total += product.price_vnd * qty; count += qty;
    }
    if (!state.cart.size) { const empty = document.createElement("p"); empty.className = "empty-state"; empty.textContent = copy("emptyCart"); target.append(empty); }
    byId("cart-count").textContent = String(count); byId("cart-total").textContent = money(total); renderMode();
  }

  function safeImageSource(value) {
    if (typeof value !== "string" || value.length > 1_500_000) return null;
    if (/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(value)) return value;
    if (!value.startsWith("/") || value.startsWith("//")) return null;
    try { const url = new URL(value, window.location.origin); return url.origin === window.location.origin ? url.href : null; } catch { return null; }
  }

  function renderPayment(container, order) {
    container.replaceChildren();
    const payment = order?.payment ?? order;
    const heading = document.createElement("h3"); heading.textContent = copy("paymentState");
    const stateText = document.createElement("p"); stateText.textContent = payment?.state || order?.state || copy("unknown");
    container.append(heading, stateText);
    if (!payment) { const msg = document.createElement("p"); msg.textContent = copy("noPayment"); container.append(msg); return; }
    if (Number.isSafeInteger(payment.amount_vnd)) { const amount = document.createElement("p"); amount.textContent = `${copy("amountLabel")} ${money(payment.amount_vnd)}`; container.append(amount); }
    if (typeof payment.reference === "string" && payment.reference.length <= 80) { const reference = document.createElement("p"); reference.textContent = `${copy("referenceLabel")} ${payment.reference}`; container.append(reference); }
    if (payment.expires_at) { const expiry = document.createElement("p"); expiry.textContent = `${copy("expiresLabel")} ${String(payment.expires_at).slice(0, 40)}`; container.append(expiry); }
    const qrSource = safeImageSource(payment.qr_payload);
    if (qrSource) { const image = document.createElement("img"); image.className = "qr-image"; image.alt = "VietQR"; image.referrerPolicy = "no-referrer"; image.src = qrSource; container.append(image); }
    else { const fallback = document.createElement("p"); fallback.className = "muted"; fallback.textContent = copy("qrUnavailable"); container.append(fallback); }
  }

  function renderCreatedOrder(order) {
    const panel = byId("order-result"); panel.replaceChildren(); panel.hidden = false;
    const heading = document.createElement("h3"); heading.textContent = copy("orderMade"); panel.append(heading);
    const id = document.createElement("p"); id.textContent = `${copy("orderPrefix")} ${order.id}`; panel.append(id);
    if (typeof order.access_token === "string" && order.access_token.length <= 200) { const token = document.createElement("p"); token.textContent = `${copy("tokenPrefix")} ${order.access_token}`; panel.append(token); }
    const payment = document.createElement("div"); renderPayment(payment, order); panel.append(payment);
    state.order = { id: order.id, token: order.access_token };
  }

  async function loadConfig() {
    try {
      const config = await api("/api/config");
      state.modeValid = config?.mode === "MOCK" || config?.mode === "SANDBOX";
      state.mode = safeMode(config?.mode);
      state.checkoutEnabled = config?.checkout_enabled === true;
      state.paymentsEnabled = config?.payments_enabled === true;
      state.termsConfigured = config?.terms_configured === true;
      state.termsVersion = typeof config?.terms_version === "string" ? config.terms_version : null;
      const termsLink = byId("terms-link");
      try {
        const target = new URL(config?.terms_url || "");
        if (target.protocol === "https:") { termsLink.href = target.href; termsLink.target = "_blank"; termsLink.rel = "noopener noreferrer"; }
        else { state.termsConfigured = false; termsLink.href = "#terms"; }
      } catch { state.termsConfigured = false; termsLink.href = "#terms"; }
      byId("service-note").textContent = state.mode === "MOCK" ? copy("modeMock") : copy("modeSandbox");
    } catch {
      state.mode = "MOCK"; state.modeValid = false; state.checkoutEnabled = false; state.paymentsEnabled = false; state.termsConfigured = false; state.termsVersion = null;
      byId("service-note").textContent = copy("offlineNote");
    }
    renderMode();
  }

  async function loadProducts() {
    try {
      const response = await api("/api/products");
      state.products = normalizedProducts(Array.isArray(response) ? response : response?.products);
    }
    catch { state.products = []; byId("catalog-empty").textContent = copy("productsError"); }
    renderProducts(); renderCart();
  }

  byId("checkout-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const allowed = state.modeValid && state.checkoutEnabled && state.paymentsEnabled && state.termsConfigured && byId("terms-accepted").checked && (state.mode === "MOCK" || state.mode === "SANDBOX");
    if (!allowed || !state.cart.size) { notify(copy("checkoutClosed")); return; }
    const button = byId("checkout-button"); button.disabled = true;
    try {
      const lines = [...state.cart.entries()].map(([product_id, quantity]) => ({ product_id, quantity }));
      if (!state.idempotencyKey) {
        state.idempotencyKey = typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : [...crypto.getRandomValues(new Uint8Array(16))].map((byte) => byte.toString(16).padStart(2, "0")).join("");
        state.idempotencyLocale = state.locale;
      }
      if (!state.accessToken) state.accessToken = [...crypto.getRandomValues(new Uint8Array(32))].map((byte) => byte.toString(16).padStart(2, "0")).join("");
      const order = await api("/api/orders", { method: "POST", headers: { "Idempotency-Key": state.idempotencyKey }, body: JSON.stringify({ lines, locale: state.idempotencyLocale, access_token: state.accessToken, terms_version: state.termsVersion, terms_accepted: true }) });
      if (!order || typeof order.id !== "string" || typeof order.access_token !== "string" || !order.access_token || (order.mode && safeMode(order.mode) !== state.mode)) throw new Error("invalid_order_response");
      state.cart.clear(); state.idempotencyKey = null; state.idempotencyLocale = null; state.accessToken = null; renderCart(); renderCreatedOrder(order); byId("order-result").scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch { notify(copy("requestError")); }
    finally { renderMode(); }
  });

  byId("track-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const id = byId("track-order").value.trim(); const token = byId("track-token").value.trim();
    const panel = byId("track-result"); panel.replaceChildren(); panel.hidden = false;
    if (!id || id.length > 80 || !token || token.length > 200) { panel.textContent = copy("trackError"); return; }
    try {
      const auth = { headers: { Authorization: `Bearer ${token}` } };
      const order = await api(`/api/orders/${encodeURIComponent(id)}`, auth);
      const stateNode = document.createElement("p"); stateNode.textContent = `${copy("tracked")} ${String(order.state || copy("unknown")).slice(0, 100)}`; panel.append(stateNode);
      const payment = await api(`/api/orders/${encodeURIComponent(id)}/payment`, auth);
        const paymentPanel = document.createElement("div"); renderPayment(paymentPanel, payment); panel.append(paymentPanel);
    } catch { panel.textContent = copy("trackError"); }
  });

  byId("search").addEventListener("input", renderProducts);
  byId("terms-accepted").addEventListener("change", renderMode);
  byId("language").addEventListener("change", (event) => setLocale(event.target.value));
  setLocale("vi");
  loadConfig();
  loadProducts();
})();
