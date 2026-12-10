# Performance and Reliability — V10

No Telegram, HitMeow, or public cloud load test was run. A local temporary SQLite mock benchmark created unique test orders at 10/50/100 concurrent workers. It made no payment and did not use the project database.

| Concurrent writes | Requests / errors | Wall time | Throughput | p50 | p95 | max |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 10 / 0 | 0.161 s | 61.98 req/s | 86.79 ms | 142.11 ms | 159.33 ms |
| 50 | 50 / 0 | 0.939 s | 53.23 req/s | 377.21 ms | 823.37 ms | 929.58 ms |
| 100 | 100 / 0 | 2.287 s | 43.72 req/s | 1,222.88 ms | 2,134.99 ms | 2,281.81 ms |

The rising latency indicates SQLite write serialization under this synthetic load. This is not a cloud-capacity claim; CPU/memory instrumentation was unavailable, and queue backlog/recovery time was not measured. Do not load test Telegram or HitMeow.

Current reliability evidence is limited to deterministic SQLite/mock recovery tests for duplicate payment/purchase events, restart recovery, ambiguous supplier outcomes, delivery retries and owner review. Cloud queues, backups, runtime metrics and recovery times are not verified because no staging resources exist.
