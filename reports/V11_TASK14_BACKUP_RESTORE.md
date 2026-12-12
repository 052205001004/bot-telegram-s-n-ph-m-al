# V11 Task 14 — Backup and restore report

**Date:** 2026-12-12 (Asia/Bangkok)

## Result

**PASS — isolated local PostgreSQL 16 fixture backup/restore drill.** Command:

```powershell
npm run test:postgres --prefix cloudflare/worker
```

The existing harness created two disposable databases, migrated and seeded fixture-only MOCK data in the source, streamed a logical dump into a second database, then asserted restored order state, append-only ledger entries, checkout disabled, and a delivered fulfillment/inventory item remained delivered exactly once. Reprocessing after restore did not alter state or create another delivery. The integrated PostgreSQL test passed **1/1**; total harness duration was about 130.6 seconds including setup and E2E, not restore-only time. No dump artifact was retained.

The fixture used no real customer/account payload, external service, supplier, Telegram or payment provider. This drill does not test encryption at rest/offsite, retention automation, key recovery, PostgreSQL roles/ACLs (`pg_dump --no-acl`), Supabase project restore, cross-region recovery, cloud RPO/RTO, or operational authorization.

## Existing backup paths

- `reports/V10_POSTGRES_BACKUP_RESTORE_REHEARSAL.md` records the repeatable local procedure and its limitations.
- `scripts/backup.ps1` and `scripts/backup.sh` are SQLite `db_copy.py` wrappers. They are not a PostgreSQL/Supabase cloud backup path.
- Supabase Free has no scheduled automatic database backups. Supabase advises manual exports on Free; see [Free plan backup FAQ](https://supabase.com/kb/faqs/platform/free-plan-backups) and [official database backup guide](https://supabase.com/docs/guides/platform/backups).
- Cloudflare R2 is not configured and was not created; this review does not add resources or costs.

## Safe repeatable cloud procedure (not executed)

1. Owner selects an approved encrypted offsite destination, retention window, access principals, and deletion policy. Keep credentials out of shell history, repository and logs.
2. Export schema/data using the Supabase-documented `supabase db dump` or `pg_dump` method from a controlled machine. Store the artifact only in the approved encrypted destination; never commit it.
3. Record timestamp, project identifier, migration version, and a checksum separately from the dump. Do not include secrets in that manifest.
4. Restore only into a new disposable isolated PostgreSQL/Supabase target. Never restore over the active staging project as a drill.
5. Apply the documented role/extension/ACL setup through a reviewed procedure; the local drill deliberately omits ACLs and is not sufficient evidence for this step.
6. Verify migration history, RLS, browser-role denial, service-role RPC access, checkout remains disabled, sample order/ledger reconciliation, and idempotent fulfillment. Delete the disposable target and test dump according to the approved retention policy.

## Status

| Check | Status |
|---|---|
| Local MOCK dump and restore | PASS |
| Restored order/ledger/checkout lock/fulfillment idempotency | PASS |
| Staging/cloud backup | NOT RUN |
| Encrypted offsite storage and retention | BLOCKED — owner decision required |
| Supabase cloud restore and RPO/RTO | NOT VERIFIED |
| R2 | NOT CONFIGURED; no resource created |

No active staging database was overwritten and no live customer data was read or copied.
