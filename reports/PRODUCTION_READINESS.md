# V10 production and staging readiness

Updated: 2026-12-11 (Asia/Bangkok)

## Decision

**PRODUCTION_READY = NO. STAGING_READY = PARTIAL.** The infrastructure can serve a read-only MOCK catalog, but the end-to-end payment, supplier, cloud admin and recovery gates are not complete. Checkout and payment acceptance remain disabled.

## Verified staging surface

- Supabase Free staging project `LHBAppPremiumAI-Staging` (`oniqwumjmixxfqxfkylj`) is Healthy. The mock-only migration, RLS, browser-role denial, and backend grants were verified. Production-labelled Supabase was not modified.
- Cloudflare Worker `lhbapp-premium-shop-staging` deployment `6d07f9b5` reads the labelled staging fixture. `/api/config` reports `MOCK`, `checkout_enabled:false`, and `payments_enabled:false`.
- Cloudflare Pages deployment `4f294984` at [lhbapp-premium-preview.pages.dev](https://lhbapp-premium-preview.pages.dev/) renders the fixture through `STOREFRONT_API` bound to that MOCK Worker. `/api/products` returns the fixture and checkout is disabled in the page.
- Checkpoint `1c4d722771f91cc383aa401fcecaab349b919e44` is pushed and matched `origin/main`. GitHub Actions run [48743217041](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48743217041) passed both Python and Worker/PostgreSQL jobs on that exact SHA. The Pages preview serves both requested hero slogans; live `/api/config` remains MOCK with checkout/payments false and `/api/products` returns only the labelled fixture.
- Latest local checkpoint regression: Python 435/435 (101.986 s); focused supplier/purchase/checkout 52/52; migration contracts 9/9; Worker + Pages proxy 23/23; `npm run check`; isolated PostgreSQL Worker→DB E2E/backup/admin 1/1; slogan source tests 6/6. One preceding full run hit Windows socket 10053 in a Web Admin test; that test passed alone and the following full run passed. GitHub Actions run [48743217041](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48743217041) passed on source SHA `1c4d722771f91cc383aa401fcecaab349b919e44`; docs-only run [48743555030](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48743555030) also passed.

## Open acceptance gates

- **Payments:** SePay Test Mode has no accepted webhook or cloud payment ledger event. A previous fake event was rejected and another received `webhook_disabled`. The exposed sandbox HMAC must be safely replaced before retry. No payment has been confirmed.
- **Supplier:** HitMeow's key-to-wallet relationship and official reseller contract are unverified. The key disclosed in chat was not used and must be replaced before authenticated read-only access. No supplier purchase or balance check occurred.
- **Telegram:** `@LHBAppPremiumAI_Bot` has not been activated or live-verified. No token was created or entered; Telegram digital goods remain on Stars.
- **Cloud admin:** Only the local authenticated, read-only MOCK reconciliation view is verified. There is no cloud owner-authenticated admin path, remote reconciliation, or deployed admin URL.
- **Recovery:** Local PostgreSQL dump/restore passed on disposable databases. Supabase cloud backup retention, restore and recovery time have not been tested.
- **Terms and privacy:** The VI/EN draft is not approved, published or configured as active Terms. Owner fields and policy decisions remain outstanding.
- **Cost:** Supabase and Cloudflare dashboard showed Free plans, but provider, banking and SePay overage fees have not been confirmed. Total zero-cost operation is not proven.

## Security and transaction boundary

Worker checkout is disabled in runtime config and database defaults. Supplier mode is MOCK. The Pages proxy rejects SePay webhook paths and forwards only to the MOCK Worker. No secret is present in storefront code. Supabase service credentials remain in encrypted Worker secret storage, not frontend bindings. A previously exposed Supabase staging key was revoked. The exposed HitMeow key and SePay Test Mode HMAC still require replacement before further authenticated tests. Do not share either replacement in chat.

No real payment, purchase, refund, wallet top-up, customer delivery, sales opening, paid plan, or production deployment was performed. This report does not claim live or production acceptance and does not change the V9.1 parity denominator.

## Security review follow-ups

- Public Worker endpoints have no configured request rate limit. Verify the feature and plan in the account, configure limits for catalog/order/webhook routes, then verify behavior before enabling checkout.
- Follow-up migration `20261211000200_limit_staging_service_role.sql` is locally tested and applied to staging. SQL assertions verified limited product/settings column reads, no direct table writes or order reads, required RPC execution, and the Worker continues to read the mock fixture. The server key remains encrypted and backend-only. This is staging ACL evidence, not production security certification.
- Cloud backup/restore, token permissions/expiry, SePay overage, OCB/VA fees, and total operating cost remain unverified.
