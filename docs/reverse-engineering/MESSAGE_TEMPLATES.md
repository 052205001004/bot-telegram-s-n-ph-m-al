# Message templates and rendered fields

This document describes observable reference message fields and BWD templates. It does not reproduce private order content, customer data, or credentials. BWD strings and labels are source-derived and can change independently of the reference bot.

## Reference messages

| Template | Observed fields/actions | Evidence and limits |
|---|---|---|
| Restock notice | Product name, amount added, current stock, price, timestamp and `Mua ngay` | `TG-01`, `IMG-02`; no subscription or purchase was triggered. |
| Product detail | Product price, stock, description and prompt to enter quantity | `TG-04`; no quantity was entered. |
| Order history | Selectable orders and Excel download action | `TG-05`; no order was opened and no export was downloaded. |
| Wallet screen | Balance row and deposit / refresh buttons | `TG-08`, `TG-13`; screen structure only; no balance value retained and no control activated. |
| API help | Published API key message, Swagger link, product-list and purchase endpoint descriptions, and wallet-funding note | `IMG-03`; credential value intentionally omitted. Screenshot describes `/api/v2/telegram-buyer/products` and `/api/v2/telegram-buyer/purchase`. It is not a full schema capture. |

## BWD customer templates

| Template | Fields rendered by source | Source |
|---|---|---|
| Catalog row | Product name, estimated retail price, stock or `unknown`; page and search/category context | [supplier.py](../../supplier.py), [shop.py](../../shop.py), [catalog_ui.py](../../catalog_ui.py) |
| Product screen | Product ID/name, estimated price, stock, selected quantity and estimated total; optional BWD description/duration/warranty metadata | [telegram_ui.py](../../telegram_ui.py), [cart.py](../../cart.py) |
| Cart row | Product ID/name, quantity, estimated line amount; unavailable marker if item left catalog | [cart.py](../../cart.py) |
| Mock checkout | Order total in VND and instruction to confirm simulated payment with `/pay <order_id>` | [shop.py](../../shop.py) |
| Stars invoice | Localized title/description, XTR amount, order payload handled by Telegram invoice API | [bot_locale.py](../../bot_locale.py), [stars.py](../../stars.py) |
| Order history/detail | Order ID, product ID, quantity, amount/currency, and local status label | [order_export.py](../../order_export.py), [shop.py](../../shop.py) |
| CSV export | `Order ID`/`Mã đơn`, product ID, quantity, amount, currency, status; UTF-8 with BOM | [order_export.py](../../order_export.py) |
| FAQ | Localized static instructions for catalog, orders, mock/Stars payment, warranty, support replies and CSV export | [care.py](../../care.py), [test_care.py](../../test_care.py) |
| Customer ticket thread | Initial ticket body, status, optional resolution, up to five latest messages with sender/time; older messages are summarized as omitted | [care.py](../../care.py), [test_care.py](../../test_care.py) |
| Admin ticket thread | Ticket body/status/resolution and up to five latest messages; open ticket can be replied to via `/admin_reply` | [telegram_admin.py](../../telegram_admin.py), [test_telegram_admin.py](../../test_telegram_admin.py) |
| Dashboard ticket thread | Latest 100 ticket rows; up to two latest messages per ticket, 200 total, with count of older messages | [admin_web.py](../../admin_web.py), [care.py](../../care.py), [test_admin_web.py](../../test_admin_web.py) |
| Restock inbox item | Product, added quantity, current stock, retail amount and timestamp; read state/action varies by inbox view | [restock.py](../../restock.py) |

Customer replies use `/ticket_reply <id> <message>` and are accepted only for an owned open ticket. Text messages are limited to 1–500 characters. Admin replies use `/admin_reply` or the Dashboard form; the message row and `reply_ticket` audit record are written in one transaction.

## Contract limits on product text and delivery

The CanBoSo product parser in [supplier.py](../../supplier.py) accepts `productId`, `name`, `price.amount`, `price.currency`, `availability.available`, and optional `productType`. **Description, duration and warranty policy are absent from that parsed supplier schema.** BWD's corresponding text fields are optional, locally maintained product metadata; an empty field is omitted from the product message. Their presence must not be attributed to the live catalog unless a separate supported source supplies them.

CanBoSo order lookup in [purchase.py](../../purchase.py) returns only the exact order code, status and quantity in its `OrderObservation`. The reconciliation response does not contain delivery credentials or final quantity. BWD records this observation for review and does not infer or reconstruct delivery content from it. Credentials are accepted only from a validated completed purchase response and the local delivery path stores queued content encrypted.

Reference message wording, full CSV/Excel columns, and downstream responses after unobserved actions remain `UNKNOWN`. See [EVIDENCE.md](EVIDENCE.md) and [UNKNOWN_BEHAVIORS.md](UNKNOWN_BEHAVIORS.md).
