# Skills, plugins, and MCP tools

Availability checked from this Codex host on 2026-12-12. Skill source paths are local to Bao's Windows profile; do not reinstall unless the new host lacks them.

## Pstack Codex plugin

- Plugin package: `pstack-codex`, version `0.1.0`, repository `https://github.com/solimancifuentes/pstack-codex`, installed at `C:\Users\Bao\.codex\plugins\cache\pstack-codex\pstack-codex\0.1.0`.
- Plugin lists 54 skills and 23 playbooks. Verified skill files include `skills/poteto-mode/SKILL.md`, `skills/swarm/SKILL.md`, `skills/architect/SKILL.md`, `skills/blast-radius/SKILL.md`, `skills/interrogate/SKILL.md`, `skills/reflect/SKILL.md`, `skills/correct/SKILL.md`, and `skills/setup-pstack/SKILL.md`.
- Codex-exposed aliases include `pstack-codex:setup-pstack` and `pstack-codex:unslop`. Other installed package skill files are available via the plugin path. Autonomous/overnight/orchestrate are playbooks/routing behavior, not confirmed standalone Codex skill aliases here.

## Curated skills available in this session

Root: `C:\Users\Bao\.codex\skills\`.

- `telegram-bot-development/SKILL.md`
- `telegram-bot-ui/SKILL.md`
- `telegram-dev/SKILL.md`
- `telegram-explorer/SKILL.md`
- `sepay/SKILL.md` (version 1.0.4; references under `sepay/references/`)
- `supabase/SKILL.md`
- `cloudflare-deploy/SKILL.md`, `cloudflare/SKILL.md`, `wrangler/SKILL.md`, `workers-development/SKILL.md`
- `playwright/SKILL.md`
- `security-best-practices/SKILL.md`, `security-threat-model/SKILL.md`
- `pstack-workflow/SKILL.md`, `codex-reverse-engineering/SKILL.md`, `reverse-engineer-anything/SKILL.md`

## Connected tools

- Supabase MCP: `supabase-lhb-staging`, currently connected to `oniqwumjmixxfqxfkylj`; capabilities include SQL/migration and other project operations, so respect operation scope.
- SePay MCP: connected, SuperAdmin role; read permissions granted, resend permission not granted. No payment/webhook write was used.
- GitHub MCP/plugin: not installed in the available plugin list. GitHub CLI `gh` is installed/authenticated and worked for status/CI/PR reads and Git push.
- Cloudflare MCP control-plane tool: none appeared in the available tool list. Cloudflare Deploy/Wrangler skills exist, but Wrangler auth is expired.
- Playwright skill exists; there is no separate Telegram Bot Tester connector confirmed in the available tools.

Use each skill's current `SKILL.md` before its workflow. The Codex host may expose only a subset of Pstack's package-level aliases; don't claim standalone aliases are active unless they appear in the new session's skill catalog.
