# BWD business rules from source

These are rules implemented or described by BWD source. No internal business rules were recovered from the reference bot; reference behavior is marked `OBSERVED` only where supported by [EVIDENCE.md](EVIDENCE.md).

## Customer ownership and privacy boundaries

- Customer-facing handlers accept private chats where chat ID matches the sender. Orders, cart items, transactions, tickets, language preference, and restock inbox are scoped to the Telegram owner.
- Order detail, warranty eligibility, ticket detail, and notification actions check owner association before returning or changing records.
- Customer CSV export uses the owner ID in its query. It contains order ID, product ID, quantity, amount, currency and status, not credentials or delivery payloads.
- Admin commands require an allowlisted sender. Reseller listing surfaces metadata and does not print API key material.

## Catalog, product metadata and price

- The supplier catalog parser requires successful VND data with unique supplier product IDs, non-empty names, numeric non-negative prices, and non-negative integer or unknown stock. The optional `productType` is constrained to `account`, `slot`, or `upgrade_account`.
- Supplier product contract does not include description, duration, or warranty policy. Such display fields are optional BWD-local metadata; do not infer them from the supplier response.
- Retail pricing uses shop, kind, BWD category, and SKU rules, with precedence SKU > category > kind > shop. The baseline is 13% markup, at least 5,000 VND profit, rounded up to the next 1,000 VND; the rule can be configured. See [pricing.py](../../pricing.py), [product_categories.py](../../product_categories.py) and [SPEC.md](SPEC.md).
- Cart quantity is 1–99 and a cart has at most 10 distinct products. Quantity zero removes the line. Adding to a cart does not itself reserve inventory or lock price.
- Live checkout verifies a fresh supplier snapshot and checks current quote/stock before invoice creation. Read-only mode refuses checkout. Current live purchase supports standard `account` products; unsupported product types are not automatically purchased.

## Payment and fulfillment

- `/pay` is mock-only and records simulated VND confirmation/delivery locally.
- Stars invoices use XTR and must match the saved owner, payload, amount, currency and approved pre-checkout. Only a validated successful payment creates the durable fulfillment job.
- The fulfillment worker claims a job before contacting supplier, uses the BWD order ID as idempotency key, and persists the supplier order code when returned. Ambiguous outcomes move to review rather than being assumed successful or blindly retried.
- A completed supplier response is accepted only when product type, product ID, quantity, final quantity and per-account user/password values validate. The current adapter expects delivery accounts in that completed purchase response.
- Telegram delivery body is encrypted in BWD storage and removed from the job on successful send. An uncertain send enters `NEEDS_REVIEW`; an operator must make an evidence-backed decision before retry/confirmation.
- CanBoSo reconciliation lookup is exact by a known order code and yields code, status and quantity. It has no credentials/final delivery data. It can record an observation but cannot reconstruct missing delivery details. An ambiguous purchase without a known order code cannot be looked up through this contract, so BWD leaves it for review instead of automatically replaying a potentially completed purchase.
- Refund status prevents a refunded order from being picked for supplier purchase or delivered. Refund requests and uncertain results retain explicit states.

## Warranty, support, notifications

- FAQ is a static localized help message at `/faq`. Support ticket body and each threaded text message are limited to 1–500 characters. Customers can list/read only their own tickets and append messages only while a ticket remains open. Admin can reply only to open tickets; the admin message and its audit record commit atomically. Closed tickets reject further replies.
- Dashboard shows up to 100 recent ticket rows, at most 2 latest messages per ticket and 200 messages total; it indicates how many older messages are omitted. Customer and Telegram admin ticket detail show up to 5 latest messages.
- Warranty tickets require a delivered order belonging to requester. For Stars, delivery must be `SENT` and no refund must exist. A partial unique index allows at most one open warranty ticket per order; a duplicate request returns that open ticket.
- Slot email changes are not implemented because no verified provider API contract for that operation is available.
- Restock notices require opt-in subscription. Increasing stock creates a durable event and per-subscriber inbox entries. Unsubscribe cancels matching pending delivery entries. Proactive Telegram send is opt-in by deployment configuration and defaults off.

## Reseller mock contract

- The local BWD reseller API requires bearer authentication, scopes order queries to the authenticated reseller, supports idempotent order creation, and uses a separate mock-confirm action for simulated payment/delivery.
- Reseller mock confirmation is not CanBoSo checkout and does not represent real payment or real account delivery. See [API_CONTRACT.md](API_CONTRACT.md) and [reseller-openapi.yaml](../reseller-openapi.yaml).

Reference-side policies for markup, stock reservation, payment, refunds, warranty eligibility, reseller access, and duplicate notifications remain `UNKNOWN`.
