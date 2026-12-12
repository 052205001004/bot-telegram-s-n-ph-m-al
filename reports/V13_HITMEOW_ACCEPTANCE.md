# V13.1 supplier acceptance

| Gate | State | Evidence or dependency |
| --- | --- | --- |
| SUPPLIER_PROFILE_VERIFIED | PARTIAL | Owner-only create, rename, rotate, change URL with replacement key, select adapter and archive. Owner browser save and rotation are pending. |
| SUPPLIER_CONNECTION_VERIFIED | PARTIAL | Local unauthenticated DNS/TLS and HTTP 400 confirmed. Owner-only Worker probe distinguishes HTTP response, rate limit, timeout and connection failure. Authenticated Worker evidence is pending. |
| SUPPLIER_AUTH_VERIFIED | BLOCKED | No authorized GET with the stored profile key has been completed. |
| SUPPLIER_WALLET_VERIFIED | BLOCKED | Need provider evidence tying the active buyer credential to the same account and wallet shown in the bot. |
| SUPPLIER_CATALOG_SYNC_VERIFIED | PARTIAL | Existing CanBoSo mock coverage. Profile-aware product identity, scheduling and live sync are pending. |
| SUPPLIER_STOCK_SYNC_VERIFIED | PARTIAL | Fixture coverage only. No verified provider stock. |
| SUPPLIER_MOCK_FULFILLMENT_VERIFIED | PARTIAL | Prior source-aware mock fulfillment passed with isolated PostgreSQL. Selection and job identity across multiple profiles still need acceptance. |
| SUPPLIER_LIVE_PURCHASE_NOT_TESTED | TRUE | Purchase remains locked. |
| HITMEOW_READ_INTEGRATION_VERIFIED | BLOCKED | Requires authenticated Worker GET, wallet identification and live catalog/stock sync evidence. |

The profile key is encrypted before Supabase receives it. No profile key is returned to the browser. Profiles are inactive during this stage. The legacy adapter still references the existing Cloudflare binding and cannot read it while SUPPLIER_MODE is MOCK. Selecting CanBoSo pins the profile to exactly the documented HTTPS origin. URL edits require a replacement key. A profile key does not take over from the legacy binding until the profile-aware adapter path is integrated and verified.

[CanBoSo Buyer API](https://canboso.com/api/swagger/)

## Profile credential preview

Owner preview now reads the selected encrypted CanBoSo profile, with no fallback to the legacy Cloudflare key. Reads are explicit GETs to the pinned host under MOCK with checkout disabled. Numeric balance and catalog are shown privately. A matching numeric balance alone does not verify wallet identity. Draft import remains gated on a future profile-aware mapping and verified wallet evidence.
