# Security and secret status

No credential values are included here. Never copy a value from chat history, screenshots, logs, tool output, or `work/` into Git or a report.

| Secret/config name | Handoff status | Safe next step |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Owner previously entered a replacement into the encrypted staging Worker store; current validity is **not verified** because Wrangler access expired and Telegram has a no-response report. Old revoked value must never be reused. | After owner restores the authorized Cloudflare session, verify the current bot/worker without printing the value. |
| `TELEGRAM_WEBHOOK_SECRET` | Historically entered as encrypted Worker secret; current match and active-version state **unknown**. | Verify webhook/active Worker using sanitized outputs; never disable auth. |
| `TELEGRAM_ADMIN_IDS`, `TELEGRAM_OWNER_CHAT_ID` | Previously owner-configured encrypted staging variables; current deployment/version state **not verified**. | Check names/presence only through authorized control plane. |
| `SUPABASE_SERVICE_ROLE_KEY` / replacement server secret | Worker server-side configuration was previously owner-authorized; current runtime binding is **not verified**. Never expose to browser. | Do not rotate or print without a specific security reason; confirm presence after Worker access returns. |
| `SEPAY_TEST_API_TOKEN` | No reviewed server-only adapter/secret field exists in source; existing Test Mode key remains masked and was not read. | Do not create another key. Build a reviewed encrypted secret route/client before entry. |
| `SEPAY_WEBHOOK_SECRET` | Historical Worker secret exists per report, but match to current SePay Test Mode HMAC is unverified. | Keep `PAYMENT_MODE=MOCK`; confirm provider/Worker match via safe test after adapter and auth are ready. |
| HitMeow/CanBoSo key | A key was disclosed in earlier chat and is considered compromised; never use it. | Owner should revoke/rotate at supplier, then only add a verified key to encrypted server storage after supplier identity/contract is confirmed. |
| `INTERNAL_INVENTORY_KEY` | Optional local environment variable listed in `.env.example`; current configured value is not inspected. | Never commit value; local inventory remains mock-only. |

Potential secret-shaped artifact flagged by prior report: `work/swagger-ui-init.js`. Preserve `work/`; owner should review it locally and revoke any genuine leaked token without disclosing it. Do not print or copy its contents.

Other screenshot/account material and passwords are not to be transcribed. Checkout stays disabled and supplier purchase stays locked.
