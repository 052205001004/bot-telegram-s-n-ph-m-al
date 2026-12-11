# Owner actions required — V10 staging gates

Updated 2026-12-11 22:30 Asia/Bangkok. Latest code commit `b934741ad00e18abed0a64f6455fb133adb2b8bb` is on `main`; Worker version `fbb03036` is Ready at 100% traffic. Telegram `/menu`, `/products`, `/search`, and `/product` have fresh visible MOCK replies. Public config confirms `PAYMENT_MODE=MOCK`, `SUPPLIER_MODE=MOCK`, `CHECKOUT_ENABLED=0`, and payments disabled. Secret values were not read. No real payment, supplier purchase, refund, or sale was performed.

## Credential and permission inventory

| Credential / permission | Service and status | Required now? | Can Codex complete it? | Owner action and what it unlocks |
|---|---|---:|---|---|
| `TELEGRAM_BOT_TOKEN` | Cloudflare Worker encrypted secret: present. Fresh `/start`, `/admin`, `/language`, `/menu`, `/products`, `/search`, and `/product` replies appeared through staging. Values were not read. | No replacement indicated | Yes, read-only command path verified | None. Do not resend or rotate unless Telegram reports it invalid or compromised. |
| `TELEGRAM_WEBHOOK_SECRET` | Cloudflare Worker encrypted secret: present. Fresh commands traversed the protected webhook and reached the RPC/outbox path. Values were not read. | No replacement indicated | Yes, runtime path verified | None. Do not resend or rotate absent a security reason. |
| Numeric owner Telegram ID → `TELEGRAM_ADMIN_IDS` | Not configured/verified. Username `@Lehoaibao09` is insufficient to identify the numeric ID. | Yes, before admin actions | No; needs owner identity proof | In one private Telegram interaction, send the implementation's one-time owner verification challenge from the owner's account. Then confirm the observed numeric ID before it is allowlisted. This unlocks private owner-only product/service/order commands. Never authorize by username. |
| `TELEGRAM_OWNER_CHAT_ID` | Not configured/verified in the Worker. | Yes, for owner notifications | No, until the owner ID is verified | Set it to the verified private chat ID in Cloudflare Worker Variables and Secrets. This unlocks deduplicated manual-service/order notifications. |
| `SUPABASE_SERVICE_ROLE_KEY` | Cloudflare Worker encrypted secret: present; Supabase staging receipts/outbox and live catalog calls confirm the staging RPC path is usable. | Yes, for current staging Worker | Already configured | None. Keep server-only; never place in browser or dashboard code. |
| `HITMEOW_API_KEY` | Not present in the Worker configuration. Earlier key was disclosed in chat and must be treated as compromised; it was not used in this check. No reviewed HitMeow Worker adapter or secret field currently exists. | Yes, for supplier read-only sync | No | Rotate/revoke it at HitMeow. Do not enter a replacement yet; first review and implement the official read-only adapter and its exact secret name. When that change is ready, enter the replacement only into the new encrypted Worker field shown by that reviewed deployment. Do not send it in chat. This unlocks authenticated catalog/price/stock/balance reads; purchase remains disabled. |
| `SEPAY_WEBHOOK_SECRET` | Encrypted Worker entry: present; matching SePay Test Mode value and current validity are unverified. | Yes, for SePay Test Mode E2E | Partly; owner must configure matching Test Mode webhook secret | In SePay Test Mode, set a newly generated HMAC key on the staging webhook and enter the same key as the encrypted Worker secret. This unlocks signed fake-event verification only. Never use live OCB banking credentials. |
| `WEBHOOK_EVENT_ENCRYPTION_KEY` | Encrypted Worker entry: present; format/decryption acceptance not verified in this check. Do not rotate without a data migration plan. | Yes, for safely storing test webhook payloads | Can validate in sandbox after review | No owner action unless the sandbox validation fails. This key must remain stable for existing encrypted rows. |
| `PAYMENT_MODE` | Worker variable is `MOCK`; public `/api/config` confirms MOCK and checkout/payment disabled. `POST /webhooks/sepay` returns `503 webhook_disabled` by design unless the mode is SANDBOX with required keys. | No, until the sandbox webhook is ready | Yes after signed Test Mode config is verified | Keep MOCK meanwhile. Only after the SePay Test Mode webhook/key are confirmed, change this Worker variable to `SANDBOX` while keeping `CHECKOUT_ENABLED=0` and DB `checkout_enabled=false`. This unlocks fake webhook intake, not checkout or real payment. |
| `OCB_ACCOUNT_NUMBER`, `OCB_VIRTUAL_ACCOUNT` | No values are configured or validated. The sample QR images are not evidence of a staging virtual account. | Not for current MOCK work; required for matched bank sandbox events | No | Use only SePay's documented Test Mode sandbox values if provided. Do not enter the owner's real bank account or test with a real transfer. |
| Telegram Stars test environment | No separate Telegram test bot/Stars sandbox credential verified. | Required only for Stars end-to-end test | No, until a test environment is available | Owner creates or selects a Telegram test bot/account with official test Stars, then provides access through the safe secret/configuration surface. Do not spend real Stars. |
| Cloudflare deployment permission | GitHub main integration and staging Worker deployment are active; latest version `fbb03036` has 100% traffic and maps to source SHA `b934741ad00e18abed0a64f6455fb133adb2b8bb`. | Yes, already available | Yes | None. Service runs in the `Production` environment label of the staging-named Worker; it is not authorization to deploy the production shop. |

