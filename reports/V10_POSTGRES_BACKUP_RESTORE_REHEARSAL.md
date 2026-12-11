# V10 PostgreSQL Backup/Restore Rehearsal

Date: 2026-12-11 (Asia/Bangkok)

## Result

**PASS — isolated fixture-only logical backup and restore.** The existing Worker/PostgreSQL integration test was extended to run a `pg_dump` from one temporary PostgreSQL 16 database and restore it with `psql` into a second temporary database. The test sets checkout to its safe disabled state before backup.

After restore, assertions confirmed:

- Checkout remains disabled.
- The fixture order remains `fulfilled`.
- The order retains both ledger entries: customer payment `180000` VND and mock supplier cost `159000` VND.
- Its fulfillment job remains `delivered`, with exactly one delivered mock inventory row.
- Running `process_web_store_fulfillment()` against the restored database does not change the order, ledger count, or delivered-inventory count.

The test output included `LOCAL_POSTGRES_BACKUP_RESTORE=PASS` and `LOCAL_POSTGRES_WORKER_E2E=PASS`; 1 test passed, 0 failed, in 63.0 seconds total. The temporary container and image pulled for the run were removed by the harness. Existing stopped containers were left untouched.

## Re-run

From the repository root, with Docker Engine already running:

```powershell
npm run test:postgres --prefix cloudflare/worker
```

The harness uses `POSTGRES_TEST_IMAGE` when set, otherwise `postgres:16-alpine`. It creates an isolated container with source database `postgres` and restore target `restore_target`, applies the mock storefront migration, exercises the existing fixture checkout/payment/fulfillment flow, dumps the completed fixture state, and restores it to the target database. It always removes its own temporary container; if the image was not present before the run, it also removes the image afterward.

The same commands are now included in `.github/workflows/tests.yml` in a standard `ubuntu-latest` job, alongside Worker unit tests and Node syntax checks. The workflow triggers on pushes and pull requests, has only `contents: read`, defines no secrets, and does not deploy. GitHub CLI confirmed this repository is public; GitHub documents standard hosted runners as free for public repositories. The final hosted run for the workflow commit is pending until that commit is pushed.

The first hosted run at workflow commit `e5c976ed6e706f1111265d55ac2eb442351936bf` passed the Worker unit and syntax steps, but the PostgreSQL harness hit a startup race: `pg_isready` can observe the Postgres image's short-lived initialization server. The harness now requires three consecutive successful SQL probes before migration setup. Local PostgreSQL E2E plus backup/restore passed again after this change. The corrected workflow run for `6937ce3d367c14edee0d6869a6cc9f2e46095579` succeeded: both the Worker/PostgreSQL job and the retained Python job passed (GitHub Actions run [48683842417](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48683842417)).

## Limits

This is a logical data recovery check on one local PostgreSQL cluster, using two temporary databases and fake fixture data. The dump stream is passed directly between processes and is not retained as a backup artifact. It does not validate encrypted/off-site backup storage, scheduled retention, credentials or key recovery, cluster-global roles, grants/ACL restoration (`pg_dump --no-acl` is used), cross-version or cross-region restore, Supabase permissions/runtime, cloud RPO/RTO, or operational restore procedures. No Supabase, Cloudflare, SePay, HitMeow, customer data, or live transaction was used.
