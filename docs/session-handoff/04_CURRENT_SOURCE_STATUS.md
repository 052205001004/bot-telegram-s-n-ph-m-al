# Current source and Git status

Checked 2026-12-12 (Asia/Bangkok).

## Main checkout

- Path: `C:\bot telegram bán al`
- Remote: `https://github.com/052205001004/bot-telegram-s-n-ph-m-al.git`
- Branch: `main`
- `HEAD`: `c9c5d608df6358165b440332edd3ab649fe93be8`
- `origin/main`: `c9c5d608df6358165b440332edd3ab649fe93be8`
- Tracked changes: none.
- Untracked: 2,026 files, primarily owner-preserved `work/` (including archived references and old virtual environments) and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/`, plus `.audit/v11-execution.tsv`. These were not added to Git; preserve them.
- No open PRs were returned by `gh pr list --state open`.
- GitHub CLI is authenticated as account `052205001004`; token is in OS keyring, never record its value.
- Latest Actions run [48932351962](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48932351962) succeeded on `c9c5d608…`: 456 Python, 51 Worker, 1 PostgreSQL integration test; zero failures.

## Other linked worktrees

All 18 non-main worktrees have no tracked modifications and no untracked files (checked with `git status --porcelain -uall`). They are historical/feature branches, not active subagents. Do not merge or delete them without a task-specific review.

| Branch | HEAD | Path suffix |
|---|---|---|
| `codex/admin-dashboard-ops` | `530312e` | `.codex/worktrees/codex/admin-ops/bot-telegram-s-n-ph-m-al` |
| `codex/bwd-admin` | `e8da012` | `.codex/worktrees/bwd-admin/bwd` |
| `codex/bwd-reseller` | `c56f5c0` | `.codex/worktrees/bwd-reseller/bwd` |
| `codex/bwd-restock` | `4657206` | `.codex/worktrees/bwd-restock/bwd` |
| `codex/dashboard-audit` | `cb81f7d` | `.codex/worktrees/dashboard-audit/bot-telegram-s-n-ph-m-al` |
| `codex/feature-matrix-audit` | `641a6f5` | `.codex/worktrees/codex/feature-matrix/bot-telegram-s-n-ph-m-al` |
| `codex/language-i18n` | `935c423` | `.codex/worktrees/codex/language/bot-telegram-s-n-ph-m-al` |
| `codex/order-history-details` | `0427249` | `.codex/worktrees/codex/order/bot-telegram-s-n-ph-m-al` |
| `codex/telegram-admin-orders` | `b7ad935` | `.codex/worktrees/codex/telegram-admin-orders/bot-telegram-s-n-ph-m-al` |
| `codex/telegram-inline-ui` | `818e33b` | `.codex/worktrees/codex/telegram-inline-ui/bot-telegram-s-n-ph-m-al` |
| `codex/v91-multicart` | `03e0e64` | `.codex/worktrees/codex/v91-multicart` |
| `codex/v91-providers` | `d5324e4` | `.codex/worktrees/codex/v91-providers` |
| `codex/v92-credit` | `0f8fcfb` | `.codex/worktrees/codex-v92-credit/bot-telegram-shop` |
| `codex/v92-refund` | `a1a52f8` | `.codex/worktrees/codex-v92-refund/bot-telegram-shop` |
| `codex/v92-support` | `fe140e4` | `.codex/worktrees/codex-v92-support/bot-telegram-shop` |
| `codex/v94-hitmeow-core` | `6557cea` | `.codex/worktrees/codex/v94-hitmeow-core/bot-telegram-shop` |
| `codex/warranty-history` | `ef72ad6` | `.codex/worktrees/codex/warranty/bot-telegram-s-n-ph-m-al` |
| `codex/warranty-history-ui` | `a012664` | `.codex/worktrees/codex/warranty-ui/bot-telegram-s-n-ph-m-al` |

Only `codex/admin-dashboard-ops`, `codex/feature-matrix-audit`, `codex/language-i18n`, `codex/order-history-details`, `codex/warranty-history`, and `codex/warranty-history-ui` have `origin/main` tracking and were respectively ahead by 1, 1, 1, 2, 1, 1 and behind by 205, 209, 209, 205, 209, 205 commits at inspection. Other branches have no upstream configured.

## Active agents

No subagent is currently running. The three available review agents (`audit_finance_security`, `audit_hybrid_admin`, `audit_telegram_commerce`) completed; their findings are reflected in V11 Task 06/07/09/10/12 reports and the remaining-task matrix.

## Manifests

- Python: `requirements.txt`, `Dockerfile`, `compose.yaml`.
- Worker: `cloudflare/worker/package.json`, `cloudflare/worker/wrangler.toml`.
- Database: `supabase/migrations/` (22 files at this checkpoint).
