# V9 reference matrix

Research was static/read-only; clones are outside the BWD checkout at C:\bot telegram bán al-reference-sources\. Commit SHAs are shallow-clone HEADs from 2026-12-10. Source details, paths and update metadata are in [commerce research](REFERENCE_COMMERCE.md) and [payment/reseller research](REFERENCE_PAYMENTS_RESELLER.md).

| Repository | Commit | License | Useful evidence and disposition |
|---|---|---|---|
| [odhasu/tgbot](https://github.com/odhasu/tgbot) | 9d92b271abb8eb3b27076a6b095b4aa7d6e7fc7e | None; no reuse | CanBoSo client/parser and mocked tests; endpoint contract remains unverified. |
| [TonThong/BotTelegram](https://github.com/TonThong/BotTelegram) | d4d00bf8600432cc190502b50623f9d58763482f | None; no reuse | Local catalog and multiple payment models; not a Stars-compatible code source. |
| [paliparsa/nexora-telegram-commerce-bot](https://github.com/paliparsa/nexora-telegram-commerce-bot) | e850dcb948365dda1a9bafb6a53320504bf4c1bf | MIT | Provider/product/order mapping and idempotency schema; Cloudflare D1-specific, no port. |
| [ilyarolf/AiogramShopBot](https://github.com/ilyarolf/AiogramShopBot) | f886de2519c71bd6eae008b61c3c43d9822591aa | MIT | Service/repository split and tests; BWD's synchronous SQLite boundaries differ. |
| [interlumpen/Telegram-shop](https://github.com/interlumpen/Telegram-shop) | 3b354f924edfdea547d2f4e1c6234a391024130f | MIT | Transactions, recovery, inventory and exports; PostgreSQL/Redis/Alembic migration is unsupported by scale evidence. |
| [KHackerk/telegram-shop-bot](https://github.com/KHackerk/telegram-shop-bot) | e1592b8b7630f3d886fe412a1171cc68a7ac4267 | None; no reuse | Flask/admin workflow only; wallet top-ups not adopted. |
| [JumpCodeFrog/telegram-shop-bot](https://github.com/JumpCodeFrog/telegram-shop-bot) | b08608706f330d8f732d92959eb014f58009e9ce | MIT | Stars validation/cart/recovery comparisons; Go implementation not ported. |
| [kentzu213/telegram-shop-bot](https://github.com/kentzu213/telegram-shop-bot) | bd2a5315a5b0abba830833465d8da1aa4944168e | MIT | Node order/inventory/VietQR flows; no verified BWD use case for bank QR. |
| [indmdevbots/Telegram-shop](https://github.com/indmdevbots/Telegram-shop) | d32e90653da8f5808bfc8f4ac0bc1605849140e8 | MIT | ProductKey/OrderItem source and handlers; no tests, Float/README ledger mismatch; no port. |
| [Tesulm/Telegram-Bot-Shop](https://github.com/Tesulm/Telegram-Bot-Shop) | ed003ab0ea9bcf28ea6b7e84228a0021e71ad84b | None; no reuse | README plus opaque RAR only; implementation claims unverified. |
| [Arena-Lab/Automated-key-Bot](https://github.com/Arena-Lab/Automated-key-Bot) | 661e02a3866f6086209b6e1a07af9a639ecb752f | None; no reuse | Inventory/reseller flow with Gmail/UPI assumptions; not applicable. |
| [Athroniaeth/keyshield](https://github.com/Athroniaeth/keyshield) | 2143acd59a371f0f8363dbd8c41bc2ce3e811483 | MIT | Scopes/expiry/hash design; not needed for mock-only BWD API and adds dependencies. |
| [mrtolkien/fastapi_simple_security](https://github.com/mrtolkien/fastapi_simple_security) | c2db8d70795a2cac682f759296206122df64b5fb | MIT | Single-server SQLite key examples; query-key pattern rejected. |
| [truongpv03/sepay](https://github.com/truongpv03/sepay) | e5a1d2809f3bd17bd50c4e7459246c700dcc077c | None; no reuse | TODO signature validation, floating amounts; rejected. |
| [SePayVN/sepay-pg-node](https://github.com/sepayvn/sepay-pg-node) | 62178220f36cda2f6657731ef182ecd84dd67e2f | MIT | Official Node SDK; no separate approved payment use case. |
| [SePayVN/sepay-cli](https://github.com/sepayvn/sepay-cli) | 8a9e40098a5d3ccaa4f6d7bdc77798720696220f | Apache-2.0 | Operator CLI, not a BWD runtime adapter. |
| [SePayVN/sepay-skills](https://github.com/sepayvn/sepay-skills) | 08ad04c6482b876e67dca83799c5baad96b5d100 | MIT | Integration guidance only; no executable BWD component. |

All assigned public sources were available; the Tesulm archive limitation is not marked unavailable, but only README-inspected. No third-party source code or dependency was copied. Bank-transfer gateways remain NOT_APPLICABLE for Telegram digital goods under the current Stars constraint; no live payment was attempted.
