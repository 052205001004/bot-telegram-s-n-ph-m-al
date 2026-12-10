# V9 code comparison

| BWD surface | Reference findings | BWD decision |
|---|---|---|
| Supplier catalog/purchase | Unlicensed odhasu and TonThong contain CanBoSo clients, neither proves vendor semantics. MIT Nexora defines providers/products/orders/idempotency in D1. | Retain current contract-oriented supplier.py/purchase.py; no unlicensed code or speculative provider framework. |
| Cart/orders | MIT AiogramShopBot/interlumpen separate cart/services; MIT JumpCodeFrog has Go cart/Stars; InDMDev has OrderItem models but Float prices and no tests. | Keep one-product order; defer combined invoice until allocation/refund/partial-failure semantics are designed. |
| Inventory | References show unique-key allocation, but relevant source is unlicensed, untested, or mismatched to Stars. | Independent internal_inventory.py derives a separate HMAC fingerprint key, encrypts items/delivery with AES-GCM, reserves at mock payment and allocates atomically; errors are quarantined and admin retry is audited. |
| Payment recovery | MIT JumpCodeFrog validates Stars ownership/state/amount. BWD already has XTR owner/payload/amount validation and NEEDS_REVIEW. | Retain BWD ledger; add stale SENDING -> NEEDS_REVIEW with no automatic resend. |
| Reseller API | MIT Keyshield offers scopes/expiry/adapters; fastapi_simple_security is single-server SQLite and allows query keys. | Keep BWD hashed-key lifecycle and loopback MOCK boundary; no production use case justifies added dependencies. |
| Admin | References use Flask/Node/Postgres; some lack licenses. | Extend BWD standard-library loopback admin for mock-only inventory. |
| Alternative payments | Kentzu/SePay examples show QR/manual bank transfer, outside validated Stars requirement. | No SePay/VietQR implementation. |

Third-party source copied: none. See [reference matrix](REFERENCE_MATRIX.md) and [license audit](LICENSE_AUDIT.md).
