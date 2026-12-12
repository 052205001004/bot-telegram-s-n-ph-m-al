# Remaining tasks and blockers

The detailed V11 queue is in [V11 progress](../../reports/V11_OVERNIGHT_PROGRESS.md). This is the short restart list.

## Owner/cloud blockers

1. Restore least-privilege Cloudflare staging access; verify active Worker version, traffic split, logs, current webhook and staging Admin. Do not create a broad account token.
2. Reconcile the Supabase migration ledger (9 recorded rows) with the 22 source migration files and historical schema/RPC evidence before applying anything.
3. Obtain actual fresh `/start` and callback evidence from `@LHBAppPremiumAI_Bot`; do not mark Telegram runtime verified from unit tests or old screenshots.
4. Verify supplier identity and API key-to-HitMeow wallet linkage. Rotate the previously disclosed key; do not call supplier APIs with it.
5. Obtain a safe server-side SePay Test Mode token route and matching OCB sandbox HMAC; complete actual Test Mode connection and event checks without live mode.
6. Provide/authorize an official Telegram Stars test environment. First implement the Worker/Supabase XTR intent, payload/user/amount validation, idempotent charge ledger, and one-time fulfillment; keep invoice dispatch disabled until end-to-end tests pass. Product XTR pricing still needs an explicit price model.
7. Design encrypted, bounded manual-service customer intake/retention before collecting values; never ask for credentials.
8. Complete missing Telegram Admin forms and backend actions, exact Admin V2.4.2 Admin-only visual integration and shared cloud Admin APIs.
9. Complete cloud finance/customer/warranty APIs, cost completeness, refunds/compensation audit and profit reconciliation.
10. Select backup retention/RPO/RTO/offsite policy and complete VI/EN privacy/terms review with owner/counsel.

## Do not close these as live gates without new evidence

Telegram runtime/menu, HitMeow contract and wallet, Stars sandbox, SePay sandbox, current Admin deployment/authentication, cloud backup/restore, full security runtime review, and production readiness.

## First safe implementation checks

- Confirm latest `main` and no changes before editing.
- Read the V11 task report that owns the proposed change; avoid repeating already-passed tests.
- For database changes: inspect staging history/schema/RLS/RPC grants first, review migration, local PostgreSQL E2E, then use already-authorized staging only if target and prerequisites are unambiguous.
- Do not deploy in the new context merely because handoff is complete.