## Consolidated owner handoff — only when each implementation is ready

1. **Owner Telegram identity:** after the one-time private identity challenge is implemented, open `@LHBAppPremiumAI_Bot` from the owner's logged-in Telegram account and send that challenge. Confirm the numeric ID observed in the private response before it is set as `TELEGRAM_ADMIN_IDS` and `TELEGRAM_OWNER_CHAT_ID`. Do not send an ID or credential in chat. Until then `/admin` intentionally reports that tools are disabled.
2. **HitMeow credential:** revoke/rotate the previously disclosed key at HitMeow. Do not enter a replacement until the official read-only adapter and its exact Cloudflare secret field are reviewed. Then enter it directly in that encrypted field, not in chat.
3. **SePay Test Mode:** provide a new matching HMAC value directly in the SePay Test Mode and Cloudflare encrypted staging secret fields when the sandbox integration is ready. The observed 503 was the expected MOCK guard; keep `PAYMENT_MODE=MOCK` until preflight.
4. **Terms and privacy:** review `docs/V10_TERMS_PRIVACY_DRAFT.md`, fill owner fields, and approve a version before any public sale.
5. **Stars sandbox and retention:** select an official test-bot/Stars environment; separately approve any retention or provider costs before public checkout.

No owner action is needed to fix the current Telegram token or webhook secret. The command-reply path is live; admin tools/language selection are not.

## Decisions and approvals still needed

1. Rotate the compromised HitMeow key and enter its replacement only after contract review and an exact encrypted Worker field are ready. No purchase will be made.
2. Complete owner Telegram identity proof through the one-time private challenge after that handler is implemented; do not infer numeric identity from `@Lehoaibao09`.
3. Configure matching SePay Test Mode HMAC only in the sandbox and encrypted Worker secret; keep MOCK until preflight.
4. Review the VI/EN Terms and Privacy Notice in `docs/V10_TERMS_PRIVACY_DRAFT.md` with qualified Vietnamese counsel; fill owner fields and approve before publishing.
5. Approve an affordable retention/backup plan and any provider fees or rate-limit overage before enabling public checkout.

## Remaining verified limits

- `/start`, `/admin`, `/language`, `/menu`, `/products`, `/search`, and `/product` have fresh live staging replies across the recorded checks. The latest catalog commands were served by Worker `fbb03036` at 100% traffic. `/admin` clearly says tools are not enabled; `/language` says selection is unavailable. Search/detail/catalog only return the labelled MOCK fixture. Cart, order history, wallet/credit, warranty, support workflows, Stars, and customer purchase/delivery still need separate implementation and acceptance. Product creation/state commands are guarded by `TELEGRAM_ADMIN_IDS`; they are not owner-verified or live-tested.
- The local admin reader is loopback-only and has no cloud admin access path. Cloud admin review remains unimplemented until a least-privilege server-side design is approved and implemented.
- No live HitMeow call was made. No SePay Test Mode signed event was run. No real bank transfer, Stars spend, supplier purchase, refund, or customer sale is allowed.
- Backup/restore has local isolated PostgreSQL evidence only; a cloud staging backup/restore rehearsal and retention policy remain open.

For local measurements and limits, see [V10 Local Performance Baseline](V10_LOCAL_PERFORMANCE_BASELINE.md). It can be rerun with `npm run test:postgres --prefix cloudflare/worker`; the harness binds its disposable PostgreSQL port to loopback and intercepts Worker network fetches.
