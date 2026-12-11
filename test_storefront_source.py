from pathlib import Path
import re
import unittest


ROOT = Path(__file__).parent
STOREFRONT = ROOT / "cloudflare" / "storefront"


class StorefrontSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (STOREFRONT / "index.html").read_text(encoding="utf-8")
        cls.css = (STOREFRONT / "styles.css").read_text(encoding="utf-8")
        cls.js = (STOREFRONT / "app.js").read_text(encoding="utf-8")

    def test_admin_is_separate_owner_only_worker_backed_surface(self):
        admin_html = (STOREFRONT / "admin.html").read_text(encoding="utf-8")
        admin_js = (STOREFRONT / "admin.js").read_text(encoding="utf-8")
        self.assertIn('data-telegram-login="LHBAppPremiumAI_Bot"', admin_html)
        self.assertIn('href="/admin.css"', admin_html)
        self.assertIn('src="/admin.js"', admin_html)
        self.assertNotIn("/app.js", admin_html)
        self.assertNotIn("localStorage", admin_js)
        self.assertIn('"/api/admin/session"', admin_js)
        self.assertIn('"/api/admin/products"', admin_js)
        self.assertIn('api("/api/admin/categories")', admin_js)
        self.assertIn('data-view="manual"', admin_html)
        self.assertIn('api("/api/admin/manual-services")', admin_js)
        self.assertIn('data-manual-state', admin_js)
        self.assertIn('"Dịch vụ xử lý thủ công"', admin_js)
        self.assertIn("Không có thông tin khách", admin_js)
        self.assertIn('p.publication_state === "published" ? "Ẩn" : "Xuất bản"', admin_js)
        self.assertIn('p.publication_state === "published" ? "hidden" : "published"', admin_js)
        self.assertIn('"same-origin"', admin_js)
        self.assertNotRegex(admin_js + admin_html, r"(?:service_role|TELEGRAM_BOT_TOKEN|sb_secret_|tgb_)")

    def test_admin_hidden_attribute_wins_over_login_layout(self):
        admin_html = (STOREFRONT / "admin.html").read_text(encoding="utf-8")
        admin_css = (STOREFRONT / "admin.css").read_text(encoding="utf-8")
        self.assertIn('<section id="sign-in" class="login-wrap" hidden>', admin_html)
        self.assertIn('<div id="app" class="app-frame" hidden>', admin_html)
        self.assertRegex(admin_css, r"#sign-in\[hidden\]\s*,\s*#app\[hidden\]\s*\{[^}]*display\s*:\s*none\s*!important")

    def test_shell_has_expected_customer_sections_and_locales(self):
        for section in ("home", "products", "cart", "orders", "support", "terms"):
            self.assertIn(f'id="{section}"', self.html)
        self.assertIn('<option value="vi">VI</option>', self.html)
        self.assertIn('<option value="en">EN</option>', self.html)
        self.assertIn('vi: {', self.js)
        self.assertIn('en: {', self.js)
        self.assertIn("prefers-reduced-motion", self.css)
        self.assertRegex(self.css, r"@media[^{]*max-width")
        self.assertIn('href="/styles.css"', self.html)
        self.assertIn('src="/app.js"', self.html)
        self.assertIn('src="/assets/lhb-shop-logo.png"', self.html)
        self.assertTrue((STOREFRONT / "assets" / "lhb-shop-logo.png").is_file())

    def test_hero_uses_owner_provided_bilingual_slogan(self):
        self.assertIn('heroTitle: "Mọi ứng dụng Premium – Một nơi duy nhất."', self.js)
        self.assertIn('heroTitle: "All Your Premium Apps in One Place."', self.js)
        self.assertIn('data-i18n="heroTitle">Mọi ứng dụng Premium – Một nơi duy nhất.</h1>', self.html)

    def test_client_uses_only_declared_api_routes_and_order_payload(self):
        for route in ('"/api/config"', '"/api/products"', '"/api/orders"'):
            self.assertIn(route, self.js)
        self.assertIn("/api/orders/${encodeURIComponent(id)}", self.js)
        self.assertIn("/api/orders/${encodeURIComponent(id)}/payment", self.js)
        self.assertIn("({ product_id, quantity })", self.js)
        self.assertIn("JSON.stringify({ lines, locale: state.idempotencyLocale, access_token: state.accessToken, terms_version: state.termsVersion, terms_accepted: true })", self.js)
        self.assertIn('headers: { "Idempotency-Key": state.idempotencyKey }', self.js)
        self.assertIn('"Content-Type": "application/json"', self.js)
        self.assertIn("state.idempotencyLocale = state.locale", self.js)
        self.assertIn("new Uint8Array(32)", self.js)
        self.assertIn("state.accessToken = null", self.js)
        self.assertIn("locale: state.idempotencyLocale", self.js)
        self.assertIn("p.id ?? p.product_id ?? p.sku", self.js)
        self.assertIn("p.stock_count ?? p.stock", self.js)
        self.assertIn("normalizedProducts(Array.isArray(response) ? response : response?.products)", self.js)
        self.assertIn("name_vi: p.name_vi ?? p.name", self.js)
        self.assertIn("name_en: p.name_en ?? p.name", self.js)
        self.assertIn("const payment = order?.payment ?? order", self.js)

    def test_checkout_fails_closed_and_requires_explicit_mock_or_sandbox(self):
        self.assertIn('disabled data-i18n="checkout"', self.html)
        self.assertIn("config?.checkout_enabled === true", self.js)
        self.assertIn("config?.payments_enabled === true", self.js)
        self.assertIn("config?.terms_configured === true", self.js)
        self.assertIn('id="terms-accepted" type="checkbox" disabled', self.html)
        self.assertIn("byId(\"terms-accepted\").checked", self.js)
        self.assertIn("terms_version: state.termsVersion, terms_accepted: true", self.js)
        self.assertIn('id="terms-link"', self.html)
        self.assertIn('config?.mode === "MOCK" || config?.mode === "SANDBOX"', self.js)
        self.assertIn("state.modeValid && state.checkoutEnabled && state.paymentsEnabled && state.termsConfigured", self.js)
        self.assertIn("state.modeValid = false", self.js)
        self.assertIn("MOCK/SANDBOX only", self.js)

    def test_qr_never_uses_remote_host_or_generator(self):
        self.assertIn("safeImageSource(payment.qr_payload)", self.js)
        self.assertIn("url.origin === window.location.origin", self.js)
        self.assertIn("value.startsWith(\"//\")", self.js)
        self.assertIn("qrUnavailable", self.js)
        self.assertNotRegex(self.js, r"https?://")
        self.assertNotRegex(self.js, r"qrserver|quickchart|api\.qr")

    def test_user_and_order_data_are_inserted_as_text(self):
        self.assertNotRegex(self.js, r"\binnerHTML\b")
        self.assertIn("textContent =", self.js)
        self.assertIn("credentials: \"same-origin\"", self.js)
        self.assertIn('Authorization: `Bearer ${token}`', self.js)
        self.assertIn('type="password"', self.html)
        self.assertNotIn("?token=", self.js)
        self.assertNotRegex(self.html, r'<input[^>]+name="(?:password|otp|cookie|token)"')
        self.assertIn("không gửi mật khẩu", self.html.lower())
        self.assertIn("Telegram Stars", self.js)
        self.assertNotIn("tgb_", self.js)
        self.assertNotRegex(self.html, r"\b(?:OCB|VPBank|VietQR)\b")


if __name__ == "__main__":
    unittest.main()
