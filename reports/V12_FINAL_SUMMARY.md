# V12.4 integration checkpoint

The Cloudflare Worker connects Telegram Customer, Telegram Admin and the approved Admin V2.4.2 shell to the same Supabase staging project through service-side RPCs. Catalog, cart, order, payment, hybrid supplier, inventory, manual work, fulfillment and ledger share this schema. Customer support request capture shares the order records. The old Python runtime remains in source to preserve operational history and compatibility.

See [the 15 acceptance gates](V12_FINAL_ACCEPTANCE.md) and [owner actions](V12_OWNER_ACTION_CHECKLIST.md). Open work includes authenticated staging acceptance, finance reporting, and warranty/support review and resolution.

For the Free Plan, retain seven daily and four weekly encrypted logical dumps at an owner-approved destination. A daily successful dump targets up to 24 hours of data loss. Restore to disposable PostgreSQL with access roles and extensions, verify grants, schema, ledger and delivery idempotency, then measure elapsed recovery time. RTO for staging is unmeasured. The fixture restore elapsed time includes its test harness and provides no staging RTO. See [Supabase backup guidance](https://supabase.com/docs/guides/platform/backups), [Worker limits](https://developers.cloudflare.com/workers/platform/limits/), and [the existing restore drill](V11_TASK14_BACKUP_RESTORE.md).
