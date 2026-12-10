# V9 baseline

- Captured: 2026-12-10 (Asia/Bangkok)
- Branch: `main`
- HEAD and `origin/main`: `f9fe1d8356e80ce268dfc3554ef7e8fa38535ee1`
- `git status --short`: only `?? work/`; preserved without edits.
- Existing worktrees: main plus 12 Codex worktrees on feature branches; none removed, reset, or modified during baseline capture.
- Repository: Python 3.11 application with SQLite, Telegram Bot API adapters, CanBoSo supplier integration, Stars, worker/reconciliation modules, reseller HTTP API, Telegram admin and local Web Dashboard.
- Declared dependency: `cryptography>=46,<53` in `requirements.txt`.
- CI directory exists at `.github/workflows/`; exact workflow inventory is included in the source inventory.
- Compose service is a bot container with named SQLite volume; no runtime container was started.
- Existing `.env.example` uses blank credential placeholders and keeps mock/live gates; no `.env`, database, or credentials were read or changed.
- Baseline command: `.venv\Scripts\python.exe -m unittest -q`
- Baseline result: **209 tests passed** in 54.137 seconds.
- Existing GitHub Actions, database files, configuration, dependencies and tests were left unchanged.

No backup branch/tag was created: the baseline was already pushed, the working tree contained only the preserved `work/` directory, and no source edits were made before this capture.
