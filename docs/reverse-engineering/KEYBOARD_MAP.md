# Keyboard and callback map

Labels under **Reference observation** come only from `EVIDENCE.md` and user-supplied screenshots. BWD keyboard definitions below are source-derived and are not evidence of the reference bot's internal callback protocol.

## Reference observation

| Surface | Observed controls | Evidence |
|---|---|---|
| Main reply keyboard | `Sản phẩm`, `Hỗ trợ`, `Ví`, `API`, `Bảo hành` | `IMG-01` |
| `/start` message menu | Mua hàng, Hồ sơ, Lịch sử mua, Ví, Liên kết API, Hỗ trợ, Bảo hành, Ngôn ngữ | `TG-02` |
| Catalog | Service/category choices, product buttons showing name/price/stock, refresh button | `TG-03` |
| Product | Price, stock, description, quantity prompt | `TG-04`; survey ended before quantity entry |
| Order history | Per-order selector and Excel download button | `TG-05`; neither was activated |
| Wallet | Deposit and balance-refresh buttons | `TG-08`, `TG-13`; menu viewed, neither control activated; balance value not recorded |
| Warranty | Report issue, slot email change and history choices | `TG-07`; no request submitted |
| Language | `Tiếng Việt`, `English` | `TG-09`; no choice made |
| Restock message | `Mua ngay` button | `TG-01`, `IMG-02` |

The evidence does not establish callback data, exact subsequent screens, or what a click would do.

## BWD reply keyboard

`main_keyboard()` in [bot_locale.py](../../bot_locale.py) creates a resized reply keyboard. In Vietnamese / English, the command mapping is:

| Row | Vietnamese label → command | English label → command |
|---|---|---|
| 1 | Danh mục → `/catalog`; Đơn của tôi → `/orders` | Catalog → `/catalog`; My orders → `/orders` |
| 2 | Hỗ trợ → `/support`; Bảo hành → `/warranty` | Support → `/support`; Warranty → `/warranty` |
| 3 | Tài khoản → `/account`; Ví → `/wallet` | Account → `/account`; Wallet → `/wallet` |
| 4 | Giỏ hàng → `/cart`; API → `/api` | Cart → `/cart`; API → `/api` |
| 5 | Ngôn ngữ → `/language` | Language → `/language` |

When restock is enabled, `Thông báo` / `Notifications` is added to row 5 and maps to `/notifications`. `Menu chính` / `Main menu` maps to `/start` in the language-choice keyboard.

## BWD inline keyboards

| Screen | Buttons and effect | Callback payload |
|---|---|---|
| Catalog page | One product button per displayed row; opens product screen | `shop:product:<id>` |
| Product | Decrease/increase selected quantity where allowed | `shop:quantity:<id>:<quantity>` |
| Product | Add selected quantity to persistent cart | `shop:add:<id>:<quantity>` |
| Product | Buy current cart quantity / create checkout | `shop:buy:<id>` |
| Cart | Increase/decrease one cart line | `shop:cartqty:<id>:up` / `shop:cartqty:<id>:down` |
| Cart | Remove one cart line | `shop:cartremove:<id>` |
| Cart | Buy one cart line at its current quantity | `shop:cartbuy:<id>` |
| Restock notice | Open purchase flow for the restocked product | `restock_buy:<id>` |

The product screen suppresses purchase controls when the catalog is read-only, product checkout is unsupported, or stock is unknown/zero. The cart screen provides controls for each line; unavailable products can still be removed, while purchase controls are shown only when the product and quantity are currently eligible. In the current live purchase implementation, only eligible standard account products are automatically purchasable. UI callback handling is private-chat scoped; repeated buy taps on the same owner/message/product use a persisted checkout claim. See [telegram_ui.py](../../telegram_ui.py), [restock.py].
