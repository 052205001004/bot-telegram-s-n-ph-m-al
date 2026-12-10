# Owner Actions Required — V10

1. Revoke the HitMeow reseller key posted in chat and generate a replacement. Do not send the replacement in chat; enter it directly into the owner-controlled secret store only after the contract/base URL is verified.
2. Provide/configure a Telegram bot token through a secure local environment or approved secret manager. Confirm the bot name/username availability and numeric owner Telegram ID through an authenticated method.
3. Review and author the actual VI/EN Terms, privacy/retention notice, warranty policy and authorized product-resale scope before accepting customers.
4. Decide whether to create a Supabase organization/project and accept its terms. Free projects can pause and do not include automatic backups; no organization/project was created in this run.
5. Approve a concrete cloud architecture and its provider terms/permissions before creating external resources. Current Worker/serverless choices do not directly run the existing Python long-polling/SQLite/threaded source.
6. Keep live purchase, live Stars billing, top-ups, refunds and public launch off until separate explicit approval and sandbox verification.

No action above is required to continue local source QA and mock development.

## OCB / SePay checkout — before any enablement

- OCB API connection and the owner-provided VA appeared active in the SePay dashboard during a read-only check. No incoming transaction had been received and no OCB webhook was configured.
- Confirm the SePay payment-code template/prefix and any OCB/VA fees or overage terms in the owner-controlled dashboard. Public pricing currently lists 50 Free transactions/month and allows paid overage; zero-cost operation is not established.
- Select and approve an independent non-Telegram storefront plus public HTTPS/runtime/database/queue architecture before a webhook exists. Keep Telegram digital goods on Stars.
- Do not send replacement API keys, webhook secrets, full bank details, or transaction data in chat. Do not enable checkout until local QR generation, sandbox, durable webhook, reconciliation, and mock supplier fulfillment gates pass.
- Current SePay module is mock/sandbox-only, unconnected, and disabled by default. See `reports/SEPAY_INTEGRATION_REPORT.md`.
