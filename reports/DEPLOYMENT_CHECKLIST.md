# Deployment checklist — current V10 staging

## Source and local verification

- [x] Started at `45f04deebd5fb85079f29e2fd98294e6b1ed1a77`; local main equalled fetched `origin/main`.
- [x] Preserved the existing untracked `work/` directory.
- [x] Added MIT offline VietQR generation with checked OCB BIN, receiver account match, numeric amount and bounded payment reference. Checkout requires valid sandbox settings and stays disabled otherwise.
- [x] Fixed replay Terms-version validation and deterministic UUID lock order in the mock SQL migration; denied public execution of its replay helper; added pre-intent payment timestamp review.
- [x] Focused Python migration/storefront contract tests: 13/13.
- [x] Cloudflare Worker tests: 17/17.
- [x] `npm audit --omit=dev`: 0 vulnerabilities.
- [ ] Full Python regression for this final continuation: run before commit.

## External runtime

- [ ] Supabase project `dncznikfkuqdbtgmdmer` is Healthy in Mumbai but has 0 migrations and 0 backups. Migration not applied. SQL Editor open; no runtime SQL test.
- [ ] Cloudflare has no Worker/Pages project; no public URL. Wrangler dry-run/install attempt stalled and was stopped.
- [ ] No SePay sandbox account/VA, reference prefix, webhook secret, or Test Mode callback configured.
- [ ] No Telegram bot token or verified numeric owner ID.
- [ ] No owner-authored VI/EN Terms or privacy/retention notice.

## Safety state

- [x] Worker stays `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`, `CHECKOUT_ENABLED=0`.
- [x] Supabase checkout default is false; schema constrains mode/source to MOCK.
- [x] No account keys/secrets copied to source. The supplier key disclosed in chat remains exposed and must be rotated.
- [x] No live transfer, supplier purchase, refund, sales opening or deployment performed.

See [V10 Cloud Staging Status](V10_CLOUD_STAGING_STATUS.md), [Owner Actions Required](OWNER_ACTION_REQUIRED.md), and [V10 Final Overnight Report](V10_FINAL_OVERNIGHT_REPORT.md).
