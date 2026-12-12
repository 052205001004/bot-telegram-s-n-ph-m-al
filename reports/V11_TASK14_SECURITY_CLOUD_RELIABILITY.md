# V11 Task 14 — Security, cloud reliability and backup

**Review date:** 2026-12-12 (Asia/Bangkok)
**Scope:** static source review of `main`, read-only Supabase staging catalog/advisors/log aggregates, and isolated local PostgreSQL 16 fixtures. No live payment, cloud mutation, deployment, or credential use was performed.

## Summary

No critical or warning-level Supabase advisor finding was returned. Read-only catalog checks found RLS enabled on every public table, no direct table read for `anon`/`authenticated`, and no public `SECURITY DEFINER` RPC executable by browser roles. The local PostgreSQL mock integration and backup/restore drill passed. This does **not** establish Cloudflare's active version, traffic, real Telegram response delivery, cloud backup/restore, or public-launch readiness.

### Confirmed controls

- `cloudflare/worker/src/index.mjs:483-560`: Telegram Login HMAC validation checks recent `auth_date`, owner numeric ID allowlist, signed short-lived session, and `Secure; HttpOnly; SameSite=Strict` cookie. Admin write methods enforce same-origin requests; session checks are server-side.
- `cloudflare/worker/src/index.mjs:107,683-740`: constant-time comparisons and authenticated Telegram webhook handling with bounded request parsing; payment/checkout remains disabled in staging configuration.
- `cloudflare/worker/src/index.mjs:1133-1174`: durable outbox handling treats uncertain Telegram delivery as review-required instead of blindly retrying a possibly delivered message. Cron recovery is bounded to one dispatch per run, with stale-job recovery through database RPCs.
- `cloudflare/worker/src/index.mjs:1386-1410`: security headers include CSP, `nosniff`, `no-referrer`, restrictive permissions, HSTS; CORS only reflects explicitly configured origins and is empty by default in the reviewed Wrangler config.
- SQL review and staging catalog checks found parameterized RPC requests, no user-input-built dynamic SQL in reviewed migrations, no browser role access to direct cost/order/receipt data, and service-role-only access for the reviewed administrative RPCs.
- Order/payment/inventory idempotency and ownership checks are covered by local PostgreSQL 16 mock integration fixtures. This is source/test evidence, not proof of live cloud behavior.

## Findings and residual risks

### SEC-14-01 — Cloudflare production-like runtime state is unverified (Medium)

**Evidence:** `npx wrangler whoami` reports the stored authorization expired; command is non-interactive. Therefore active deployment version, traffic allocation, Worker logs, rollback target and live request status could not be read. Source `cloudflare/worker/wrangler.toml` requests a one-minute Cron and sets MOCK/checkout-off, but source configuration is not runtime evidence.
**Impact:** a Ready build or public asset response cannot prove the intended Worker version is serving webhook/API traffic; incident triage and rollback confidence are limited.
**Action:** owner must restore the existing least-privilege Cloudflare CLI/dashboard session. Then read-only verify active deployment, traffic percentage, recent request/error telemetry, Cron and rollback revision before any staging deploy. No deployment was attempted.

### SEC-14-02 — Public catalog endpoint has no application-level rate limit/cache (Medium)

**Evidence:** `cloudflare/worker/src/index.mjs:1318-1322` calls `supabaseProducts(env)` for each `GET /api/products`; no route-level cache or rate limiter is present in the Worker source.
**Impact:** repeated anonymous catalog reads can amplify Supabase requests and latency. Data returned is public catalog only; checkout is gated off.
**Action:** before public launch, validate a bounded public cache with explicit invalidation/versioning or configure a no-cost Cloudflare rate rule if available in the account plan. Do not add a process-local limiter as a security boundary. No performance change was made without runtime traffic evidence.

### SEC-14-03 — Admin CSP retains `unsafe-eval` for legacy Telegram Login widget (Medium)

**Evidence:** `cloudflare/worker/src/index.mjs:1391-1397` scopes `script-src ... 'unsafe-eval'` to the Admin document to support Telegram's legacy login widget. The storefront/API CSP does not include it. Static review found dynamic Admin fields escaped before `innerHTML`; no exploitable XSS was confirmed in this review.
**Impact:** if an Admin DOM injection defect is introduced later, this policy weakens script execution protection on that page.
**Action:** consider replacing the widget with a compatible non-eval login flow or validate a stricter policy against current Telegram login behavior; deploy only after owner login compatibility tests.

### SEC-14-04 — Supabase Free has no automated backup (Medium)

