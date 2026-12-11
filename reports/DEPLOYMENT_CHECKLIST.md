# Deployment checklist — current V10 staging

## Source and local verification

- [x] Started at `f01f15dc6d50b457c22d1080d9a61aaba4bd819e`; local main equalled `origin/main`.
- [x] Preserved the existing untracked `work/` directory.
- [x] Added MIT offline VietQR generation with checked OCB BIN, receiver account match, numeric amount and bounded payment reference. Checkout requires valid sandbox settings and stays disabled otherwise.
- [x] Fixed replay Terms-version validation and deterministic UUID lock order in the mock SQL migration; denied public execution of its replay helper; added pre-intent payment timestamp review.
- [x] Focused Python migration/storefront contract tests: 13/13.
- [x] Cloudflare Worker tests at earlier source checkpoint: 18/18; latest compatibility suite: 19/19.
- [x] `npm audit --omit=dev`: 0 vulnerabilities.
- [x] Previously reported Python regression 432/432 and Worker 18/18 remain valid for unchanged source checkpoint `f01f15d`.

## External runtime

- [x] Created separate Supabase Free staging project `oniqwumjmixxfqxfkylj`; applied `20261211000100_web_store_mock_sandbox.sql` successfully.
- [x] Read-only staging SQL verified `MOCK:false`, one mock product and inventory fixture, RLS on all 10 `web_store_*` tables, browser-role SELECT revoked, and `service_role` SELECT/RPC grants present.
- [x] Deployed Worker Assets preview `lhbapp-premium-shop-staging` at https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/ using the owner-created narrow deploy token.
- [x] Configured Supabase staging URL and replacement server key in Cloudflare Worker secret storage; the Worker returned the seeded mock catalog. Follow-up migration `20261211000200_limit_staging_service_role.sql` is applied and verified: selected-column catalog/settings reads and required RPC execution remain; direct order reads and table writes are denied.
- [x] Git-connected Pages project `lhbapp-premium-preview` at https://lhbapp-premium-preview.pages.dev/ serves the storefront from `main` and the MOCK Worker Service Binding; checkout/payments are disabled.
- [x] SePay Test Mode enabled; fake OCB sandbox account created; Test Mode payment-code prefix `LHB` and 16-character suffix saved; QR preview generated for a mock 159,000 VND order.
- [ ] No SePay Test Mode webhook or simulated transaction/event yet; public Worker callback URL now exists.
- [ ] Telegram BotFather did not list the requested `@LHBAppPremiumAI_Bot`; no bot/token was created and no web-app connection granted.
- [ ] No owner-approved VI/EN Terms or privacy/retention notice yet.
- [x] Created a bilingual VI/EN Terms and Privacy draft for owner/legal review at `docs/V10_TERMS_PRIVACY_DRAFT.md`; not approved, published, or wired into consent.

## Safety state

- [x] Worker stays `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`, `CHECKOUT_ENABLED=0`.
- [x] Supabase checkout default is false; schema constrains mode/source to MOCK.
- [x] No Supabase key or other secret is stored in source. The initial staging key shown in a tool snapshot was revoked; only the replacement remains configured.
- [x] No live transfer, supplier purchase, refund, or sales opening. Worker deployed as a MOCK staging preview only; checkout remains disabled.

See [V10 Cloud Staging Status](V10_CLOUD_STAGING_STATUS.md), [Owner Actions Required](OWNER_ACTION_REQUIRED.md), and [V10 Final Overnight Report](V10_FINAL_OVERNIGHT_REPORT.md).
