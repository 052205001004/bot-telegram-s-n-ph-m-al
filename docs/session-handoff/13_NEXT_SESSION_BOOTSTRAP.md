# Bootstrap prompt for the next Codex chat

Paste this prompt in the new thread inside Project **bot telegram**, workspace `C:\bot telegram bán al`:

```text
Continue the existing LHBAppPremiumAI Shop project in the same workspace and repository. This is session pickup, not a new project or Goal.

First read docs/session-handoff/00_START_HERE.md, then all relevant files in docs/session-handoff/, GOAL.md, TASKS.md, HANDOFF.md, reports/V11_OVERNIGHT_PROGRESS.md, reports/V11_FINAL_ACCEPTANCE.md, reports/V11_MORNING_SUMMARY.md and reports/OWNER_ACTION_REQUIRED.md.

Verify git branch/status/HEAD/origin/main, latest GitHub Actions, open PRs, worktrees and current tool connections. Do not rely only on these documents. Preserve work/ and UNIVERSAL_CHATGPT_SKILL_BRIDGE/. Never inspect/print credential values. Check current Cloudflare authentication and Supabase migration history before cloud steps; note the handoff's source-vs-staging migration discrepancy. Do not deploy or apply migration just because it appears in source.

Keep all accumulated V9.1–V11 boundaries: branch main; no customer website integration, no change to website-ban-al-va-premium, no Vercel, no duplicate backend, no real payment/purchase/refund, no added cost, no sales. Keep checkout off and MOCK. Do not use the compromised HitMeow key. Do not treat mock/CI as live acceptance.

This session migration is complete only after context and current state are checked. The owner intends to provide MASTER PROMPT V11.1 after that. Until the owner sends V11.1, do not start another business implementation or create a duplicate Goal. Then continue the existing Goal according to the new owner prompt and existing acceptance matrix.
```

## Codex transfer support

Codex's `create_thread` tool is available and the current project is `bot telegram` at this workspace. If this package has been committed/pushed, create a thread in the same project on the existing `main` branch using the prompt above. Do not create a new Git branch or worktree. If the tool fails or the project binding cannot be retained, report that and have the owner paste the bootstrap prompt manually.