**Evidence:** Supabase staging is on Free; official guidance says Free projects have no automatic backups and should export manually. No cloud dump/restore was run. See [Supabase Free plan backups FAQ](https://supabase.com/kb/faqs/platform/free-plan-backups) and [Database Backups](https://supabase.com/docs/guides/platform/backups).
**Impact:** local fixture recovery does not protect staging data or establish a cloud RPO/RTO.
**Action:** owner must choose an approved encrypted offsite destination, retention and access policy before configuring exports. No R2 bucket or paid resource was created.

### SEC-14-05 — Terms/privacy draft and retention periods need owner/counsel decisions (Medium)

**Evidence:** `docs/V10_TERMS_PRIVACY_DRAFT.md` is explicitly marked DRAFT; legal identity, contacts, service warranties/refund SLA, child safeguards, retention periods and effective version remain placeholders. See retention matrix added below in the draft.
**Impact:** the terms are not publishable, and a public checkout/data-retention policy cannot be treated as approved.
**Action:** owner and qualified Vietnamese counsel complete the data-purpose/legal-basis and retention decisions, then approve a version. Keep the draft unpublished and checkout disabled until implementation matches it.

### SEC-14-06 — Twelve foreign-key indexes are reported missing (Info)

**Evidence:** Supabase performance advisor returned 12 `unindexed_foreign_key` informational items. Read-only row estimates queried for the relevant `web_store_*` tables were zero.
**Impact:** joins/deletes can degrade if these relations grow; current evidence does not show a material production workload or justify a migration.
**Action:** retain the advisor list and add indexes only after representative data/query plans establish benefit. No migration was applied.

### SEC-14-07 — Untracked local artifact contains token-shaped strings (Medium, unconfirmed)

**Evidence:** the pre-existing, untracked `work/swagger-ui-init.js` contains seven strings matching a 52-character `tgb_...` pattern. This file is under the explicitly preserved `work/` directory and is not part of the tracked `HEAD`; its values were not printed or used. The scan cannot establish whether these are real credentials or placeholders.
**Impact:** if any value is a live Telegram bot token, sharing or later staging the artifact could expose it.
**Action:** do not stage/share this artifact. Owner should review it locally and revoke any real token found; do not paste values into chat. The historical HitMeow key exposed in conversation remains compromised and must not be reused. Wrangler auth expiry also prevents inspection of encrypted Cloudflare secret values.

## Cloud reliability and performance evidence

- Supabase 24-hour aggregate logs queried for 2026-12-11 03:40Z through 2026-12-12 03:40Z showed grouped edge statuses: 5,965 HTTP 200, 5 HTTP 400, 1 HTTP 401, 69 HTTP 403, 18 HTTP 404, and no 5xx in that aggregate. These are Supabase edge/Data API logs, **not Cloudflare Worker invocation logs**; they do not prove Worker latency or Telegram delivery.
- Supabase log `response.origin_time` grouped percentiles were returned, but the unit/meaning was not independently confirmed; no unit is asserted here.
- Local-only benchmarks from the PostgreSQL mock harness: 25-product catalog p95 0.815 ms; mock webhook RPC p95 1.187 ms; loopback Admin/PostgreSQL p95 65.03 ms. Machine-local fixture measurements are not Cloudflare/Supabase production performance claims.
- No dedicated Worker `/healthz` exists. `/api/config` is configuration output, not a Worker+database readiness check.
- Telegram uncertain-send behavior deliberately avoids infinite retries and potential duplicate messages; affected records are reviewable. Live pending-update/outbox state could not be checked without Cloudflare runtime access and safe Telegram credential access.
- Rollback procedure: preserve last known-good Worker deployment; after restoring Cloudflare access, verify active traffic before deploy, use Wrangler/dashboard rollback to that version if staging checks fail, then re-check traffic and smoke endpoints. Do not infer rollback availability from a local build.

## Verification limits and final status

| Area | Status | Evidence class |
|---|---|---|
| RLS and browser/RPC grants | PASS for inspected staging catalog | Live read-only catalog inspection |
| Security headers, Admin auth/CSRF, webhook validation, bounded outbox behavior | PASS by source review and existing tests | Source/test, not live request proof |
| Local PostgreSQL backup/restore and no duplicate fulfillment after restore | PASS | Fixture-only local integration |
| Cloudflare active Worker / traffic / logs / rollback | BLOCKED | Wrangler authorization expired |
| Supabase cloud backup/restore / RPO / RTO | BLOCKED | No cloud backup taken; Free plan has no automatic backup |
| Live Telegram delivery and webhook recovery | NOT VERIFIED | No real send/getWebhookInfo in this review |
| Public launch/privacy approval | BLOCKED | Owner/counsel placeholders remain |

No cloud mutation, migration, deploy, secret access, payment, purchase, refund, or checkout enablement occurred in Task 14.
