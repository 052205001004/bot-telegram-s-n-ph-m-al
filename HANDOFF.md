
## Session migration package — 2026-12-12

The consolidated continuation package is in [docs/session-handoff/00_START_HERE.md](docs/session-handoff/00_START_HERE.md). It verifies main/origin at `c9c5d608df6358165b440332edd3ab649fe93be8`, records the untracked work directories and historical worktrees, and includes a bootstrap prompt for the next chat in the same `bot telegram` project. The package does not authorize new business work; the owner will provide V11.1 after loading it.

## V11 Task 15 — final acceptance checkpoint — 2026-12-12

Latest tested source checkpoint: `6c8f6bbd03a5e45d7e4b335d5e1e02ef4e201a1b`; exact-SHA Actions [48931671511](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48931671511) passed 456 Python, 51 Worker and 1 PostgreSQL integration test (508 total, zero failures). The latest main handoff checkpoint is a documentation-only refresh after that source commit. Strict final gate register remains 2/15 scoped PASS, 13/15 not passed; production is not ready. Tests do not prove current Cloudflare traffic, live Telegram replies, authenticated staging Admin, HitMeow, Stars or SePay sandbox. Wrangler auth expired. Preserve MOCK/checkout-off, `work/`, `UNIVERSAL_CHATGPT_SKILL_BRIDGE/`, and separate website branch boundary. Owner actions: `reports/OWNER_ACTION_REQUIRED.md`.

## V11 Task 12 checkpoint — 2026-12-12

Task 12 reuses the existing local append-only financial ledger, separate currency books, evidence-bound expenses, owner-controlled refund approvals, non-cash compensation credit, explicit/unknown warranty policy state, customer-owned tickets, and support contact `@Lehoaibao09`. Added filtered CSV/XLSX export and owner-authenticated store-level operating expense entry with evidence, idempotency, and audit. Latest Admin/ledger tests passed 50/50; exact-SHA CI passed 508/508 across Python, Worker and PostgreSQL. This is local MOCK evidence; no cloud ledger integration, staging mutation, payment/refund, credit issuance, or deployment occurred.

This is a partial task checkpoint. Worker/Supabase Admin still has a VND-only bounded ledger read and lacks shared warranty ownership, complete cloud cost completeness/net-profit reporting, and finance exports. See [Task 12 report](reports/V11_TASK12_FINANCIAL_WARRANTY_SUPPORT.md). Task 13 source/mock work is recorded in [Task 13 report](reports/V11_TASK13_SEPAY_OCB_SANDBOX.md); actual SePay Test Mode authentication/delivery remains blocked. Task 14 security controls and local backup drill are recorded in [security report](reports/V11_TASK14_SECURITY_CLOUD_RELIABILITY.md) and [backup report](reports/V11_TASK14_BACKUP_RESTORE.md); active Cloudflare telemetry, cloud backups, and owner/counsel privacy decisions remain blocked. Keep checkout and live financial actions disabled.

## V11 Task 09 checkpoint — 2026-12-12

Owner manual-service support reuses the canonical product/order/job model. Worker unit tests pass 50/50 and isolated PostgreSQL 16 Worker E2E passes 1/1, including capacity enforcement, owner-only actions, customer notices, idempotency and refund decision without money movement. Migration `20261212004000_owner_manual_service_management.sql` is applied once on staging (migration version `20261212020123`); RLS, service-role-only RPC access and MOCK/checkout-off are verified. Source commit `6017107e285c7f4afa1787101430e072adb028b1` is pushed and remote-matched; exact-SHA Actions run [48917215229](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48917215229) passed. See [Task 09 report](reports/V11_TASK09_MANUAL_SERVICES.md). Live Worker rollout and Telegram proof remain unverified. Keep all purchases, refunds and checkout disabled.

## V11 Task 08 checkpoint — 2026-12-12

The existing Python/local `InternalInventory` module is extended with schema v3 batch cost/received date, expiry-first allocation, quarantine/defective states, masked preview before CSV/XLSX/manual import, low-stock warnings, aggregate CSV export and mock inventory cost ledger recording. Test evidence: `test_internal_inventory` 15/15 and `test_admin_web` 41/41. Only isolated SQLite MOCK fixtures were used; no real stock was imported.

Limit: Admin V2.4.2 on the shared Worker/Supabase backend still exposes inventory as read-only. This task closes the existing local module scope, not shared cloud inventory. Local reservations occur after mock payment confirmation, so no pending-payment inventory hold exists to expire; expiry is committed before attempting reservation/payment. Paid stock stays bound to its order for delivery or owner review. Checkout/live supplier operations remain disabled.

See [Task 08 report](reports/V11_TASK08_LOCAL_INVENTORY.md), [V11 progress](reports/V11_OVERNIGHT_PROGRESS.md), and [Task list](TASKS.md). Commit/push and exact-SHA CI status are in the progress report.

# Latest V10.7 checkpoint — 2026-12-12

Telegram menu checkpoint `76114e5773a0455f0b1f02925aebbe2f3bca0b8c` is included in pushed `main` SHA `0c06a32b04ab3befdcfab2a2b012fbe23fd4c911`, which matches `origin/main`: branded `/start` has inline buttons for products, categories, search, language, and support; the shared Worker routes private callbacks through Supabase RPC/outbox. Migration `20261212000400_telegram_inline_store_menu.sql` is applied to `LHBAppPremiumAI-Staging`; migration history records `20261211211202`. Postflight confirms 12 security-definer RPCs, RLS on new tables, no `anon`/`authenticated` execute grants, and checkout remains disabled in MOCK. Tests after migration: Worker **46/46**, syntax check passes, isolated PostgreSQL E2E **1/1**. No exact-SHA Actions run is visible yet. Wrangler and dashboard browser access are unavailable in this chat; public `/api/config` returns HTTP 200 with MOCK/checkout-off but does not establish deployment version or traffic. No post-migration live Telegram menu reply is verified. Cart, customer order history/account and warranty remain open. Keep checkout/payment MOCK and disabled.

Historical SePay setup evidence showed Test Mode at 7/8 steps with the active API key masked. SePay MCP is now connected for read-only documentation, not for API Access token verification. The Worker has no reviewed SePay read-only API adapter or API-key secret; do not store an unused key. Actual Test Mode API authentication/listing and webhook delivery remain unverified. See the authoritative [V11 Task 13 report](reports/V11_TASK13_SEPAY_OCB_SANDBOX.md). No production payment was sent.

`main` is at `595b45d6bea3fe5bf79da9cce7bb55f8e11d5c0d`, pushed and matched to `origin/main`; GitHub Actions `48855395602` passed. The approved Admin-only UI shares the Worker and Supabase staging backend; no customer storefront was imported and `website-ban-al-va-premium` was not changed. Cloudflare deployment row `11d32072`, linked to this exact SHA, is Ready at 100% traffic. Owner Telegram Login now reaches the authenticated dashboard after the CSS visibility fix below.

The deployed inventory slice adds a read-only count projection for `LOCAL_INVENTORY`; owner-authenticated `/api/admin/session`, overview, and inventory requests returned 200 in Chrome, and the inventory view rendered the staging fixture (`V10-MOCK-159K`, 1 on hand, 0 reserved, 1 available). Logged-out APIs still fail closed. `/api/config` remains MOCK with checkout/payments disabled. Local tests: Worker **45/45**, Storefront source **8/8**, check/syntax, PostgreSQL 16 integration **1/1**. Stock write/import actions remain disabled. Checkout/payment/supplier actions remain disabled. See [V10.7 Admin status](reports/V10_7_ADMIN_INTEGRATION_STATUS.md), [Admin API contract](docs/ADMIN_API_CONTRACT.md), and [TASKS](TASKS.md).

The isolated PostgreSQL fixture verifies 3 on hand, 1 reserved and 2 available; the live staging fixture is 1 on hand, 0 reserved and 1 available. Worker tests 45/45, Storefront source tests 8/8, Worker checks/syntax and PostgreSQL integration 1/1 pass. Stock adjustment/import remains disabled pending an atomic inventory ledger. Owner-authenticated dashboard and inventory reads are verified; protected mutations remain untested in the live browser.


## V10.7 manual-service Admin checkpoint — 2026-12-12

