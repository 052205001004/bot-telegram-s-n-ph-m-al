# V9.1 source parity and verification report

Audit date: 2026-12-10. Scope is the BWD Auto Shop source at kickoff `36e2f44293f899b8b619fd84f85e3f034d3f67bd` plus the V9.1 changes in this delivery. Reference behavior is limited to public documentation, repository source/license evidence, and user-provided screenshots. No proprietary backend or live service was accessed.

## Fixed denominator and measured ratios

The register contains 40 leaf requirements in 20 groups. Three leaves are excluded with stated rationale: two PostgreSQL/Redis deployment criteria because the measured product remains single-node SQLite with no scale/SLO target, and external VND wallet top-up because the bot's digital-goods payment path is Telegram Stars. The applicable denominator is therefore 37.

| Measure | Result | Meaning |
|---|---:|---|
| Applicable source present | 36/37 (97.3%) | At least some corresponding BWD source exists; partial source counts as present. This is not functional parity. |
| Complete offline/mock acceptance evidence | 26/37 (70.3%) | Leaves in `V9.1_REQUIREMENTS.tsv` marked `VERIFIED_OFFLINE`; evidence is local tests/fixtures only. |
| Live-verified applicable requirements | 0/37 (0%) | No live Telegram, supplier, payment, or production operation was performed. |
| Strict parity against the private reference bot | Not calculable | Only screenshots and public contracts are observable; unseen backend behavior cannot be enumerated or scored. |

No 99% functional parity claim is supported. The source-present ratio is not a substitute for completed acceptance, and offline/mock evidence does not establish live behavior.

## Coverage and residual gaps

All 20 groups and individual acceptance notes are in `V9.1_REQUIREMENTS.tsv`. Source inventory, function comparison, API comparison, references/licenses, decisions, tests, and blockers are documented in the neighboring V9 reports. The main remaining source or evidence gaps are:

- Multi-item order groups are now source complete for MOCK and coordinated per-item Stars invoices, including partial-payment recovery. One Telegram invoice cannot cover multiple independently fulfilled BWD orders; refunds remain child-order scoped.
- Remaining CanBoSo slot completion/upgrade-account purchase requirements and broader catalog currency/type parity.
- Registry-to-live-checkout wiring and a second supplier contract. Fallback after an uncertain result requires an authoritative terminal/fencing guarantee; no live adapter currently implements that guarantee.
- Public reseller payment, automatic supplier-cost ingestion and external-balance reconciliation, and supplier warranty replacement.
- Live Telegram/payment/supplier verification and proprietary reference behavior.

Earlier V9.6 slot checkpoint `2e105d0998fe8129281125709dbe448939fae2b8` added encrypted email/duration input, metadata validation and direct completed+invited response handling. At that checkpoint, `paid + waiting_seller` required review. The V9.6 Terms acceptance gate was added at `f04343d329f33b2374dff49300714e6ed826bbe2`; it is mock-tested, but owner-authored terms are not configured and live behavior is pending. The V9.1 offline acceptance numerator remains 26/37; its fixed 40-total/37-applicable denominator is unchanged. The then-current full regression was 393/393 (75.142 s); focused Terms/supplier/payment tests were 38/38.

V9.6 continuation at `ac2550bc6a5f1d56083cf2277fed489dc95b30fb` adds background reconciliation for accepted slot orders: exact order-history status and `deliveredAt` are required before queuing customer delivery; polling is bounded, persists Retry-After backoff across restarts, and never resubmits the purchase. This completes the fixed V9.6 slot-tracking core check under mock/public-contract evidence. `V91-04.01` remains PARTIAL because upgrade-account input handling and live supplier behavior remain unresolved. The fixed V9.1 offline numerator remains **26/37** and its 40-total/37-applicable denominator is unchanged. Full regression: **399/399** (75.930 s); focused purchase/fulfillment/checkout: **50/50**.

## Reference limits and safety

REA and Telegram-reference analysis is restricted to normal user-visible evidence already supplied; no private logic or undocumented endpoint is inferred. Supplier documentation is used only for published contracts. No real token/key was read or created, and no live purchase, payment, Docker Engine change, or deployment occurred. Temporary databases and fake providers were used for tests and the local SQLite benchmark.

## Delivery verification

Final offline regression: **292/292 passed in 94.358 s** after adding two combined local customer/reseller Admin recovery journeys. Focused Admin/Telegram localization passed 48 tests; customer localization passed 71 tests; integrated journeys passed 2 tests. The suite includes explicit private Telegram warranty caption ingress, owner-scoped encrypted storage, bounded 5 MiB downloads and duplicate handling; Web Admin catalog audit across eight pages; and English Telegram Admin fixed replies and dynamic labels. AST inventory is 80 Python files/847 symbols. Compile-all, Compose config and diff checks passed. Source commit `33043516cf6c15a90f1018a70c1408ce0d8be016` is pushed and matched `origin/main`; no live service or Docker Engine/container was used.
