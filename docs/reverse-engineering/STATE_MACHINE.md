# State and transition map

States below are BWD database/application states taken from source. They are not recovered states of the reference bot. User-facing labels may be localized and do not always match the stored value exactly.

## Customer navigation and checkout

```text
START
  └─ /start → customer registered → MAIN_MENU
MAIN_MENU
  ├─ /catalog, /search, /category → CATALOG
  ├─ /product or product callback → PRODUCT
  ├─ /cart_set or add callback → CART
  ├─ /buy or confirm callback → CHECKOUT (if mode permits)
  ├─ /orders, /order, /orders_export → HISTORY
  ├─ /faq → static localized help
  ├─ /support, /warranty → OPEN_TICKET
  │    ├─ /ticket → owned thread view
  │    ├─ /ticket_reply → append customer message while OPEN
  │    ├─ admin reply → append admin message + audit atomically
  │    └─ admin close → CLOSED_TICKET (further replies rejected)
  ├─ /language → LANGUAGE_SELECTION
  └─ /subscribe, /notifications → RESTOCK_FLOW
```

The reference screenshots establish some screens and labels only. They do not establish the transitions above; those are BWD command routes.

## Mock order

```text
No order (MOCK)
  └─ /buy or /confirm_cart → pending mock order
       └─ /pay → mock payment recorded → demo delivery stored
```

`/pay` is a simulated local operation. It does not call a payment provider or the supplier. Replayed local updates are handled by the BWD order/payment logic.

In Stars modes, `/buy`, `/confirm_cart`, and inline buy callbacks create an XTR invoice for an eligible product. Order history is selected for the active mode; `/order` and `/orders_export` expose mode-aware details and export. These are BWD routes, not inferred reference behavior.

## Telegram Stars and supplier fulfillment

```text
Invoice created
  └─ validated pre-checkout → invoice approved
       └─ validated successful payment → stars job QUEUED
            └─ supplier job WAITING_PAYMENT
                 └─ worker claims → PURCHASING
                      ├─ validated completed purchase with delivery accounts
                      │    └─ supplier job READY; Stars job READY (encrypted body)
                      │         └─ Telegram send succeeds → SENDING → SENT
                      │         └─ send uncertain/fails → NEEDS_REVIEW
                      └─ missing/ambiguous/invalid purchase result → NEEDS_REVIEW
```

Source state sets:

- `supplier_jobs`: `WAITING_PAYMENT`, `PURCHASING`, `READY`, `NEEDS_REVIEW` ([fulfillment.py](../../fulfillment.py)).
- `stars_jobs`: `QUEUED`, `READY`, `SENDING`, `SENT`, `NEEDS_REVIEW` ([stars.py](../../stars.py)).
- Refund records: `REQUESTING`, `REFUNDED`, `NEEDS_REVIEW` ([stars.py](../../stars.py)).

Repeated successful payment updates are correlated by the invoice and charge identifiers in BWD state. A worker claims work in a DB transaction before the external call. A timeout or unclear result goes to review; it is not treated as a safe automatic retry. Delivery retry/confirmation decisions are constrained by `review_delivery.py` and the dashboard, with operator evidence recorded. These local safeguards have mock/test evidence; they do not prove live supplier/Telegram behavior.

Supplier order reconciliation requires an already-known supplier order code and an exact single match with matching quantity. It records observed code/status/quantity, but the lookup contract has no delivery accounts. Therefore reconciliation alone cannot advance delivery content to `READY`.

## Restock notification lifecycle

```text
No subscription ── /subscribe ──> subscribed
   subscribed + stock increase ──> per-owner inbox event (PENDING)
   PENDING ── worker claim ──> SENDING ── success ──> SENT
                                  └── uncertain result ──> NEEDS_REVIEW
   PENDING ── /unsubscribe ──> CANCELED (for pending matching notices)
   inbox event ── /notification_read ──> read timestamp saved
```

The source-level trigger records stock increase events and creates one inbox row per subscriber. Proactive Telegram delivery is controlled by configuration and disabled by default. Reference notification subscription behavior is unknown.

## Tickets and language

- `/faq` returns a static localized help message. Support creates an owner-linked `OPEN` ticket; the initial body is stored on the ticket. Customer and admin replies are separate text messages (1–500 characters) in the thread. Customers can reply only to their own open tickets; admin can reply only while open. Admin message and `reply_ticket` audit insert commit in one DB transaction. Closing changes the ticket to `CLOSED`, optionally with a resolution, and later replies are rejected. Customer ticket reads are owner-scoped.
- `/ticket` and `/admin_ticket` display up to the five latest thread messages and indicate that older messages are omitted. Dashboard lists up to 100 recent tickets, renders at most 2 latest messages per ticket and no more than 200 messages total; it reports the count of older messages.
- Warranty ticket creation additionally requires an owned delivered order. An open warranty ticket is unique per order. A Stars order must be `SENT` and not refunded.
- Language is a per-owner `vi` or `en` preference. `/language` presents choices; a selected choice is stored and controls localized paths. Translation completeness is not guaranteed.
