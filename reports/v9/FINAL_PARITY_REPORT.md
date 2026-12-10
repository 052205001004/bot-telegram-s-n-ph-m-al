# V9.1 source parity and verification report

Audit date: 2026-12-10. Scope is the BWD Auto Shop source at kickoff `36e2f44293f899b8b619fd84f85e3f034d3f67bd` plus the V9.1 changes in this delivery. Reference behavior is limited to public documentation, repository source/license evidence, and user-provided screenshots. No proprietary backend or live service was accessed.

## Fixed denominator and measured ratios

The register contains 40 leaf requirements in 20 groups. Three leaves are excluded with stated rationale: two PostgreSQL/Redis deployment criteria because the measured product remains single-node SQLite with no scale/SLO target, and external VND wallet top-up because the bot's digital-goods payment path is Telegram Stars. The applicable denominator is therefore 37.

| Measure | Result | Meaning |
|---|---:|---|
| Applicable source present | 36/37 (97.3%) | At least some corresponding BWD source exists; partial source counts as present. This is not functional parity. |
| Complete offline/mock acceptance evidence | 19/37 (51.4%) | Leaves in `V9.1_REQUIREMENTS.tsv` marked `VERIFIED_OFFLINE`; evidence is local tests/fixtures only. |
| Live-verified applicable requirements | 0/37 (0%) | No live Telegram, supplier, payment, or production operation was performed. |
| Strict parity against the private reference bot | Not calculable | Only screenshots and public contracts are observable; unseen backend behavior cannot be enumerated or scored. |

No 99% functional parity claim is supported. The source-present ratio is not a substitute for completed acceptance, and offline/mock evidence does not establish live behavior.

## Coverage and residual gaps

All 20 groups and individual acceptance notes are in `V9.1_REQUIREMENTS.tsv`. Source inventory, function comparison, API comparison, references/licenses, decisions, tests, and blockers are documented in the neighboring V9 reports. The main remaining source or evidence gaps are:

- Multi-item grouped orders and coordinated partial payment/refund recovery.
- CanBoSo slot/upgrade-account purchase requirements and broader catalog currency/type parity.
- Registry-to-live-checkout wiring and a second supplier contract. Fallback after an uncertain result requires an authoritative terminal/fencing guarantee; no live adapter currently implements that guarantee.
- Public reseller payment, full financial reconciliation, warranty attachments/replacement delivery, and complete Web Admin localization.
- Live Telegram/payment/supplier verification and proprietary reference behavior.

## Reference limits and safety

REA and Telegram-reference analysis is restricted to normal user-visible evidence already supplied; no private logic or undocumented endpoint is inferred. Supplier documentation is used only for published contracts. No real token/key was read or created, and no live purchase, payment, Docker Engine change, or deployment occurred. Temporary databases and fake providers were used for tests and the local SQLite benchmark.

## Delivery verification

Latest checkpoint regression: **254/254 passed in 44.882 s**; focused supplier/warranty tests **26/26**, Admin Web **28/28**, shop/order-export **26/26**, checkout/Stars/fulfillment **29/29**; all 71 root Python files compile. Grouped Stars checkout remains in progress, so this is not the final delivery report. Source/documentation/remote commit SHAs are appended after final push. See `TEST_RESULTS.md`, `HANDOFF.md`, and the top section of `START_HERE.md`.
