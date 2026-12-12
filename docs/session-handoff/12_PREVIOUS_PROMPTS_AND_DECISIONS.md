# Prompt and decision history

This index preserves the durable requirements without copying every prompt verbatim. Earlier prompt files and the conversation remain the detailed source of record.

## Accumulated business requirements

- V9.1: fixed parity denominator and strict reporting; never change the denominator to improve a score.
- V9.2: owner-approved refunds, separate non-cash credit, auditability; do not automatically approve normal refunds.
- V9.4–V9.7: prioritize HitMeow reseller core, use verified public contract, don't invent endpoints or equate CanBoSo with HitMeow; preserve all code; mock/sandbox only.
- V10.1–V10.6: hybrid product model, secure cloud, SePay OCB sandbox work, Telegram/Worker, and approved Admin integration; no secret leakage or live sale.
- V10.7: Admin-only integration on `main`; customer website intentionally deferred to another project/branch; use one shared Worker/Supabase backend.
- V10.9: MCP-enabled workflow but use only connected capabilities actually verified.
- V11.0 Tasks 01–15: run a continuous, testable sequence; preserve constraints; produce a complete acceptance record. They are tracked in [TASKS.md](../../TASKS.md) and [V11 progress](../../reports/V11_OVERNIGHT_PROGRESS.md).

## Effective boundaries

- Newest applicable scope wins when an earlier prompt conflicts; V10.7/V11 protect the Admin-only boundary.
- No new Goal. New chat is a session migration only. Owner will provide MASTER PROMPT V11.1 after loading this package.
- Keep MOCK/checkout-off, no live financial/provider actions, no Vercel deployment, no website-branch changes.
- No login/password/API key/token/session values in chat, source, logs, or handoff.

## Lessons from prior incidents

- A Cloudflare version marked Ready can still receive 0% traffic; verify traffic allocation and observed requests separately.
- A BotFather description is not a bot-authored reply. Only fresh Telegram message evidence verifies user-visible behavior.
- `successful_payment` cannot be acknowledged until durable charge, ledger and fulfillment processing is implemented. Don't send Stars invoices while the pipeline is missing.
- Never retry supplier purchases when the previous result is uncertain. Telegram `sendMessage` is not idempotent; uncertain delivery goes to review.
- Staging migration reports, source migration files and the current Supabase migration ledger disagree in count. Resolve that before any DDL.
- Keep historical deployed success separate from current runtime verification.
