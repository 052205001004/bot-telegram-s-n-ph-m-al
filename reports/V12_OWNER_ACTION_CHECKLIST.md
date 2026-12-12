# V12.4 owner actions

- Before provider reads, obtain independent evidence from HitMeow that the active Buyer API key maps to the intended agent wallet. Keep the key in the existing encrypted secret.
- For authenticated staging acceptance, renew the existing Telegram owner session only if expired. Use unpublished fixture data.
- Choose an approved encrypted backup destination and custody for the recovery key. Approve seven daily and four weekly copies before any staging export.
- Review the policy draft and supply the seller identity, product distribution rights, and actual warranty, refund, delivery and retention terms. Publication requires owner approval.

## Owner approval and blocker resolution

| Classification | Item and evidence |
| --- | --- |
| ALREADY_CONFIGURED | HitMeow and SePay encrypted bindings, 13% default markup, 200,000 VND low-balance threshold, existing Stars mock implementation, and checkout lock. |
| CODEX_CAN_RESOLVE | Credential-free GETs from the workstation resolved DNS, passed TLS validation and returned HTTP 400 from both CanBoSo paths in under 0.4 seconds. Historical Worker request did not produce an HTTP response. Worker egress and any provider-side policy remain unverified. Worker uses x-buyer-key only. The legacy supplier.py uses the documented query transport. The Worker now preserves safe upstream status, avoids retry on HTTP auth rejection, honors 429 cooldown across both reads, and checks same-origin before supplier sync. Continue Admin finance, warranty and customer workflows independently. |
| OWNER_ACTION_REQUIRED | If the bot’s API screen cannot identify the wallet linkage, open @Premikey_bot → Liên kết API and Ví, then ask HitMeow Support to confirm whether the Buyer API balance is the same wallet shown there and whether requests from Cloudflare Workers to canboso.com are permitted. Request confirmation without sharing the key or granting permissions. No key rotation or HMAC re-entry is indicated by current evidence. |
| DEFER_TO_WEBSITE | Customer website V5.0 integration. |
| FINAL_APPROVAL_REQUIRED | Real commerce and policy publication. Staging approval applies to MOCK fixtures. |