- Added an owner-only Admin queue and state transitions for already-paid manual-service orders, on the existing Worker/Supabase backend. The redacted queue does not return customer PII, order access tokens or delivery payloads. Marking completed/rejected does not call HitMeow, issue a refund, or change financial ledger entries.
- Local PostgreSQL 16 Worker integration passed with fixture payment and order data; it covers queue redaction, state consistency, replay/conflict handling, and anonymous RPC denial. Worker unit suite **45/45**, storefront source checks **7/7**, Worker syntax/check and `git diff --check` pass. GitHub Actions `48844408127` passed for `c85b6b2`; `48846124343` passed for CSP commit `36fe818`.
- BotFather confirmed `/setdomain` for `lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev`. The initial Admin widget was blocked by CSP eval; an Admin-only CSP exception fixed button rendering. The Telegram authorization page now asks for owner sign-in. No phone number or login code was entered; the live owner session and data flows still need owner completion.
- Migration `20261212000200_admin_manual_services.sql` was applied to the verified staging project; postflight confirms both RPCs, anon/authenticated denial, service_role permission, `MOCK:false`, and zero cloud orders. Cloudflare deployed `c85b6b2` as `c6d73e6e` at 100%, then `36fe818` as `c3532e8c` at 100%. Live `/admin` and `/admin.js` return 200; logged-out session returns 401; checkout/payment remain disabled. Preserve existing untracked `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/`.

## V10.7 Admin integration continuation — 2026-12-12

- Source checkpoint `84b67019c99c9c5ee88f4bcfdfbc9c35b1384b43` is pushed to `main`; GitHub Actions run `48841509401` passed on that exact SHA. The V2.4.2-style Admin shell and owner-only Worker APIs share the existing backend. The customer website branch was not touched.
- Applied `20261212000100_admin_dashboard_core.sql` to Supabase staging project `LHBAppPremiumAI-Staging` (`oniqwumjmixxfqxfkylj`). Supabase reported success; read-only checks confirm tables and RLS, `anon` RPC denial, and `MOCK:false`. Do not rerun this migration. Local PostgreSQL integration covers complete role grants and Admin mutation replay.
- Cloudflare staging Worker version `085082fe` for that source checkpoint initially had 100% traffic. Direct HTTP checks found `/admin` returning `307 Location: /admin`; `/api/admin/session` returned expected `401` while logged out. Root cause was rewriting `/admin` to `/admin.html` before the Static Assets binding canonicalized it. Fix is in `9f7898981b1b993ac47f7d780fcdfecb900c8da1`; after deploy, live `/admin` returned HTTP 200 HTML, logged-out session API stayed 401, and `/api/config` remained MOCK with checkout/payments disabled. Exact post-fix Cloudflare version ID was not captured.
- Fresh Telegram Web checks showed one bot-authored response each for `/start`, `/admin`, and `/language`. `/language` explicitly reports that language selection is not available. Mark `TELEGRAM_START_VERIFIED` PASS for this fresh observation; do not infer the root cause of the earlier silence or full Admin UI access. Screenshot is saved in Codex outputs. Latest `/admin.js` is live and contains category-loading plus publish/hide controls, but authenticated Admin actions still need Telegram Login Widget domain setup. Worker tests **45/45**, PostgreSQL integration **1/1**, syntax checks pass; GitHub Actions `48841509401` passed for the exact source SHA. Preserve `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/`; checkout stays disabled.

## Latest V10 checkpoint — 2026-12-11

Source base at the start of this continuation was `8582752d020fd162b5fa9f8fbcd34a7b04a6c980`. The user-authorized Telegram migration is present in Supabase staging project `LHBAppPremiumAI-Staging` (`oniqwumjmixxfqxfkylj`); read-only checks verified both RLS tables, constraints, four Telegram RPC signatures/security properties, and privileges. Do not rerun the migration. Cloudflare `lhbapp-premium-shop-staging` deployed source `005551e` as Ready version `7e1ac007`; checkout is off and payment/supplier modes remain MOCK. Owner-entered Telegram secrets remain unread. The owner and Codex both observed no bot reply to `/start`; the previous success report is withdrawn. Earlier Supabase aggregate receipt count was zero and outbox empty. URL reconciliation source is deployed but did not fix the silence; the live log stream returned no events and persistent Workers Observability is disabled. Current source adds sanitized Cron guard/task diagnostics; Worker tests 30/30 and syntax check pass. Deploy, diagnosis, and a fresh bot-authored `/start` reply remain unverified. See [Telegram activation](reports/V10_TELEGRAM_ACTIVATION.md), [cloud status](reports/V10_CLOUD_STAGING_STATUS.md), [owner actions](reports/OWNER_ACTION_REQUIRED.md). Preserve untracked `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/`.

Latest source checkpoint `1c4d722771f91cc383aa401fcecaab349b919e44` is pushed and matches `origin/main`; GitHub Actions run [48743217041](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48743217041) passed both Python and Worker/PostgreSQL jobs on that exact SHA. Pages now serves both hero slogans and returns the labelled mock catalog; `/api/config` remains MOCK with checkout/payments disabled. Full Python regression passed 435/435 after one transient Windows socket 10053 failure; isolated and subsequent full runs passed. No cloud order/payment write, accepted SePay event, HitMeow API call, or live transaction ran.

Source base `45f04deebd5fb85079f29e2fd98294e6b1ed1a77` matched `origin/main`; baseline `d0b8ab6fc4a206bb037e73b287177b6f21dbe95f`; migration/runtime checkpoint `f1a1c1e2eff86e79801d3e96395937495e052630` was pushed and fetch-verified against `origin/main`. Preserved existing untracked `work/`. Added `vietqr@1.2.0` MIT local dynamic PNG generation and tests; Worker 18/18, focused source contract suites 13/13, full Python regression 432/432, npm audit 0 vulnerabilities. SQL migration fixes public helper permission, replay Terms checks, sorted product locks, pre-intent bank timestamp review, and mock-inventory creation time; full suite after this fix is 432/432 in 151.727 s. A fresh disposable PostgreSQL 16 run applied the migration and passed RPC/RLS, rollback, payment replay, changed-payload review, mock fulfillment, no-duplicate delivery, cost ledger, and append-only checks; this exposed and fixed a missing mock inventory `created_at` column. The reusable Worker-to-PostgreSQL harness passes (`npm run test:postgres --prefix cloudflare/worker`, 1/1); it chains catalog, checkout, fake HMAC webhook, ledger, scheduled MOCK inventory fulfillment and order lookup, including duplicate webhook/retry. This is not SePay Test Mode and does not call HitMeow API. Local PostgreSQL evidence is isolated only. See `reports/V10_FINAL_OVERNIGHT_REPORT.md`.

## V10 current checkpoint — 2026-12-11 (MOCK cloud read-only verified)

