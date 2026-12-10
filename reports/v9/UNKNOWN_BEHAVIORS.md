# V9 unknown behaviors and evidence limits

Only normal user-visible behavior is included from the reference bot. Full source evidence is in docs/reverse-engineering/EVIDENCE.md and the user-provided Telegram screenshots; no purchase, wallet top-up, API link, warranty request or account state was altered.

| Behavior | Evidence | Status |
|---|---|---|
| Product category browsing | Screenshot and TG-03/TG-11 show named groups and product price/stock labels. | Observed surface; product refresh behavior and all categories remain unverified. |
| Product detail/quantity | TG-04 shows description, price, stock and quantity prompt, but observation stopped before quantity entry. | Partial; validation, checkout and payment behavior UNKNOWN. |
| Purchase history | TG-05 shows order selection, Excel export control and 11-order hint. | Export format, authorization rules and actual file content UNKNOWN. |
| Wallet | Screenshot and TG-08/TG-13 show balance line and Nạp/Cập nhật controls. | Whether wallet is stored value, a provider balance view, or a top-up workflow is UNKNOWN; no controls were activated. |
| API link | User screenshot shows Swagger link and descriptions for product listing/purchase. | Key lifecycle, API auth, request/response semantics and error behavior UNKNOWN. No displayed API key copied into reports. |
| Warranty | TG-06/TG-07 show Báo lỗi, đổi slot email and warranty history controls. | Eligibility, fulfillment, provider action and resolution SLA UNKNOWN. |
| Support/admin contact | TG-06/TG-12 show support instructions/contact. | Response time, ticket ownership and backend workflow UNKNOWN. |
| Language | TG-09 shows VI/EN options. | Persistence and translation completeness UNKNOWN. |
| Restock alerts | Screenshot shows a stock update message and buy button. | Subscription, dedupe, frequency and opt-out behavior UNKNOWN. |
| Other bot backend and operations | Not exposed by permitted UI evidence. | Private database, API, inventory, supplier and admin behavior are UNKNOWN and were not accessed. |

Bot API and payment claims are verified separately against [official Telegram Bot API](https://core.telegram.org/bots/api) and [Stars payment documentation](https://core.telegram.org/bots/payments-stars); these do not reveal the reference bot's backend.
