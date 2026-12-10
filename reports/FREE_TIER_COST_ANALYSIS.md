# Free-Tier Cost Analysis — V10

As of 2026-12-11. No resources were created; observed actual cloud spend for this run is **0 VND**. This is not a promise that a future deployment will remain free.

| Service | Current published free allowance / condition | Fit and cost control |
|---|---|---|
| Cloudflare Workers | 100,000 requests/day; 10 ms CPU/request and cron; 5 crons/account. | Current persistent Python app does not fit Worker request semantics. Keep spend limits and monitoring before any future resource creation. |
| Cloudflare Queues | 10,000 operations/day; 24-hour free retention; retries use more operations. | A durable fulfillment queue would need idempotent operations and backlog/expiry alerts. |
| Cloudflare R2 | 10 GB-month; 1M Class A and 10M Class B requests/month free; usage beyond free tier can be billable. | Not needed for the owner-provided static logo. No bucket created. |
| Supabase Free | $0; 500 MB DB, 5 GB egress, 1 GB file storage; two active projects; low-activity projects can pause after a week; no automatic backups. | Not yet created. Pause/recovery and backup risks make it unsuitable as an assumed always-on production database. |
| Vercel Hobby | $0 but personal/non-commercial only. | Excluded for this commercial shop. |

Sources: [Cloudflare Workers](https://developers.cloudflare.com/workers/platform/limits/), [Queues](https://developers.cloudflare.com/queues/platform/pricing/), [R2](https://developers.cloudflare.com/r2/pricing/), [Supabase](https://supabase.com/pricing), [Vercel Hobby](https://vercel.com/docs/plans/hobby).

No payment card was added, no paid upgrade selected, and no usage generator/keep-alive was run. Recheck quotas at deployment time because providers can change limits and prices.
