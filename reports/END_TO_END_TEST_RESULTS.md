# End-to-End Test Results — V10

The V9.5 core business journey remains covered by fixture/mock suites, including verified-payment gate, duplicate-event protection, supplier ambiguity/review, exact-order reconciliation, delivery ownership and owner-approved compensation. The earlier V9.7 email-only `upgrade_account` fixture path was based on an incorrect contract interpretation and is disabled; current tests verify it is blocked and legacy queued jobs remain in owner review without supplier calls.

V10 execution status:

- Branding-focused tests: passed after correcting old assertions.
- Docker packaging closure: `test_docker_config` passed after adding `brand.py` to the image allowlist.
- Final `unittest discover -v`: **406/406 passed in 261.413 s**. The prior run exposed a stale XLSX filename assertion; it was corrected before this full pass.
- Python `compileall -q .`: pass.
- `docker compose config --quiet`: pass.
- `git diff --check`: pass.
- No Telegram test-bot payment, supplier live GET, purchase, customer delivery, refund, top-up or live sale was performed.

The detailed mock acceptance and limitations remain in [V9.5 core test report](CORE_BUSINESS_CODE_AUDIT.md) and [V9 core comparison](CORE_RESELLER_COMPARISON.md).
