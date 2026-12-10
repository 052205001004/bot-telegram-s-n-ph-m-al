# Command and action reference

This is a source-derived BWD command map, not a claim that the reference bot accepts these exact commands. Customer entry points are handled in private chats. Menu labels can map to their associated command through `command_args` in [bot_locale.py](../../bot_locale.py). Commands requiring a mode or data condition are identified below.

## Customer commands

| Command | Behavior in BWD source | Availability / notes |
|---|---|---|
| `/start` | Register the customer and show the main reply keyboard. | Private chat. |
| `/catalog [page]` | Browse catalog pages. | Defaults to page 1; supplier and local catalog sources are selected by mode/configuration. |
| `/categories` | List supported supplier product types and BWD groups. | Supplier types are `account`, `slot`, and `upgrade_account`; operator-created groups use `bwd-<id>`. |
| `/category <kind-or-bwd-id> [page]` | Browse one supplier type or BWD group. | A BWD group page can also filter by product name or SKU. |
| `/search <name>` | Filter catalog by product name. | Case-insensitive matching in source. |
| `/product <product_id>` | Show product details and, when available, an inline quantity/add/buy keyboard. | Optional description, duration and warranty text can come from BWD product metadata. |
| `/buy <product_id> <quantity>` | Create a checkout using the active mode: mock VND order or Stars invoice. | `LIVE_READ_ONLY` blocks purchase. Current CanBoSo live purchase flow is for supported `account` products. |
| `/cart_set <product_id> <quantity>` | Set cart quantity; `0` removes the item. | Cart is scoped by customer and catalog namespace; maximum 10 distinct items, quantity 1–99. |
| `/cart` | List the customer's cart and per-item estimate; where applicable, show per-item quantity, remove, and buy buttons. | No price lock is implied merely by viewing the cart. |
| `/confirm_cart <product_id>` | Create checkout for that cart item's current quantity. | In read-only mode, blocked. In Stars modes, sends an invoice; mock mode creates a simulated VND order. |
| `/pay <order_id>` | Confirm a mock payment and simulated fulfillment. | Mock path only; not a live payment command. |
| `/orders [page]` | List the customer's order/payment history for the active mode. | Owner-scoped and paginated. |
| `/order <order_id>` | Show an owner-scoped order summary. | Returns not-found for another customer's order. |
| `/orders_export [csv|xlsx] [from=…] [to=…] [status=…] [product=…]` | Send the customer's filtered CSV or XLSX order history. | Owner-scoped; at least 1 and at most 10,000 exported rows. Not available in read-only mode. |
| `/account` | Show join time, created order count and paid amounts. | Customer-scoped. |
| `/wallet`, `/transactions` | Show BWD payment history and explanatory mode-specific note. | Does not expose a BWD-held deposit balance. |
| `/api`, `/api_register <name>`, `/api_key`, `/api_key_rotate`, `/api_key_revoke` | Show docs; apply for reseller profile; create, rotate, or revoke own profile key after admin approval. New keys show once and replies use protected content. | Loopback MOCK API only; OpenAPI at [reseller-openapi.yaml](../reseller-openapi.yaml). Legacy operator-issued keys remain supported. |
| `/faq` | Show localized static answers about shopping, order lookup, mock/Stars payment, warranty, support and CSV export. | This is BWD help content, not observed reference behavior. |
| `/support <description>` | Open a support ticket. | Description length 1–500 characters. `/support` alone shows instructions. |
| `/tickets` | List up to 10 recent tickets owned by the customer. | Support and warranty tickets. |
| `/ticket <ticket_id>` | Show one owned ticket, initial body, status, optional resolution and up to five latest thread messages. | Owner-scoped; indicates when older thread messages were omitted. |
| `/ticket_reply <ticket_id> <message>` | Append a customer message to an owned ticket. | Ticket must be `OPEN`; message is 1–500 characters. Closed tickets reject replies. |
| `/warranty <order_id> <description>` | Open a warranty ticket for an eligible delivered order. | Order must belong to requester; Stars order must be `SENT` and not refunded. One open warranty ticket per order. |
| `/warranty_history [page]` | List owned warranty cases and current status/explicit eligibility. | Owner-scoped; expiry remains UNKNOWN until an admin records a policy source. Email/slot change remains manual because no verified provider API contract is available. |
| `/language` | Show language choices. | `/language vi`, `/language en`, or the localized choice labels select and persist language per customer. |
| `/subscribe <product_id>` | Opt into restock notifications for a catalog product. | Requires product to exist in local products table. |
| `/unsubscribe <product_id>` | Remove the customer's restock subscription. | Owner-scoped. |
| `/notifications` | List restock inbox entries. | In the configured restock component. |
| `/notification_read <event_id>` | Mark an owned inbox event as read. | Owner-scoped. |

