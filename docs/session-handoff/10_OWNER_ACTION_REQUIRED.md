# Owner actions required

1. Restore the existing least-privilege Cloudflare staging session and share no token in chat. Wrangler currently reports expired authorization.
2. Review `work/swagger-ui-init.js` locally for genuine token material and revoke any live token found. Do not upload the value.
3. Revoke/rotate the HitMeow credential previously disclosed. Configure any replacement only after API identity and wallet linkage are verified, using encrypted Worker secrets.
4. Provide a reviewed secure path for the existing SePay Test Mode API key and matching sandbox HMAC. Do not recreate the key or use Live Mode.
5. Supply/authorize an official Telegram Stars test bot/session and define XTR prices before invoice implementation/acceptance.
6. Decide service intake fields, encryption, retention and customer notice before collecting customer values.
7. Approve VI/EN terms, privacy purposes, data-retention schedule, refund/warranty policy, support/legal identity and age safeguards.
8. Choose cloud backup destination, retention, RPO/RTO and who can restore; no cloud/R2 backup was verified.

These actions do not authorize live sales, transfers, purchases, refunds, invoice dispatch, secret rotation, or checkout enablement. See [full owner action report](../../reports/OWNER_ACTION_REQUIRED.md).
