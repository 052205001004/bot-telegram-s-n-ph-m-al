# Security Audit — V10 checkpoint

Scope: source changes in this checkpoint and account/deployment readiness. No credentials were read from local configuration or printed.

## Findings and controls

- **Supplier API key exposed in conversation:** treat as compromised. It was not copied into source, `.env`, command arguments, logs or requests. Owner must revoke it and create a new restricted key before any live read.
- **Telegram bot credential absent:** no `getMe`, BotFather change, or live message was attempted.
- **Live purchase control:** `BWD_ENABLE_LIVE_PURCHASE` remains off in sample/Compose defaults; no production config was changed.
- **Dashboard logo route:** route is behind existing Basic Auth; response is `image/png`, CSP permits same-origin images only. Test covers unauthenticated 401 and authenticated PNG response.
- **Container module closure:** `brand.py` is included in Dockerfile and `.dockerignore` so bot imports continue to work.
- **Secret scanning:** a redacted pattern scan checked 179 tracked/unignored current files and `git log --all` history for common Telegram/GitHub/AWS/supplier-key shapes and private-key headers; zero matches. This is a pattern scan, not a substitute for a dedicated scanner. `gitleaks`/`detect-secrets` were unavailable in PATH.
- **Terms/privacy/customer data:** owner-authored sales terms, retention policy and cloud data-processing choices are not supplied; public launch remains blocked.

No secret values are included in this report. Preserve admin allowlists, encryption keys, webhook-secret verification, CSRF, purchase idempotency, customer-scoped records and existing logs redaction.