- Current cloud evidence and acceptance gates: [V10 Cloud Staging Status](reports/V10_CLOUD_STAGING_STATUS.md). Supabase staging project `oniqwumjmixxfqxfkylj` is Healthy and its mock migration is applied. The MOCK Worker Assets storefront is live at [the staging URL](https://lhbapp-premium-shop-staging.lhbapppremiumalbot.workers.dev/) and reads the seeded catalog. SePay Test Mode still has no webhook/event.
- This slice adds a VI/EN storefront and supplied logo, a disabled-by-default Cloudflare Worker, a Supabase mock-only schema, idempotent order/payment/fulfillment RPC source, and tests. Checkout requires a current terms version and explicit customer acceptance; its version and timestamp are stored on the order. Supplier mode is MOCK only. Telegram digital goods remain on Stars.
- Existing local checks: Python **432/432**, source contracts **13/13**, migration contracts **8/8**, isolated PostgreSQL 16 harnesses passed; latest Worker suite **19/19** and syntax checks passed at SHA `5831553d50c4396899ac98b523bbb7f65a7a0c59`. GitHub Actions passed for that SHA. Read-only Worker runtime passed; this does not represent SePay webhook verification.
- The supplier API credential disclosed in chat remains exposed and must be rotated. It was not used. Preserve all prior implementation and the existing untracked `work/` directory.

# Bàn giao phiên LHBAppPremiumAI Shop (source BWD Auto Shop)

## Local storefront MOCK reconciliation (2026-12-11)

- Added authenticated `/storefront-reconciliation` in the existing loopback-only Admin server. It is visible only in `MOCK` mode and accepts optional `WEB_STORE_LOCAL_ADMIN_DSN`; the DSN is validated as localhost-only and remains unset by default. The adapter fails closed without a secure local role and never reads the separate BWD SQLite database as if it were the storefront.
- The page shows only orders needing review or ledger mismatch, compares expected order payment to payment ledger and expected fulfillment state, and displays mock supplier cost. IDs are shortened; customer, delivery, webhook, bank and review-detail payloads are never rendered. GET only; no payment approval, ledger mutation, cloud connection, checkout or deployment.
- PostgreSQL harness provisions a disposable reader role with RLS and column-level SELECT only for the exact snapshot fields. Runtime rejects superuser/BYPASSRLS, table-level SELECT, write grants, writer RPC execution and any extra column SELECT; its SQL transaction is read-only. The end-to-end test drives this snapshot through the actual admin HTTP route and checks redaction and GET-only behavior.
- Verification: `npm run test:postgres --prefix cloudflare/worker` passed **1/1**, including `LOCAL_POSTGRES_ADMIN_READER=PASS`; `.venv\Scripts\python.exe -m unittest test_admin_web -v` passed **41/41**; Worker syntax check and `git diff --check` pass. No cloud or live checks were run.
- GitHub Actions run [48693754175](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48693754175) for source SHA `686c82450c14e40b46090221e0b32498dc2d4015` passed the full Python suite and Worker/PostgreSQL mock job.

## Local performance baseline (2026-12-11)

- Added repeatable low-load timing diagnostics to the isolated Worker/PostgreSQL harness and the loopback admin-reader check. On Windows 10.0.26300 / Node 26.7.0 / Docker PostgreSQL 16, catalog (25 mock products, 50 samples) mean/P95 was **0.238/0.568 ms**; signed mock webhook (25 samples, in-memory RPC) **0.661/1.104 ms**; authenticated admin with local PostgreSQL reader (30 samples) **50.693/70.390 ms**.
- `npm run test:postgres --prefix cloudflare/worker` passed **1/1** with the harness and backup/restore acceptance; `npm run check --prefix cloudflare/worker`, Python `compileall`, and `git diff --check` passed. No production runtime code changed; no clear local performance defect appeared.
- These are serial local fixture timings, not Cloudflare/Supabase latency or capacity evidence. The optional admin DSN remains unset by default. Cloud admin is still unimplemented/unverified. Full methodology and limits: [V10 Local Performance Baseline](reports/V10_LOCAL_PERFORMANCE_BASELINE.md).

## GitHub Actions Worker/PostgreSQL checks (2026-12-11)

- `.github/workflows/tests.yml` retains the Python job and adds a Node 22 Worker job: clean `npm ci`, Worker tests, syntax checks, and the PostgreSQL 16 E2E plus backup/restore harness. Triggers remain push and pull request; workflow permission remains `contents: read`; no secrets, deployment, or writable token access are configured.
- GitHub CLI confirmed `052205001004/bot-telegram-s-n-ph-m-al` is PUBLIC, and GitHub's official docs state standard hosted runners are free for public repositories. Workflow YAML validation passed; local Worker tests **18/18**, `npm run check`, and `npm run test:postgres` **1/1** passed after offline `npm ci` and readiness hardening. The first hosted run on `e5c976e` exposed a transient PostgreSQL initialization-server readiness race; requiring three consecutive SQL probes fixed it. Hosted run [48683842417](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48683842417) for SHA `6937ce3d367c14edee0d6869a6cc9f2e46095579` passed both Worker/PostgreSQL and existing Python jobs.

## Local PostgreSQL backup/restore rehearsal (2026-12-11)

- Extended `cloudflare/worker/test/postgres.integration.test.mjs` to `pg_dump` the completed mock order from a disposable PostgreSQL 16 source database and restore into a second temporary database. `npm run test:postgres --prefix cloudflare/worker` passed **1/1** in 63.0 seconds.
- Restored fixture preserved checkout disabled, fulfilled order, 180,000 VND customer payment, 159,000 VND mock cost, delivered job and exactly one delivered mock inventory item. Re-running fulfillment left order, ledger and delivery counts unchanged. Temporary container/image were cleaned up; pre-existing stopped containers were left untouched.
- This is a same-local-cluster fixture rehearsal, not a cloud backup or disaster-recovery proof. No persistent dump artifact, role/ACL recovery, encrypted/offsite retention, cloud RPO/RTO, or Supabase runtime was tested. See `reports/V10_POSTGRES_BACKUP_RESTORE_REHEARSAL.md`.

## Cloudflare preview upload checkpoint (2026-12-11)

- Cloudflare Workers Free ($0/current) was visible in the authenticated profile; official Pages docs show static assets are free/unlimited on Free. Created an empty direct-upload Pages project `lhbapp-premium-preview` (`lhbapp-premium-preview.pages.dev` prospective hostname). No assets were uploaded and no deployment/URL is live.
- Upload chooser is blocked because the Codex Chrome extension does not have **Allow access to file URLs** enabled. No extension permission was changed. Owner can enable it in `chrome://extensions` → Codex extension → Details, then return to the already open Pages upload page. Only `cloudflare/storefront/` should be selected. The source app defaults checkout/payments off and remains fail-closed without the API backend.
- Wrangler is still unusable: missing internal `cloudflare/resources/pages/projects/deployments/history/history.js`; one cache-preferred reinstall stalled and was stopped. No Terms accepted, secrets touched, Supabase connected, SePay webhook enabled, or live config changed.

## V10 — active checkpoint

### OCB / SePay continuation (source/mock only)

- **V11 Task 13 historical checkpoint:** Source SHA `9f0d8ee845606e0c9506f3ec2049ab15b16c0192` and exact-SHA Actions [48925725188](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48925725188) passed. The OCB Test Mode QR receiver fix and sandbox contract are documented in [Task 13 report](reports/V11_TASK13_SEPAY_OCB_SANDBOX.md). SePay API authentication and actual sandbox webhook remain unverified. Tasks 14–15 status is summarized at the top of this handoff and in the final acceptance report.

- The user redirected the earlier VPBank addendum to OCB. Read-only SePay dashboard inspection showed the owner's OCB API connection and VA active; no balance event had arrived and no OCB webhook was present. No dashboard setting was changed.
- `sepay_payments.py` now contains isolated, fail-closed mock/sandbox payment intents and HMAC verification, but is not wired to HTTP, QR, Telegram orders, Stars, supplier purchase, delivery, or admin review. `SEPAY_ENABLED=0` and placeholder-only values are in `.env.example`.
- Focused tests **13/13** and full regression **419/419 in 249.237 s** passed; `compileall`, diff check and Compose config pass. Source commit `488d2aee6c0e55af3a341ba85f42b3b1707c4ded` was pushed and fetch-verified. Source review found no remaining blocking issue in this isolated slice. Do not describe this as sandbox/live verified.
- Report: `reports/SEPAY_INTEGRATION_REPORT.md`. No transfer, real purchase/refund, webhook creation, resource creation, paid service, or deployment occurred.

- Started from `e223bbb73ca72081aa9f0aefc33367e040a7425d`; `origin/main` matched at kickoff. Preserve the pre-existing untracked `work/` directory.
- Owner-provided logo is stored in `assets/brand/logo.png`; core display identity, VI/EN slogan, catalog, invoice, XLSX, Telegram/Web Admin and support defaults are in the current change set. Internal identifiers remain BWD-compatible.
- Cloud accounts were inspected in the designated Chrome profile: Cloudflare authenticated with no app shown; Supabase has no organization; Vercel has no project. No resource, terms acceptance, card, deployment or webhook change occurred.
- The API key posted in chat is treated as exposed and was not used. Owner must rotate it. Live purchase stays locked.
- Final full regression: **406/406 in 261.413 s**; `compileall`, `docker compose config --quiet`, and `git diff --check` pass. An earlier run found and fixed one stale XLSX filename assertion. Isolated SQLite mock benchmark: 10/50/100 concurrent writes completed without error, p95 142/823/2,135 ms; it is not a production/cloud benchmark.
- Redacted secret-pattern scan checked 179 current files and all local Git history; no common token/key patterns found. The key posted in chat is still treated as compromised even though no repository match exists.
- Source checkpoint `16495b05e2359e2bcd9f879e6403d0ae3ea5baca` and docs checkpoint `1ea768ebe9cabbed7f32b540f62e2a77e48c36ca` are pushed; each was verified against fetched `origin/main`.
- See V10 reports in `reports/` and [cloud deployment notes](docs/CLOUD_DEPLOYMENT.md).

## V9.7 source follow-up

The public Buyer API requires `customer_accounts` identifiers for `upgrade_account` and does not document email as a substitute. The earlier email-only path is disabled: catalog eligibility and quote reject it, the purchase adapter blocks it before network access, and legacy queued jobs move to `NEEDS_REVIEW` without supplier calls. Tests: focused 52/52; full Python 435/435; migration contract 9/9; Worker 23/23; isolated PostgreSQL end-to-end 1/1. One full run hit Windows socket `10053` in `test_v92_admin_workflows`; the test passed alone and the next full run passed 435/435 in 101.986 s. The bilingual storefront hero slogan source test passed 6/6. Least-privilege migration is applied to Supabase staging and the deployed Worker still returns the mock catalog with checkout off. HitMeow identity and live supplier behavior remain unverified. Public Worker rate limits are still unconfigured; no cloud admin path or cloud backup/restore is verified. Latest-source CI, commit and remote verification are pending. V9.1 denominator stays 37 applicable leaves and V9.6 core denominator stays 22. `work/` is preserved.

## V9.6 current checkpoint (2026-12-11)

Source commits `02d4d5c805ad23a632fd338542ef09e7612d2b35` (evidence-bound expenses) and `10056cfea81ef4419999dc20e2b8b5c6089ceb0e` (paginated P0 reconciliation queue) are pushed; fetch matched `HEAD` and `origin/main` at `10056cf`. The queue passed focused tests 2/2 and full regression 399/399 in 79.507 s; compileall, `git diff --check`, and `docker compose config --quiet` passed. The expense checkpoint passed focused tests 45/45 and full regression 399/399 in 112.184 s. Acceptance, feature matrix, test results and handoff are updated. Net profit and external HitMeow/payment verification remain incomplete; V9.6/V9.1 denominators do not change. `work/` remains preserved.

## V9.4 — active priority continuation

- V9.6 direct comparison and acceptance ratios: [`reports/CORE_RESELLER_COMPARISON.md`](reports/CORE_RESELLER_COMPARISON.md). BWD base `55b63c9ed4bf3978916c90545a795a4bb4c7091d`; references pinned: odhasu `9d92b271abb8eb3b27076a6b095b4aa7d6e7fc7e`, TonThong `d4d00bf8600432cc190502b50623f9d58763482f`, Nexora `e850dcb948365dda1a9bafb6a53320504bf4c1bf`.
- Source checkpoints `2e105d0998fe8129281125709dbe448939fae2b8` (mock slot checkout), `f04343d329f33b2374dff49300714e6ed826bbe2` (Terms gate), and `ac2550bc6a5f1d56083cf2277fed489dc95b30fb` (slot order-history reconciliation) are pushed; fetch verified HEAD==origin/main at the latest source checkpoint. Latest focused purchase/fulfillment/checkout suite **50/50**, full suite **399/399 in 75.930 s**; compileall, diff check and Compose config passed. Existing untracked `work/` is preserved.
- Current official CanBoSo Swagger embedded document is OpenAPI 3.0.3 / Buyer API 2.3.0. It documents slot email/duration fields, exact order-history status/deliveredAt, purchase idempotency and `Retry-After`; this is public documentation only. HitMeow key/wallet mapping remains unverified. V9.6 locked core: 19/22 source/mock-or-contract verified, 20/22 at least partial source, 0/22 live; >95% is not met. V9.1 overall stays 26/37 offline verified, 36/37 source-present, 0/37 live verified.
- Slot checkout now encrypts email/duration, revalidates quote metadata and handles matching completed+invited results; worker recovery polls exact order history and only queues a notice for matching `completed + deliveredAt`. `paid` without delivery evidence remains in review, and 429 backoff survives restarts. No supplier behavior is live verified. Remaining gaps include complete net-profit basis, owner-authored Terms text, and supplier confirmation of key/wallet identity. Do not enable live trading without separate authorization and supplier confirmation.

- Base: local `main` and fetched `origin/main` matched at `f71bbb51327d4d76089a21a84f9c02944e90a30e`; earlier V9.4 source and documents remain intact. Supplier metadata checkpoint `bca6b44a6c13dce817dfd3ac23bd9969fcd11c55`, expense checkpoint `344e76be6f7a9e3bf30c0258f2409de8d3764c9a`, per-order report `f6b00023652ae243662b6e44d88fef0da11c1f25`, grouped report `c942f9a3c94c825462957f5748bd682b834577cd`, and warranty reference checkpoint `3e20511cc6a762b8ef7dba56db30cdeafc83986e` are pushed; latest source SHA matches fetched `origin/main`.
- Priority: P0 HitMeow contract/catalog/stock/pricing/payment/purchase/delivery/balance/profit and owner support/refunds; P1 Telegram/Admin/warranty/order history/restock/XLSX/VI-EN; P2 multi-supplier, PostgreSQL/Redis, internal inventory and downstream reseller API. The V9.1 denominator is unchanged.
- Current P0 source slice retains bounded supplier promotions and purchase requirements, rejects missing required fields, blocks unsupported quote/replay/pre-checkout, and revalidates the paid order against current catalog before supplier purchase. If changed, it enters owner review without calling the supplier.
- The current financial ledger migration v2→v3 preserves existing rows and append-only behavior while adding PAYMENT_FEE and WARRANTY_EXPENSE. Admin entries require an order, actor, evidence, CSRF and idempotency; reports show recorded totals by currency and say “Chưa ghi nhận” when no entries exist. This is manual and cannot prove completeness, so net profit stays unavailable.
- Warranty cases now support owner-managed supplier reference changes with evidence, actor, timestamp and repeat-submission idempotency. Admin shows current and recent references; the customer warranty history omits them. This records support work only and does not automate supplier replacement.
- Per-order, UTC day/month, and product reports now include recorded fee and warranty events by currency; absence is labeled “Chưa ghi nhận,” never inferred as zero. Latest full suite **367/367 in 188.570 s**, focused aggregation test **1/1**, compile/diff/Compose checks and independent review passed. Gross remains gross; net profit remains unavailable due to incomplete manual coverage.
- Primary focused suites passed **38/38**; reviewer-expanded supplier/catalog/checkout/fulfillment tests passed **47/47**; P1 catalog UI focused suites passed **63/63**. Supplier metadata full regression passed **365/365**. Expense ledger full regression passed **367/367 in 66.857 s**, expense focused checks **10/10**, independent expense-ledger review no blockers. Per-order report full regression passed **367/367 in 122.013 s**, focused report checks **2/2**; grouped report full regression passed **367/367 in 188.570 s**, focused aggregation **1/1**, independent review no blockers. Latest warranty/localization full suite passed **368/368 in 71.661 s**, focused checks **4/4**, independent review no blockers. `py_compile`, `git diff --check`, and `docker compose config --quiet` pass. Architect review also passed for mock/source scope. Latest source checkpoint `3e20511cc6a762b8ef7dba56db30cdeafc83986e` is pushed and remote equality was verified.
- V9.5 function map/mock e2e and V9.6 source comparison are in `reports/CORE_BUSINESS_CODE_AUDIT.md` and `reports/CORE_RESELLER_COMPARISON.md`. The public embedded Swagger is verified as Buyer API 2.3.0; HitMeow account/key/wallet linkage and authenticated behavior remain unverified. Slot results lacking `completed + deliveredAt`, provider fee feeds, complete net-profit basis and warranty/replacement contract remain gaps. Terms acceptance is now implemented; owner text must be provided. The worker checks the latest local snapshot before purchase, but cannot lock remote supplier catalog state. Preserve `work/`, config and credentials; no live transaction or deployment.
- The VND quote-spread report is a new estimate based on order retail total and a confirmed VND supplier charge. It does not convert XTR, prove fiat proceeds, include fees, or establish net profit. Exact target fixture 159,000 → 180,000 VND is not the current 13% pricing result: source produces 179,670 VND; do not label the default case as a 21,000 VND realized margin.
- V9.5 tests: focused supplier/admin set **72/72 passed**, payment/support/refund set **44/44 passed**, and final full `unittest discover` **373/373 passed** in 78.436 s. The new acceptance test verifies mock payment → supplier purchase/cost/balance → correct-user delivery/history → quote spread → owner-approved credit, plus insufficient balance, ambiguous timeout, local charge-write failure after supplier success, and Telegram send timeout. `compileall`, `git diff --check`, and `docker compose config --quiet` passed. Source checkpoint `4aee56b233f8f5a914b1c5afecd583d14b264753` is pushed; fetched `HEAD` and `origin/main` match.
- Telegram digital-goods checkout uses XTR; `/paysupport` now aliases the existing support flow. Internal compensation credit is not a checkout tender. The Terms and buyer-acceptance gate is implemented; live opening still needs the owner to author and configure the actual terms, per Telegram's current [digital-goods payment guide](https://core.telegram.org/bots/payments-stars).

## V9.2 — complete

- Base: `main` and `origin/main` at `445badc32d6df287dbfd3cbcc4f67c8e06c6b001`; V9.2 source integrates auditable manual refund approval/reconciliation, four separate internal credit buckets, configurable owner support, Telegram and Web Admin finance workflows, notifications, migrations and wallet XLSX export.
- Source commit `7f69a26943ec8c1ab4757a4a2d81703c4bf4c1f5` was pushed to `main`; fetched `origin/main` matched before the final documentation checkpoint. Final docs checkpoint was also pushed and compared successfully.
- Evidence: **324/324** tests pass (`.venv\\Scripts\\python.exe -m unittest -q`, 65.007 s); targeted V9.2/Admin/refund group passed 100/100; changed modules compile, `git diff --check`, Dockerfile module-closure tests, and `docker compose config --quiet` pass.
- Refund action is reachable only after allowlisted Telegram confirmation or authenticated Web Admin confirmation. Checkout adapters do not execute `/refund`; actual provider behavior was not invoked. Internal credit is not Stars and cannot pay for Telegram digital goods.
- The shipping exit predicate is met. The existing untracked `work/` was preserved. No live transactions, credential changes, bot creation, Docker Engine changes or deployment.
- Detailed decisions and iteration evidence: `reports/v9/V9.2_PLAN.md`; compatibility/regression results: `reports/v9/TEST_RESULTS.md`.

## V9.1 — historical checkpoint

The completion text below is a V9 historical checkpoint and is superseded by the active V9.1 goal.

- Continuation base: branch `main`, HEAD `3f129a94155f9f67f5b9e1b85dd699f7c29a66b1`; the existing untracked `work/` directory is preserved and unstaged.
- The fixed register now has 40 leaves across 20 groups: 37 applicable, 3 excluded as objectively not applicable (two PG/Redis items for the current measured single-node scope; external wallet top-up for Telegram digital goods). Proprietary reference parity remains unknown; no 99% claim is made.
- Source now includes customer/admin CSV/XLSX, CanBoSo balance and account provider adapters, encrypted inventory lifecycle, reseller approval/key lifecycle with legacy expiry, warranty state/history/outbox with active-send heartbeat, provider registry, grouped order checkout with sequential Stars invoice recovery, an immutable VND/XTR ledger plus evidence-bound supplier expenses, and encrypted owner-scoped warranty files from Admin or explicit private Telegram media captions. The Telegram file path is capped at 5 MiB and uses a restricted HTTPS redirect handler.
- Final evidence: **292/292 tests passed in 94.358 s**; focused Admin Web/Telegram suites passed **48/48**; customer localization suites passed **71/71**; integrated journeys passed **2/2**; attachment/Telegram-ingress/Compose checks passed **9/9**. Current AST scan: 80 Python files/847 symbols. `compileall`, `git diff --check` and `docker compose config --quiet` passed.
- Current register: 40 leaves/20 groups, 37 applicable; **26/37 offline verified (70.3%)**, **36/37 source-present (97.3%)**, **0/37 live verified**. No 99% parity claim. Reference private behavior is not calculable from current screenshots/public contracts.
- Source/E2E commit `33043516cf6c15a90f1018a70c1408ce0d8be016` was pushed; fetch confirmed `HEAD` and `origin/main` matched. The final docs/register checkpoint is a separate follow-up commit.
- Remaining gaps: automatic supplier-cost/external-balance reconciliation, CanBoSo slot/upgrade workflows, supplier registry wiring and terminal fencing, one aggregate Stars invoice, public reseller payments, supplier replacement operation, and live service verification. See `reports/v9/REMAINING_BLOCKERS.md`.
- Current artifacts include `V9.1_PLAN.md`, `V9.1_REQUIREMENTS.tsv`, `V9.1_DECISIONS.tsv`, `FINAL_PARITY_REPORT.md`, `FUNCTION_LEVEL_COMPARISON.md`, `API_PARITY.md`, `DATABASE_COMPARISON.md`, and `TEST_RESULTS.md`.
- Supplier fallback requires authoritative literal `terminal=True` reconciliation; active provider calls are excluded from in-process lease quarantine. CanBoSo cannot prove this guarantee, so UNKNOWN stays quarantined.
- The cart uses per-child Stars invoices because Telegram payment/refund/delivery identities are per order; group history and replay resume are owner-scoped.
- Next: finish final regression/source/diff checks, update report evidence, commit/push `main`, fetch and compare remote SHA. No config, credential, database, `work/`, Docker Engine, or deployment action is authorized or needed.

## V9 checkpoint — active

Current Goal: `FEATURE_PARITY_UPGRADE_COMPLETE = TRUE` for the assessed source scope; proprietary and live parity remain unverified.

- Baseline HEAD and `origin/main`: `f9fe1d8356e80ce268dfc3554ef7e8fa38535ee1` on `main`.
- Baseline regression: 209 tests passed (54.137 seconds).
- Existing `work/` and 12 feature worktrees were preserved; no config/database/credential changes.
- Baseline source inventory: 67 root Python files; current V9 checkout has 69 (37 production, 32 test), recorded in `reports/v9/SOURCE_INVENTORY.md`.
- Baseline and skill record: `reports/v9/V9_BASELINE.md`, `reports/v9/V9_SKILLS_USAGE.md`.
- Reference research completed in read-only scopes; clones remain outside BWD. See reports/v9/REFERENCE_MATRIX.md.
- G-01 adds encrypted per-license inventory for MOCK; G-02 moves stale Stars SENDING jobs to manual review without automatic retry.
- Independent review verified worker quarantine, UTF-16 limits, key separation, and reservation/stock transaction behavior.
- Final regression: 222/222 passed in 58.833 s; focused/static checks passed.
- V9 source commit `fb287807ee921a74b53f9bb571926c0d93c066f8` and delivery documentation checkpoint `a56d953b0994dea564ee79f9c62015a953f77759` are pushed; `origin/main` matched after the documentation checkpoint.
- Continue from current HEAD; do not reset or clean. No live payment/purchase or Docker Engine/deployment work.

## Lịch sử V7 (preserved)

Source acceptance audit hoàn tất ở V7; `SOURCE_CODE_COMPLETE = TRUE` là lịch sử của phạm vi đó. Goal V9 vẫn active cho đến khi review, tests và delivery hoàn tất.

**Source đã push:** branch `main`, implementation commit `820beb0ba8e767c45f87f8d94b24f68e0ec4498d`; docs/handoff checkpoint `8bc0b01ddfcd6e4c1f7f026553e12946416ade1e`. Remote `main` đã khớp docs checkpoint sau push.

**Kiểm thử:** 209/209 đạt tại source commit trên bằng `.venv\Scripts\python.exe -m unittest -q`; `py_compile`, `git diff --check` và `docker compose config --quiet` đạt. Test dùng SQLite tạm, fixture và transport mock; không có giao dịch hoặc lời gọi API có xác thực.

**Đã hoàn tất gần đây:** nhóm Dashboard/category/pricing/supplier health; API reseller và lịch sử được phân trang; warranty slot email request dedupe; bản dịch lỗi và inline callback nhất quán VI/EN; đã xử lý hai lỗi P2 cuối từ Interrogate. CSV, wallet history, order history, payment, delivery, restock, migrations, Telegram Admin và Dashboard đều có mock tests.

**Còn lại:** không còn task source khả thi độc lập. Chỉ còn các kiểm chứng live cần credential/provider/deployment, hiện được giữ pending theo phạm vi.

**Giới hạn:** chưa tạo bot/nhập credential/kiểm thử mua thật; Telegram/CanBoSo live chưa xác minh. Không khởi động/sửa Docker Engine, deploy hay đổi credential. Reseller API chỉ hỗ trợ mock, không có hợp đồng thanh toán đại lý thật đã xác minh. Đổi email slot được chuyển manual review vì chưa có contract API nhà cung cấp. Checkout cart hiện mua từng dòng.

Các ghi chú V4–V6 dưới đây là lịch sử và không còn mô tả trạng thái hiện hành.

## V4

- Đã push baseline lên origin/main.
- Đã đọc hợp đồng GET products từ Swagger và tích hợp danh mục chỉ xem với tìm kiếm, phân trang.
- Chưa xác minh GET có xác thực vì không có CANBOSO_API_KEY trong biến môi trường hoặc .env.
- Phiên hiện tại không cung cấp tool REA hoặc Telegram riêng. Chrome có tab Telegram Web. Chưa tạo bot mới, chưa xác minh owner ID.
- Docker Desktop Linux Engine chưa phản hồi.

## V5
- Đã triển khai tài khoản khách và ticket hỗ trợ/bảo hành, với kiểm tra quyền trên đơn đã giao.
- Đã thêm CI, Dockerfile, Compose và START_HERE. SQLite vẫn là kho dữ liệu hiện tại.
- Chưa dùng REA MCP do phiên không có tool. Chưa tương tác trực tiếp với bot tham chiếu.
- Còn thiếu Stars, worker mua và giao thật, ví, API đại lý, dashboard, Telegram admin, thông báo nhập hàng và migration có phiên bản.

## Worker giả lập
- Đã tách xác nhận/trừ kho và tạo mã giao. Bảng mock_payments được bổ sung khi mở SQLite, giữ nguyên đơn cũ.
- Đã kiểm thử khởi động lại worker, sai số tiền, xác nhận lặp và trừ kho một lần.
- Worker chỉ lưu mã giả lập. Chưa có hàng đợi gửi Telegram hay gọi mua nhà cung cấp.

## V6
- Đang chạy Goal Mode. Tiêu chí đầy đủ trong GOAL.md.
- Migration cho schema shop đã có phiên bản và rollback. Cần nối các schema bổ sung.
- Nhánh song song: API đại lý, quản trị, thông báo tồn kho. Luồng chính tiếp tục Stars và hàng đợi giao.

- Admin web local và đóng ticket đã kiểm thử, chưa có Telegram admin hoặc quản lý giá/sản phẩm.
- API đại lý mock local có xác thực, thu hồi khóa, giới hạn lượt và idempotency. Còn OpenAPI, phân trang và kiểm thử live.
- Thông báo nhập hàng mock đã có đăng ký, hộp thư bền vững và chống trùng. Chưa có gửi chủ động qua Telegram.
- Tiếp theo: Stars, hàng đợi gửi Telegram, CanBoSo purchase và quan sát bot tham chiếu. SOURCE_CODE_COMPLETE = FALSE.

- Stars: đã có module hóa đơn XTR, xác thực pre-checkout và ghi giao dịch cùng job giao hàng. Kiểm thử qua update và transport giả lập. Chưa nối vào polling đang chạy, chưa mua qua CanBoSo và chưa có hoàn tiền. Nếu gửi bị timeout, job chuyển NEEDS_REVIEW; job SENDING sau khi tiến trình chết cũng cần đối soát trước khi gửi lại.
- Đại lý: phân trang và xoay khóa đã hợp nhất, hợp đồng tĩnh tại docs/reseller-openapi.yaml.

- CanBoSo: đã thêm adapter POST cho sản phẩm account thông thường theo Swagger, có Idempotency-Key, kiểm tra phản hồi và trạng thái cần đối soát. Mặc định khóa. Đã kiểm thử HTTP giả lập, chưa nối worker hoặc gọi POST thật.

- Fulfillment: ghép SKU cố định theo đơn Stars. Worker claim trước khi gọi, dùng mã đơn làm idempotency key và đưa kết quả hợp lệ vào hàng đợi giao. Timeout hoặc kết quả chờ chuyển NEEDS_REVIEW. Tiến trình chết khi PURCHASING để lại dấu vết và không tự mua lại. Chưa nối chế độ chạy thật. Dữ liệu giao tạm nằm trong SQLite đến khi gửi thành công; cần bảo vệ kho dữ liệu trước khi bật live.

- Queue Stars lưu payload AES-GCM theo mã đơn, chuyển dữ liệu cũ sang dạng mã hóa khi khởi tạo và xóa payload khi gửi thành công. Sai khóa hoặc lỗi gửi đưa job vào NEEDS_REVIEW. Các bản sao SQLite tạo trước khi mã hóa có thể còn dữ liệu cũ. Chưa nối cấu hình khóa vào bot hoặc worker chạy thật.

- STARS_TEST: polling endpoint test riêng của Telegram, hóa đơn XTR và adapter demo. Kiểm thử update-to-delivery bằng transport giả lập, chưa xác minh mạng Telegram test. Production purchase vẫn chưa nối. Còn đối soát, hoàn tiền và lịch sử trạng thái Stars cho khách.

- Stars sandbox có lịch sử XTR theo chủ đơn và lệnh đối soát local có nhật ký. Lỗi Telegram được hàng đợi bắt để ghi NEEDS_REVIEW. Còn hoàn tiền, đối soát mua nhà cung cấp và cấu hình live.

- Đã thêm hoàn tiền sandbox có quyền admin và chặn worker theo transaction. Kiểm thử refund trùng, timeout và cạnh tranh với giao hàng. Chưa kiểm thử API qua mạng hoặc làm màn hình đối soát hoàn tiền.

- Đối soát hoàn tiền: STARS_TEST nhận refunded_payment trong chat riêng, đối chiếu người mua, payload, XTR, số tiền và mã giao dịch. Sự kiện lặp không gửi yêu cầu refund lần nữa. Đơn đã hoàn bị chặn nếu còn chờ mua hoặc gửi. Sự kiện bên ngoài đến sau khi worker đã bắt đầu gọi mạng cần đối soát riêng.

- LIVE_READ_ONLY lưu ảnh chụp CanBoSo theo SKU, giữ ID khi sản phẩm quay lại, làm mới theo yêu cầu với cache 60 giây và ghi rõ dữ liệu cũ khi lỗi. Đã kiểm thử bằng fixture, chưa GET có xác thực và chưa dùng SKU trong checkout live.

- Checkout CanBoSo: đã có module ghép ID danh mục vào SKU, tạo báo giá XTR theo tỷ lệ cấu hình và kiểm tra snapshot còn mới, giá và tồn trước pre-checkout. Kiểm thử xuyên suốt đến worker với adapter giả lập. Chưa bật checkout trong polling live, chưa kiểm thử với nhà cung cấp thật.

- Đã nối đường chạy LIVE_PURCHASE với CanBoSo, Stars và worker. Mặc định khóa bằng BWD_ENABLE_LIVE_PURCHASE=0. Chưa kích hoạt. Giá VND/Star cấu hình riêng, DB live riêng và cần khóa mã hóa riêng. Pre-checkout từ chối nếu snapshot cũ từ 15 giây trở lên. Chưa có đồng bộ nền và đối soát mua CanBoSo.

- LIVE_PURCHASE làm mới danh mục và xử lý giao hàng trên hai luồng nền riêng. Polling không gọi CanBoSo khi xem hoặc tạo hóa đơn; snapshot quá hạn chặn tạo hóa đơn và pre-checkout. Lỗi refresh thử lại sau 60 giây. Chưa kiểm thử giới hạn API trên dịch vụ thật.

- Đối soát CanBoSo đã có GET chính xác theo mã đã lưu và nhật ký trạng thái, không phát sinh mua/giao. Đơn chưa biết mã nhà cung cấp vẫn cần đối chiếu thủ công. Fixture đạt, chưa gọi API có xác thực thật.

- Telegram Admin có allowlist theo ID, quản lý ticket, kho mock và nhật ký thao tác. Đơn Stars đã gửi và chưa hoàn tiền đủ điều kiện mở bảo hành. Chưa có quản lý giá và chưa bật live.

- Quản lý giá CanBoSo qua Telegram admin theo toàn shop, loại hàng của nhà cung cấp hoặc SKU. Có nhật ký, ưu tiên SKU và so lại giá khi pre-checkout. Chưa có giá mặc định tùy biến cho hàng mock hay quản lý quy tắc qua web.

- Web admin có xem/lưu quy tắc giá, bảo vệ bằng đăng nhập và CSRF. Shop mock và API đại lý áp dụng giá mới cho đơn mới.

- Worker gửi thông báo nhập kho mock theo opt-in, mặc định tắt, có dedupe khi restart và trạng thái NEEDS_REVIEW. Đã kiểm thử transport giả lập. Chưa có thông báo nền cho danh mục CanBoSo live.

- Thông báo CanBoSo tạo từ snapshot tăng tồn, tách khỏi inbox mock. LIVE_RESTOCK_PUSH mặc định tắt. Đã kiểm thử giả lập, chưa gửi qua Telegram thật.

- Thêm backup/restore SQLite sang tệp mới và script khởi động PowerShell/sh. Kiểm thử backup với WAL, khôi phục đọc lại đơn và lỗi dữ liệu nguồn.

- Đã thêm chi tiết sản phẩm và giỏ lưu theo chủ sở hữu, hỗ trợ checkout từng sản phẩm. Chưa hỗ trợ gộp nhiều SKU vào một hóa đơn.

- Menu Ví hiển thị tối đa 10 giao dịch của chủ đơn theo chế độ, gồm trạng thái hoàn Stars. Không giữ số dư nạp. Menu API dẫn tới hợp đồng BWD và luồng liên hệ hỗ trợ cấp khóa.

- Bot đã có /categories, /category và tìm kiếm/phân trang trên cả mock và CanBoSo. Tài liệu luồng BWD phân biệt phần thiết kế với hành vi tham chiếu chưa quan sát.

- API đại lý mock đã có bước xác nhận và giao, kiểm tra quyền theo khóa, số tiền và xử lý gọi lặp. Không có giao dịch tiền thật qua API đại lý.

- Dashboard hiển thị 50 đơn mới, tách giá trị XTR và VND, cho biết tình trạng mua/giao/hoàn. Không render mã charge hoặc nội dung giao. Chưa có thao tác quản trị nhà cung cấp từ dashboard.

- Migration: bảng khách/ticket, đại lý, schema thông báo và nhật ký update đã chuyển sang runner có phiên bản. Fixture DB cũ xác nhận giữ nguyên đăng ký, inbox và trigger nhập hàng.

- Dashboard local tạo/cập nhật sản phẩm mock có xác thực, CSRF và nhật ký. Tăng kho dùng trigger thông báo hiện có. Ở chế độ live không cho sửa dữ liệu nhà cung cấp qua form này.

- Đã khảo sát trực tiếp Telegram Web: /start, menu Mua hàng, danh mục và chi tiết trước nhập số lượng. Chưa khảo sát xác nhận thanh toán, ví, lịch sử, bảo hành và đổi ngôn ngữ.

- Đã quan sát thêm các màn khách qua Telegram Web. BWD đã bổ sung phân trang lịch sử 10 đơn và số đơn trong hồ sơ. Chưa xuất Excel, chưa triển khai lựa chọn ngôn ngữ và chưa xác minh bước sau khi nhập số lượng.
# V9.2 implementation note (base context)

Base `main` SHA: `445badc32d6df287dbfd3cbcc4f67c8e06c6b001` (matched fetched `origin/main`). Current task is owner-approved ordinary refunds, isolated credit buckets and configured direct support with connected Admin workflows. Existing Stars refund adapter/reconciliation and all credentials are preserved. Internal credit must never fund digital-goods checkout. No live financial/provider operations, bot creation, credential edits, Docker Engine changes or deployment.

Implementation and full offline regression are complete (324/324). See the V9.2 handoff at the top, `GOAL.md`, `TASKS.md` and `reports/v9/V9.2_PLAN.md` for scope and evidence. Commit/push and exact remote SHA verification are the remaining shipping steps.

\n
## Telegram activation — latest update

The owner revoked the BotFather token after the bot was created and configured with its VI/EN identity/command menu. Do not use the revoked token. Source now includes a token-free Cloudflare handler for authenticated private `/start`, bounded request bodies, unique durable update receipts, and a server-only outbox; its greeting uses the requested brand/support wording. An uncertain Telegram send is moved to review and never automatically retried. `supabase/migrations/20261211000300_telegram_webhook_mock.sql` adds the minimal receipt/outbox RPC boundary with RLS and no direct browser or service-role table grants. Final local checks: Python **437/437**, Worker **28/28**, migration contracts **11/11**, syntax and diff checks pass. PostgreSQL 16 runtime verification is blocked because Docker CLI stalled; independent review confirmed bot-username matching and recipient-ID cleanup on terminal outbox states.

The Telegram migration is applied and verified in staging; the owner entered both secrets in encrypted Cloudflare settings, but their values were not read and `getMe` remains unverified. Guarded Worker registration code is awaiting commit/deploy. Full catalog/search/cart/order history/wallet/warranty/support/admin/Stars flows remain separate from the Worker. Do not enable admin until the owner numeric Telegram ID is verified from a protected private interaction. Checkout and supplier activity remain disabled/mock.

## V10.7 current handoff — 2026-12-12

Main remains the active branch. V10.7 adds a separate Admin surface reusing the V2.4.2 Command Center visual language while sharing the existing Worker/Supabase catalog. Do not integrate customer pages here and do not touch `website-ban-al-va-premium`. Source details: [`reports/V10_7_ADMIN_INTEGRATION_STATUS.md`](reports/V10_7_ADMIN_INTEGRATION_STATUS.md), [`docs/ADMIN_API_CONTRACT.md`](docs/ADMIN_API_CONTRACT.md), [`docs/WEBSITE_INTEGRATION_HANDOFF.md`](docs/WEBSITE_INTEGRATION_HANDOFF.md).

The local Admin APIs include owner Telegram Login Widget verification, short signed HttpOnly sessions, dashboard/product/category/order reads, product create/update/state and category upsert. PostgreSQL 16 fixture integration passed after applying the migration only in a temporary local container. Cloud migration/deploy and BotFather staging domain registration are not yet verified. Admin customer/warranty/inventory/refund/HitMeow workflows remain open. The latest owner no-response report reopens Telegram live `/start`; do not rely on older successful message evidence. Keep checkout/payments and supplier purchases disabled. Existing untracked `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/` are preserved.

## V10.9 checkpoint — 2026-12-12

- [x] Verified connected `supabase-lhb-staging` points to project `oniqwumjmixxfqxfkylj`; the previously approved inline menu migration is present. Staging remains `MOCK`, checkout disabled, and RLS enabled on the inspected `web_store_*` tables.
- [x] Added a Telegram MOCK cart source slice: private-chat callbacks for view/add/remove/clear, server-side stock/quantity checks, a 10-item bound, 7-day expiry, advisory locking, replay protection, and durable responses. It does not create orders, reserve stock, collect payment, or call a supplier.
- [x] Added an owner-session-only Admin Financial Ledger read view: service RPC only, newest 100 rows, no ledger metadata, idempotency keys, customer PII, or delivery payloads.
- [x] Local verification: Worker tests 48/48; PostgreSQL 16 integration 1/1; syntax and diff checks pass. The PostgreSQL test uses disposable local fixtures and fake webhook signing only.
- [ ] New migrations `20261212000500_telegram_mock_cart.sql` and `20261212000600_admin_financial_ledger_read.sql` are local-only and not yet applied to staging. Apply only with a compatible Worker release ready; otherwise the older Worker may display an unsupported cart button.
- [ ] Cloudflare deployment/version/traffic and fresh Telegram menu replies remain unverified in this session. Wrangler, Cloudflare token, dashboard/log connector are unavailable. Do not report `TELEGRAM_MENU_VERIFIED` or Admin live acceptance as PASS.
- [ ] SePay MCP is read-only; this does not verify Test Mode API authentication or complete the 7/8 API setup checklist. No sandbox key was read or used.

Feature checkpoint: `56ae9d41a6b4ea42c2138c93139acf014c611545` is pushed to `main`; `origin/main` matches. GitHub Actions run [48882657360](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48882657360) passed for this SHA. See [V10.9 checkpoint report](reports/V10_9_CHECKPOINT.md) for local test results and the remaining staging/live gates.

## V11.0 current checkpoint — 2026-12-12

The latest orchestration and staging record is [reports/V11_OVERNIGHT_PROGRESS.md](reports/V11_OVERNIGHT_PROGRESS.md). Staging has the previously applied inline-menu migration plus the authorized MOCK cart (`20261212000500`) and Admin ledger (`20261212000600`) migrations. Postflight confirms RLS and service-role-only RPC grants. Commerce is still MOCK with checkout disabled. The public Admin asset matches the current source asset; this does not prove Worker version/traffic allocation or live Telegram replies. V11 Tasks 02–15 have not been defined in the supplied Task 01 prompt.

The orchestration register is committed as `70fa8d8544ebe23c808b0519829c447a4a764c71`, pushed and remote-matched; exact-SHA GitHub Actions run `48884877755` passed. Customer order history/warranty cannot safely be exposed to Telegram users yet because `web_store_orders` has no customer/Telegram ownership key.

### V11.0 Task 03 — Telegram customer interface checkpoint

The VI-default LHB storefront flow now has server-backed home, products, featured, categories, search, product details, MOCK cart quantity controls, VI/EN choice, immediate callback acknowledgements, pagination and back/home navigation. Customer account/order/tracking, warranty and stock-alert buttons remain absent until their ownership/opt-in backend contracts exist. Search-result pagination is still partial. No payment/order button was enabled.

Migration `20261212000700_telegram_customer_store_navigation.sql` was applied once to staging (history version `20261211225634`). Postflight verified all eight Telegram RPCs exist, `anon`/`authenticated` cannot execute them, `service_role` can, private preference/pending-action tables have RLS, and `MOCK`/checkout-off remains in effect. Local verification: Worker 49/49, `npm run check`, `git diff --check`, PostgreSQL 16 integration 1/1 with fixtures/fake Telegram send payloads. These results are not live Telegram proof.

Source checkpoint `f654ce7a16a52038c5600e76a12e375c2de9d5f0` is on `main` and matches `origin/main`; exact-SHA GitHub Actions run [48893940163](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48893940163) passed.

Task 03 remains **BLOCKED** at release acceptance: this session has no Wrangler executable, Cloudflare API token, or Cloudflare control-plane deployment tool, and browser access is unavailable. Active Worker traffic and new button behavior on `@LHBAppPremiumAI_Bot` have not been observed. Keep `TELEGRAM_RUNTIME_VERIFIED` blocked until staging deployment and actual bot-authored replies are confirmed. Details: [Telegram customer interface report](reports/TELEGRAM_CUSTOMER_INTERFACE.md) and [V11 overnight progress](reports/V11_OVERNIGHT_PROGRESS.md).

An independent read-only review found the two new migrations safe with no RLS or RPC grant defect. It flags active Worker version/traffic as P1: the matching asset and unauthenticated 401 probes do not prove that the cart callback handler is serving traffic. Documentation follow-up `8dcb4c0b2d5fc0cb68ca860dd221ce5a51de483e` is pushed and exact-SHA CI run `48885318395` passed.

Latest documentation checkpoint `4861fa862972107f9f8c1cfba3ce15c8734aeb78` is also pushed and remote-matched; exact-SHA GitHub Actions run [48885597408](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48885597408) passed.

## V11.0 Task 02 — Telegram runtime checkpoint (2026-12-12)

- Staging migration `telegram_inline_store_menu` is present in migration history as version `20261211211202`, mapped to source migration `20261212000400_telegram_inline_store_menu.sql`; it was not reapplied.
- Verification: Worker 48/48, `npm run check` passed, isolated PostgreSQL 16 integration 1/1. The fixture uses mock HMAC and fulfillment.
- Current main SHA: `3945fa9e21070204eac5ebc88da40770bf563c36`; `origin/main` matches. Exact-SHA Actions run [48885924519](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48885924519) passed.
- Staging receipt/outbox aggregate: 55 receipts, 55 sent, 0 pending/sending/review at query time. This is not live proof for a newly sent Telegram message.
- Cloudflare active version/traffic allocation and live Telegram webhook/reply state remain unverified because the session has no Cloudflare control-plane/deploy access and cannot read the minimized Telegram browser window. No secret was read and no blind Telegram command was sent.
- `TELEGRAM_RUNTIME_VERIFIED` remains BLOCKED; no root cause for reported live silence/503 is established. Webhook authentication, immediate `waitUntil` dispatch and minute Cron recovery are preserved.
## V11 Task 04 — HitMeow reseller core — 2026-12-12

- Audited the current supplier adapter/provider/catalog/balance/purchase code and fetched the public CanBoSo Buyer API 2.3.0 Swagger spec without credentials. The spec confirms only a Telegram Buyer API; it does not establish that HitMeow/@Premikey_bot issues these keys or shares the reseller wallet. No authenticated request or live supplier action was made. See [Task 04 audit](reports/V11_TASK04_HITMEOW_RESELLER.md).
- Pricing now supports percentage, additive VND, and fixed retail price strategies in the existing owner-admin rule scopes, with versioned SQLite migration and legacy percentage preservation. The default remains 13%. Supplier catalog sync remains isolated from internal/manual inventory.
- Commit `d64b5cf7efe50d941d5b7dcf0264676b5c2d6564` is pushed and matches `origin/main`. Focused suites passed 135/135 plus a final Admin audit-view test 1/1; exact-SHA GitHub Actions run [48896182955](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48896182955) passed Python and Worker/PostgreSQL jobs.
- Blocked acceptance: verified HitMeow account/API mapping, safe new credential, authenticated read-only catalog/balance/orders, supplier warranty contract, and supplier cost-change owner notifications. Live purchase stays disabled; ambiguous purchases are never retried. Task 05 is recorded below.

## V11 Task 05 — cart, customers and order management (2026-12-12)

Implementation and acceptance details: [reports/V11_TASK05_CART_CUSTOMERS_ORDERS.md](reports/V11_TASK05_CART_CUSTOMERS_ORDERS.md).

Reused the existing Telegram cart, shared order records, receipt/outbox and Cron. Added numeric private Telegram profile mapping, server-priced MOCK checkout, coupon checks, order history/detail/cancel and expiry cleanup. The staging migration was applied once as `20261211234906:telegram_customer_orders`. Staging remains `MOCK` with checkout disabled; direct customer-table access is denied and only `service_role` may call the RPC.

Local verification passed: Worker 49/49, syntax check and PostgreSQL 16 Worker integration 1/1. These tests use fixtures/fakes and do not prove live Telegram behavior. The implementation does not create payment intents, QR codes, supplier purchases or fulfillment jobs.

Feature commit `482b74d6eaa76feceeb97a575025bec7043dbce0` is pushed to `main`; fetched `origin/main` matched. Exact-SHA GitHub Actions run [48901697503](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48901697503) passed both Python and Worker/PostgreSQL jobs.

Open items: variant/duration line choices, coupon Admin UI, and automatic expiry customer notice. Cloudflare deployment/active traffic and live Telegram testing remain unverified. Do not mark Telegram runtime as verified live. Task 06 details follow.

## V11 Task 06 — Telegram Stars and automatic fulfillment (2026-12-12)

Official Telegram Stars contract and source status: [Task 06 report](reports/V11_TASK06_TELEGRAM_STARS.md). Existing Python Stars mock checkout uses XTR, verifies pre-checkout, records a unique Telegram charge in the append-only XTR ledger, and queues fulfillment. Focused regression passed 40/40 including duplicate payment replay and one mock supplier purchase/delivery. Worker tests pass 49/49 after changing valid pre-checkout updates to receive an immediate localized `ok=false` while checkout remains off.

Still blocked: the shared Worker/Supabase checkout has no Stars intent, verified-payment ledger RPC, or fulfillment trigger; paid-update webhook traffic remains retryable 503. Do not enable invoice dispatch. `CHECKOUT_ENABLED=0` remains in force; no migration, deploy, Telegram invoice, live Stars, or supplier request was made. The official dedicated Stars test environment was not available in this session.

## V11 Task 07 — Hybrid product management — 2026-12-12

Implemented the Task 07 Admin/catalog extension on `main`, reusing the canonical `web_store_products` table and Admin V2.4.2. Added `direct_cost_vnd` and validated `promo_price_vnd`, explicit WEBSITE/TELEGRAM/BOTH selection, and archive restore-to-draft. New products still start draft; unverified SUPPLIER_API mappings cannot publish. Public catalog never selects or returns costs. Existing owner session, request-idempotency and audit paths remain in use.

Local checks: Worker 49/49, `npm run check`, Admin JS syntax, PostgreSQL 16 integration 1/1, diff check. The integration exercised Admin create/publish, shared Telegram catalog visibility, price/channel edits and hide removal. Staging migration `20261212003108:hybrid_product_management_v2` applied once; postflight verified new columns/check, RLS, service_role-only mutation RPC, promo select without cost select and no direct Worker table writes.

Cloudflare Worker deployment was not possible: `npx wrangler whoami` reported the saved auth token expired in this non-interactive environment. Active Worker version/traffic and actual Telegram display remain unverified. Promo price is not yet applied by Telegram cart/order calculations; checkout stays disabled until unified pricing is implemented. See `reports/V11_TASK07_HYBRID_PRODUCTS.md` and `reports/V11_OVERNIGHT_PROGRESS.md`.

V11 Task 07 checkpoint: source commit `39fa5523dc418daa1d4f89d33be5344ee56886ce` is pushed to `main` and matches `origin/main`; exact-SHA GitHub Actions run `48906671577` passed. Staging migration version is `20261212003108`. Cloudflare deploy is still blocked by expired Wrangler auth; see the Task 07 report for limits.

## V11 Task 10 — Telegram Admin

Source commit `959438bb05e343b6ce57d620775fc4313a4995d0` is pushed to `main`, remote matched, and exact-SHA CI [48920404531](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48920404531) passed. Owner-only `/admin` menu/read screens and audited product publish/hide use the shared Worker/Supabase backend. Staging migration `telegram_admin_control_center` is applied (version `20261212023617`); staging remains MOCK and checkout disabled. Worker unit and PostgreSQL 16 integration pass locally. Wrangler auth expired, so this Worker revision is not deployed and live Telegram Admin is not verified. Conversational create/edit, customer, warranty, refund/credit, notification, supplier and inventory write flows remain open.

## V11 Task 11 — Approved Admin Command Center

At start, `main` and `origin/main` matched `d5d96ae57f542c7cbf55d1d69485df687c50a691`. The isolated Admin files and Worker APIs already existed, so no duplicate backend or site was imported. The handoff ZIP's Admin entry loads shared customer/demo scripts and mock seed/hybrid adapters; exact Admin-only visual integration is still open. This checkpoint adds a 430px left drawer with keyboard handling and fixes logout failure reporting. Worker 51/51, PostgreSQL 16 integration 1/1, syntax checks and local Playwright fixture navigation pass. No migration/deploy/live login occurred; Wrangler auth remains expired. See [Task 11 report](reports/V11_TASK11_ADMIN_INTEGRATION.md). Task 11 is partial, and Task 12 criteria have not yet been supplied.

## V12.4 checkpoint

V12.4 acceptance is open. See [the 15 acceptance gates](/reports/V12_FINAL_ACCEPTANCE.md), [integration checkpoint](/reports/V12_FINAL_SUMMARY.md), and [owner actions](/reports/V12_OWNER_ACTION_CHECKLIST.md).
