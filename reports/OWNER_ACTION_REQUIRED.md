# Owner actions required — remaining V10 gates

Local MOCK acceptance is complete for the available source boundary: the Worker-to-PostgreSQL fixture passes, the authenticated admin page reads the temporary PostgreSQL fixture with a least-privilege local role, and the local performance baseline is recorded. The admin DSN stays unset by default. No Supabase/Cloudflare runtime, live payment, real supplier call, or production traffic has been verified.

## Remaining owner decisions and credentials

1. **Rotate the HitMeow reseller key disclosed in chat.** Do not send its replacement in chat. Confirm the official API contract and wallet mapping with HitMeow, then store a new key only in an owner-controlled secret store. No authenticated supplier call was made.
2. **Set up dedicated SePay Test Mode OCB credentials and receiver.** Specify the sandbox VA behavior, exact payment-reference prefix, webhook secret and event contract through owner-controlled configuration. Do not use the live OCB account from screenshots.
3. **Select a non-production Supabase database environment and backup policy before applying the migration.** Project `dncznikfkuqdbtgmdmer` is Healthy in Mumbai but has no migrations/backups; its default branch is labelled production and no separate staging branch was present. The migration remains unapplied and checkout stays disabled.
4. **Complete Cloudflare staging deployment through an owner-approved route.** Workers source is not deployed. The empty Pages project `lhbapp-premium-preview` exists, but no asset or Worker is live. Direct upload is blocked until the owner enables “Allow access to file URLs” for the Codex extension; no permission was changed. Wrangler remained incomplete.
5. **Provide owner-authored VI/EN Terms, privacy and data-retention text** before considering checkout.
6. **Decide the secure cloud admin-review architecture.** The current reader intentionally accepts only a localhost PostgreSQL DSN and uses no `service_role`; it cannot connect to Supabase cloud. Cloud admin review remains unimplemented/unverified until a separate least-privilege server-side access path is approved and tested.
7. **Confirm provider fees, SePay overage exposure, backup retention and the zero-cost budget** before staging traffic. The free-plan label alone does not prove zero total cost.
8. Provide a Telegram bot token and verified numeric owner Telegram ID only through an owner-controlled secret mechanism if bot activation remains wanted. Bot creation/activation was not attempted.

Never use live bank transfers, supplier purchases, refunds or real sales for staging acceptance. Keep Telegram digital goods on Telegram Stars and checkout disabled until the owner gates above are resolved.

For local measurements and limits, see [V10 Local Performance Baseline](V10_LOCAL_PERFORMANCE_BASELINE.md). It can be rerun with `npm run test:postgres --prefix cloudflare/worker`; the harness binds its disposable PostgreSQL port to loopback and intercepts Worker network fetches.
