# Cloud Compatibility Audit — V10

Date: 2026-12-11. Read-only account inspection used the Chrome profile “Telegram bán al”.

## Current source fit

- `shop.py` uses Telegram long polling; `background.py` starts recurring Python worker threads.
- `admin_web.py` is a Python `ThreadingHTTPServer`; the durable data layer is SQLite with filesystem paths and transaction semantics.
- The `Dockerfile` starts `shop.py` as a persistent process. It does not build a static admin frontend or a cloud webhook/queue runtime.
- Cloudflare Python Workers execute under Pyodide/V8 and use the Worker request/event model; this does not host the current polling process, threads, `ThreadingHTTPServer`, and durable SQLite file as-is. A port would require a bounded webhook adapter, durable store, queue consumer and shared business-contract tests.
- Supabase would require a real SQLite-to-PostgreSQL adapter/migration, concurrency and transaction proof, RLS decisions and restore testing. No Supabase organization/project existed in the inspected account.
- Vercel workspace showed no project. Hobby is restricted to personal/non-commercial use; this shop is commercial, so it is not an acceptable deployment target under that plan.
- Cloudflare account dashboard was authenticated, but had no app deployed. Creating Cloudflare resources is deferred until a compatible staging app is ready and any account/terms/billing gates are resolved.

## Free service constraints reviewed

- Workers Free currently documents 100,000 requests/day and 10 ms CPU per request/cron, 128 MB memory, 5 cron triggers/account. These limits do not make the present architecture compatible.
- Queues Free documents 10,000 operations/day and 24-hour retention; retries add operations. Above included amounts/other paid-plan conditions may incur charges.
- R2 currently lists 10 GB-month storage, 1 million Class A and 10 million Class B requests/month free; overage is billable. No bucket exists or was created.
- Supabase Free lists 500 MB database, 5 GB egress, 1 GB storage, two active projects, and auto-pauses low-activity projects after a week. Automatic backups are not included on Free.
- Vercel Hobby is free but non-commercial; excluded for this store.

Official references: [Workers limits](https://developers.cloudflare.com/workers/platform/limits/), [Queues pricing](https://developers.cloudflare.com/queues/platform/pricing/), [R2 pricing](https://developers.cloudflare.com/r2/pricing/), [Supabase pricing](https://supabase.com/pricing), [Supabase free-project pausing](https://supabase.com/docs/guides/platform/free-project-pausing), [Vercel Hobby terms](https://vercel.com/docs/plans/hobby), [Python Workers runtime](https://developers.cloudflare.com/workers/languages/python/how-python-workers-work/).

## Decision

`FREE_CLOUD_STAGING_DEPLOYED = BLOCKED`; no resource was created and actual infrastructure cost remains 0 VND. First implement and locally verify a cloud boundary with durable idempotency, transaction integrity, secret handling, and restart recovery. Do not claim Cloudflare/Supabase/Vercel runtime compatibility based on static configuration alone.
