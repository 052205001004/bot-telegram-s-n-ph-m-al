# Owner actions required — V10 staging continuation

1. **Rotate the HitMeow reseller key exposed in chat.** Do not send the replacement in chat. Enter it only into an owner-controlled secret store after HitMeow confirms the contract and wallet mapping. No authenticated supplier call was made.
2. **Configure a dedicated SePay Test Mode OCB destination and secrets.** Provide the sandbox receiver account number, VA behavior, exact reference prefix, webhook secret and event contract through owner-controlled secrets. Do not use the live OCB account shown in prior screenshots for testing.
3. **Apply the mock-only migration** `supabase/migrations/20261211000100_web_store_mock_sandbox.sql` to Supabase project `dncznikfkuqdbtgmdmer`. The dashboard reports Healthy in Mumbai and no migrations/backups. The SQL Editor is open, but this agent could not transfer the local migration into it, so it has not run. Checkout defaults to disabled and migration mode is constrained to MOCK.
4. **Authenticate Wrangler or deploy from Cloudflare dashboard** after confirming the free plan and deployment path. The Cloudflare account currently has no Worker/Pages project. The npm Wrangler attempt stalled before a dry-run; no deployment occurred.
5. **Provide owner-authored VI/EN terms and privacy/retention text** before enabling checkout. Terms and privacy wording in source remains draft.
6. Confirm provider fees, SePay overage exposure, zero-cost budget and backup retention before any staging traffic.
7. Provide a Telegram bot token and a verified numeric owner Telegram ID only through an owner-controlled secret mechanism if bot activation remains wanted. Bot creation/activation was not attempted.

No owner action is needed for the local QR encoder source. Its mock fixture is tested with OCB BIN 970448 and cannot enable checkout without the missing sandbox configuration.

Never use live bank transfers, supplier purchases, refunds or real sales for staging acceptance. Keep Telegram digital goods on Telegram Stars.
