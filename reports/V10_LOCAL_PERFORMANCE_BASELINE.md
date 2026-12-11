# V10 local performance baseline

Measured: 2026-12-11 (Asia/Bangkok). Production source baseline: `f70c0aef89ea22d2eaa99c306df1bd6208c65e87`; only the local test harness was instrumented for these measurements.

## Environment

- Windows `10.0.26300`, x64; 12th Gen Intel Core i7-12700H, 20 logical CPUs, 15.6 GiB reported memory.
- Node.js `v26.7.0`; Python `3.11.9`; disposable Docker image `postgres:16-alpine`.
- All samples were serial, low-load, and local. The temporary PostgreSQL container exposed its port on `127.0.0.1` only. Worker `fetch` calls used in-memory mock responses; no measured request was sent over the Internet.

## Measurements

| Path | Samples | Mean | Median | P95 | Max | Fixture details |
|---|---:|---:|---:|---:|---:|---|
| Worker catalog | 50 | 0.238 ms | 0.197 ms | 0.568 ms | 1.085 ms | 25 mock products; 5 warm-up requests; Worker runs in-process and uses an in-memory fetch adapter. |
| Verified webhook | 25 | 0.661 ms | 0.585 ms | 1.104 ms | 1.253 ms | 5 warm-ups; mock signed OCB-shaped event; HMAC validation, payload digest/encryption and an in-memory RPC response. No SePay/Test Mode or PostgreSQL write. |
| Admin reconciliation | 30 | 50.693 ms | 48.433 ms | 70.390 ms | 82.152 ms | Authenticated loopback HTTP GET; each request reads a disposable PostgreSQL fixture through the dedicated RLS/column-limited role. |

No clear performance defect appeared in these measurements, so no production runtime code was changed for performance.

## Reproduce

From the repository root, with Docker available and project requirements installed:

```powershell
npm run check --prefix cloudflare/worker
npm run test:postgres --prefix cloudflare/worker
```

The PostgreSQL command runs the existing isolated migration/Worker/backup/restore acceptance and prints `LOCAL_BENCH_ENV`, `LOCAL_BENCH`, and `LOCAL_BENCH_ADMIN_PG_HTTP` lines. It creates and removes its own temporary container. It does not use a live database, real credential, payment, supplier purchase, or deployment.

## Limits and acceptance

- Catalog/webhook numbers are in-process handler costs plus an in-memory mock response. They do not include Cloudflare edge/runtime overhead, cold start, TLS, Internet RTT, Supabase query latency, or provider delivery time.
- Admin latency includes a new local PostgreSQL connection and its permission checks for each request. It is not a Cloudflare-to-Supabase measurement and does not prove production throughput or concurrency capacity.
- The admin reader was connected to the disposable local PostgreSQL fixture for this test. The application's `WEB_STORE_LOCAL_ADMIN_DSN` remains unset by default; no cloud admin reader or Supabase migration is configured.
- Checkout remains disabled. `PRODUCTION_READY` remains `NO`; cloud/provider owner actions are listed in [Owner actions required](OWNER_ACTION_REQUIRED.md).