## Administrator commands

All commands below require the sender ID to be in the configured admin allowlist. They are source-defined in [telegram_admin.py](../../telegram_admin.py); the list response is `/admin`.

| Command | Behavior |
|---|---|
| `/admin_tickets`, `/admin_warranties` | List recent tickets or open warranty queue. |
| `/admin_ticket <ticket_id>` | Show ticket details and up to five latest thread messages. |
| `/admin_reply <ticket_id> <message>` | Append a reply to an open ticket. | Allowlisted admin only; 1–500 characters; ticket message and `reply_ticket` audit row are written atomically. |
| `/admin_close <ticket_id> [reply]` | Close a ticket and optionally save a customer-facing reply (up to 500 characters). |
| `/admin_orders [page]`, `/admin_order <order_id>` | Browse order summaries or inspect one order. |
| `/admin_products` | List mock products; live supplier catalog is reported as synchronized from supplier. |
| `/admin_stock <product_id> <stock>` | Set mock stock, bounded from 0 to 1,000,000. Not offered outside mock mode. |
| `/admin_markup <shop\|kind\|category\|sku> <target> <basis_points>` | Save a pricing rule. | Specificity order is SKU, category, supplier kind, then shop. |
| `/admin_customers [page]`, `/admin_customer <telegram_id>` | Browse customer summaries or inspect one customer. |
| `/admin_resellers [page]` | Browse reseller key metadata without displaying key material. |
| `/admin_reseller_pending`, `/admin_reseller_approve <owner>`, `/admin_reseller_suspend <owner>` | Review pending applications, approve, or suspend an owner profile and its active API keys. |
| `/admin_warranty_state <ticket> <state> <reason>`, `/admin_warranty_assign <ticket> <admin> <reason>`, `/admin_warranty_expiry <ticket> <ISO8601|unknown> <reason>` | Maintain manual warranty case state, owner assignment, and policy-backed eligibility/expiry. Supplier action is not inferred. |
| `/admin_subscribers [page]` | Browse restock subscribers. |
| `/admin_unsubscribe <telegram_id> <mock\|canboso> <product_id>` | Remove a customer's subscription for a source. |

## Inline callback actions

`telegram_ui.py` emits `shop:product:<id>`, `shop:quantity:<id>:<qty>`, `shop:add:<id>:<qty>`, and `shop:buy:<id>` from product screens. Cart screens also emit `shop:cartqty:<id>:up|down`, `shop:cartremove:<id>`, and `shop:cartbuy:<id>`. The restock callback is `restock_buy:<product_id>`. These callback payloads are BWD implementation details. Handlers check private-chat ownership and answer callback queries; checkout callbacks include a persisted claim keyed by owner, message and product to avoid duplicate order creation from repeated taps.

See [KEYBOARD_MAP.md](KEYBOARD_MAP.md) for the labels and layout and [STATE_MACHINE.md](STATE_MACHINE.md) for order states. Reference commands beyond the visible `/start` and menu actions were not recovered; see [UNKNOWN_BEHAVIORS.md](UNKNOWN_BEHAVIORS.md).

## Dashboard ticket threads

The Dashboard overview includes the latest 100 ticket rows. It displays up to the two newest thread messages per ticket and at most 200 messages total, with a count of older messages. Admin replies are text-only, 1–500 characters, and accepted only for open tickets. The thread insert and audit record share one transaction. See [admin_web.py](../../admin_web.py), [care.py](../../care.py).
