# V12.3 Admin Command Center and Finance

Reference: owner ZIP `LHB-Web-V2.4.2-Codex-Handoff.zip`. Its Admin entry uses the shared lab app and demo data. The staging Admin retains the previously integrated V2.4.2 shell and reads through the authenticated Worker.

| Area | Status | Evidence and open work |
| --- | --- | --- |
| Owner baseline and product CRUD | PASS | Prior owner acceptance covers Telegram sign-in, draft creation, price edit, archive and audit. |
| Sidebar and inventory navigation | PASS | Local regression traverses all current sidebar panels, including older responses for the same panel arriving after a newer navigation. The body shows a loading state immediately. |
| Overview and categories | PARTIAL | Existing authenticated overview and category editor. Full ZIP comparison and responsive acceptance pending. |
| Inventory | PARTIAL | Manual, CSV/XLSX, preview, encryption, batches, quarantine, reservation, movements and fulfillment have Phase 03 backend coverage. Authenticated staging import remains pending. |
| Orders | PARTIAL | Recent order search by ID, SKU or title, state filter, item and payment timestamp details, fulfillment projection. Full detail, cancellation, allocation and per-order audit acceptance remain open. |
| Supplier catalog and balance | BLOCKED | Live catalog and balance await independent HitMeow wallet verification. |
| Manual services and Telegram Admin | PARTIAL | Existing owner queue, state transitions, notifications and numeric Telegram authorization. Telegram editing and remaining management actions need acceptance. |
| Financial ledger and reports | PARTIAL | Existing ledger and reconciliation screens with separate XTR and VND display. Period and dimension reporting, exports and true-data exclusion acceptance remain open. |
| Warranty and support | PARTIAL | Customer request capture exists. Owner review, replacement, compensation and lifecycle acceptance remain open. |
| Customer and Settings panels | NOT_IMPLEMENTED | No complete staging panels evidenced. |
| Authorization | PARTIAL | Local Worker auth regression and Phase 03 direct staging API checks. Full V12.3 access matrix remains open. |
| Authenticated browser journey | BLOCKED | No authenticated V12.3 browser evidence collected for the full QA journey across desktop, tablet and mobile. |

Staging safety baseline: payment and supplier MOCK, checkout disabled.
