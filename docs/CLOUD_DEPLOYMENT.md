# Cloud Deployment Guide (Staging Only)

Current status: the repository is **not deployed**. The source runs as a persistent Python process with SQLite, Telegram long polling and background threads. Do not deploy it as a Cloudflare Worker/Vercel function by changing only environment variables.

Before deployment, implement and review a cloud-compatible boundary: Telegram webhook verification and durable update deduplication; a persistent transactional database with tested migration/rollback; durable idempotent jobs; secret management; monitoring; and backup/restore. Keep `BWD_ENABLE_LIVE_PURCHASE=0` and use test-only bot/payment credentials.

Provider fit and free-tier constraints are in [Cloud Compatibility Audit](../reports/CLOUD_COMPATIBILITY_AUDIT.md) and [Free-Tier Cost Analysis](../reports/FREE_TIER_COST_ANALYSIS.md). Do not use Vercel Hobby for commercial activity. Do not create or upgrade resources until the owner has reviewed provider terms, permissions and quota exposure.

After a compatible staging implementation exists, use a separate test database and bot, deploy only to a private staging URL, then verify health, webhook authentication, idempotency, queue retry/review, migrations, backup/restore and shutdown. Never enable live purchases or public checkout in staging.
