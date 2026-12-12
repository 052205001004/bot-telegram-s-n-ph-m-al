# Owner actions required — current V11 final acceptance

V11.1 follow-up: Cloudflare Dashboard access is available and staging is serving Telegram replies. Local Wrangler still requires authentication for CLI operations. See [current staging verification](V11_1_FINAL_ACCEPTANCE.md) and [remaining blockers](V11_1_REMAINING_BLOCKERS.md). A local pattern-only check of the previously flagged Swagger file found no matches for the checked token shapes. It cannot establish whether an earlier copy contained a genuine credential.

Updated 2026-12-12 (Asia/Bangkok). The latest Cloudflare CLI check reports expired authorization. Older deployment/runtime statements in historical handoffs are not current verification. No credential value is reproduced here.

## Required to close V11 live acceptance

1. **Cloudflare staging access:** restore the existing least-privilege Wrangler/dashboard session for `lhbapp-premium-shop-staging`. Then verify active version, traffic allocation, request/error logs, webhook configuration and Admin staging. Do not create broader account tokens or change secrets just to reauthenticate.
2. **Telegram runtime:** after Cloudflare access is restored, check webhook and active Worker; send fresh `/start`, `/menu`, `/products`, `/search`, `/admin`, and `/language` from the authorized test account. Capture bot-authored replies and sanitized runtime evidence. The current gate remains NOT VERIFIED because the owner reported no response and no current cloud session is available.
3. **Untracked local artifact:** review `work/swagger-ui-init.js` on this machine without copying any values into chat or GitHub. It contains strings matching a Telegram token shape. If any are actual tokens, revoke them through Telegram and secure the local copy under the owner's retention policy. Preserve `work/` until reviewed.
4. **HitMeow credential:** revoke the key previously disclosed in chat. Do not send a replacement in chat; configure it only after HitMeow/CanBoSo relationship and adapter are verified, through a reviewed server-side encrypted staging secret. No supplier purchase is authorized.
5. **SePay Test Mode:** the existing API key is masked and was not read. API connection, authenticated query, matching HMAC, actual sandbox webhook and OCB sandbox E2E remain unverified. Enter test credentials only in a reviewed encrypted staging field; do not enable Live Mode or use a real transfer.
6. **Telegram Stars:** provide/authorize an official Stars test bot/environment only if sandbox transaction proof is required. Do not spend real Stars.
7. **Terms and Privacy:** complete seller/controller identity and contacts; have qualified Vietnamese counsel review VI/EN terms, purposes/legal basis, data flows, customer rights, age safeguards, refund/warranty/SLA and retention matrix. Approve a version before publication. The current draft is not approved.
8. **Backup policy:** choose an encrypted offsite destination, schedule, retention/deletion rules, access principals and recovery target. Supabase Free has no automatic backup; no cloud backup or R2 resource was created. Keep restore drills isolated; never overwrite active staging.

## Owner decisions still open

- Retention durations and deletion triggers for abandoned carts, orders/accounting, payment events, support/warranty, Telegram receipts, audit logs and backups.
- Approved product/service categories, provider/customer-data flows, warranty periods, refund/compensation policy, customer support/privacy contacts and complaint process.
- Whether approved Admin V2.4.2 presentation may be reconstructed from its demo bundle without importing customer pages or mock/localStorage authorization. Task 11 currently marks exact visual integration partial.
- Backup RPO/RTO and whether any paid plan/storage may be considered later. This handoff creates no cost-bearing resource.

## Current operational gates

- Keep `CHECKOUT_ENABLED=0`, `PAYMENT_MODE=MOCK`, supplier purchasing disabled, and sales closed.
- Staging Admin route: [https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/admin](https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/admin). URL knowledge is not current uptime or authenticated-login verification.
- Current Cloudflare active version, traffic split, runtime log, webhook status and live Telegram response were not verified in Task 14/15.
- Local source tests and isolated backup/restore are verified; they need no owner action.

See [V11 final acceptance](V11_FINAL_ACCEPTANCE.md), [morning summary](V11_MORNING_SUMMARY.md), [Task 14 security report](V11_TASK14_SECURITY_CLOUD_RELIABILITY.md), and [Task 14 backup/restore report](V11_TASK14_BACKUP_RESTORE.md).
