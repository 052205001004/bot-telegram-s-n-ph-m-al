# Deployment checklist — current V10 staging

## Source and local verification

- [x] Started at `f01f15dc6d50b457c22d1080d9a61aaba4bd819e`; local main equalled `origin/main`.
- [x] Preserved the existing untracked `work/` directory.
- [x] Added MIT offline VietQR generation with checked OCB BIN, receiver account match, numeric amount and bounded payment reference. Checkout requires valid sandbox settings and stays disabled otherwise.
- [x] Fixed replay Terms-version validation and deterministic UUID lock order in the mock SQL migration; denied public execution of its replay helper; added pre-intent payment timestamp review.
- [x] Focused Python migration/storefront contract tests: 13/13.
- [x] Cloudflare Worker tests: 17/17.
- [x] `npm audit --omit=dev`: 0 vulnerabilities.
- [x] Previously reported Python regression 432/432 and Worker 18/18 remain valid for unchanged source checkpoint `f01f15d`.

## External runtime

- [x] Created separate Supabase Free staging project `oniqwumjmixxfqxfkylj`; applied `20261211000100_web_store_mock_sandbox.sql` successfully.
- [x] Read-only staging SQL verified `MOCK:false`, one mock product and inventory fixture, RLS on all 10 `web_store_*` tables, browser-role SELECT revoked, and `service_role` SELECT/RPC grants present.
- [ ] Cloudflare GitHub integration is connected and scoped to `052205001004/bot-telegram-s-n-ph-m-al`; Worker setup is ready, but deployment is paused because Cloudflare's default token would grant persistent account-wide writes across multiple services and all zone routes. No token or deployment was created.
- [x] SePay Test Mode enabled; fake OCB sandbox account created; Test Mode payment-code prefix `LHB` and 16-character suffix saved; QR preview generated for a mock 159,000 VND order.
- [ ] No SePay Test Mode webhook or simulated transaction/event yet; no public Worker callback exists.
- [ ] Telegram BotFather did not list the requested `@LHBAppPremiumAI_Bot`; no bot/token was created and no web-app connection granted.
- [ ] No owner-approved VI/EN Terms or privacy/retention notice yet.
- [x] Created a bilingual VI/EN Terms and Privacy draft for owner/legal review at `docs/V10_TERMS_PRIVACY_DRAFT.md`; not approved, published, or wired into consent.

## Safety state

- [x] Worker stays `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`, `CHECKOUT_ENABLED=0`.
- [x] Supabase checkout default is false; schema constrains mode/source to MOCK.
- [x] No account keys/secrets copied to source. The supplier key disclosed in chat remains exposed and must be rotated.
- [x] No live transfer, supplier purchase, refund, sales opening, Worker deployment, or production change performed.

See [V10 Cloud Staging Status](V10_CLOUD_STAGING_STATUS.md), [Owner Actions Required](OWNER_ACTION_REQUIRED.md), and [V10 Final Overnight Report](V10_FINAL_OVERNIGHT_REPORT.md).
