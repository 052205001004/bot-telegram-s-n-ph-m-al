# Free-Tier Cost Analysis — V10

As of 2026-12-11. A Supabase Free staging project, Cloudflare Free Worker and Pages previews exist. Provider dashboards showed Free plans at setup, but actual combined spend, SePay overage, and OCB/VA fees were not verified. Therefore total cost is **unknown**, not established as 0 VND. Recheck provider quotas and fees before accepting traffic.

| Service | Current published free allowance / condition | Fit and cost control |
|---|---|---|
| Cloudflare Workers | Plan limits and rate-limit availability must be checked against the current account and configuration. | A staging Worker and Pages preview now exist and serve only MOCK/read-only catalog data. Public endpoint rate limiting is not configured or verified. |
| Cloudflare Queues | 10,000 operations/day; 24-hour free retention; retries use more operations. | A durable fulfillment queue would need idempotent operations and backlog/expiry alerts. |
| Cloudflare R2 | 10 GB-month; 1M Class A and 10M Class B requests/month free; usage beyond free tier can be billable. | Not needed for the owner-provided static logo. No bucket created. |
| Supabase Free | Current quota, pause behavior, backup and egress conditions must be rechecked in the owner's dashboard. | A separate staging project exists. Cloud backup/restore and total billing are unverified; local fixture restore is not cloud recovery evidence. |
| Vercel Hobby | $0 but personal/non-commercial only. | Excluded for this commercial shop. |

Sources: [Cloudflare Workers](https://developers.cloudflare.com/workers/platform/limits/), [Queues](https://developers.cloudflare.com/queues/platform/pricing/), [R2](https://developers.cloudflare.com/r2/pricing/), [Supabase](https://supabase.com/pricing), [Vercel Hobby](https://vercel.com/docs/plans/hobby).

No payment card was added, no paid upgrade selected, and no usage generator/keep-alive was run. Recheck quotas at deployment time because providers can change limits and prices.
