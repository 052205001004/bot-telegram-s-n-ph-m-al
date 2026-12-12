# Project context

## Identity

- Current product name: **LHBAppPremiumAI Shop**. Former name: BWD Auto Shop.
- GitHub: `052205001004/bot-telegram-s-n-ph-m-al`, branch `main`.
- Telegram bot: `@LHBAppPremiumAI_Bot`; support: `@Lehoaibao09`.
- Workspace: `C:\bot telegram bán al`.

## Active scope and decisions

- V11.0 Tasks 01–15 continue the accumulated V10.1–V10.9 requirements; this handoff consolidates them without resetting the Goal.
- Phase One on `main` is Telegram Bot + approved Admin-only integration + shared Worker/Supabase backend.
- Do not import/deploy the full customer website, do not use Vercel in this phase, and do not touch `website-ban-al-va-premium`.
- The owner says a separate ChatGPT project is developing the customer website under MASTER PROMPT WEB V5.0 (72 tasks); a later ZIP handoff will integrate it against the backend.
- Keep the fixed V9.1 parity denominator and feature matrix. Do not recalculate project completion from test counts.
- Prefer existing canonical source and shared product/order data; do not create a parallel production backend.
- Safe local/MOCK work, authorized staging reads and reviewed additive staging migrations are distinct from deployment or live acceptance.

## Current acceptance posture

The V11 report records 2/15 narrowly scoped gates passed and 13/15 not passed. Production is **not ready**. These are gate results, not a percentage of project functionality. Current Cloudflare active version/traffic and fresh Telegram replies are unknown/unverified despite older historical live successes.

See [final acceptance](../../reports/V11_FINAL_ACCEPTANCE.md), [morning summary](../../reports/V11_MORNING_SUMMARY.md), and [overnight progress](../../reports/V11_OVERNIGHT_PROGRESS.md).
