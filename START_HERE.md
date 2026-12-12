

## V11 Task 08 — Local inventory — 2026-12-12

The existing encrypted SQLite inventory module now supports per-batch cost/received date, expiry-first allocation, quarantine/defective states, CSV/XLSX/manual import preview, low-stock warnings, aggregate CSV export and mock delivery cost ledger entries. Local checks passed: inventory 15/15 and Admin Web 41/41. This completes the existing Python/local inventory module only; the separate Cloud Admin V2.4.2 Worker inventory route remains read-only, so shared cloud inventory is not verified. See [Task 08 report](reports/V11_TASK08_LOCAL_INVENTORY.md) and [V11 progress](reports/V11_OVERNIGHT_PROGRESS.md).

Current project status is summarized in the [V11 Task 08 report](reports/V11_TASK08_LOCAL_INVENTORY.md), the [V11 overnight progress register](reports/V11_OVERNIGHT_PROGRESS.md), and TASKS.md. Older V10 activation notes later in this file are historical checkpoints; use the current Task register for open gates.

## V11 Task 07 — Hybrid product management (2026-12-12)

The canonical catalog and Admin V2.4.2 UI now support direct cost, a validated promo field, WEBSITE/TELEGRAM/BOTH visibility and archive restore. Worker tests passed 49/49 and PostgreSQL 16 Worker integration 1/1. Staging migration `20261212003108` is applied with RLS and owner RPC protections verified. Cloudflare Worker rollout and real Telegram visibility remain blocked because Wrangler authentication expired. Promo pricing still needs to flow consistently through Telegram cart/order before checkout may be enabled. See [Task 07 report](reports/V11_TASK07_HYBRID_PRODUCTS.md).

## V11 Task 06 — Telegram Stars (2026-12-12)

The existing Python Stars mock path passed focused payment/fulfillment tests (40/40); the Worker now promptly rejects Stars pre-checkout while checkout is disabled. The Worker/Supabase path still lacks Stars invoice/payment RPCs, so it must not issue invoices and `successful_payment` remains retryable 503. Public checkout stays disabled. No live Stars, migration, or deploy occurred. See [Task 06 report](reports/V11_TASK06_TELEGRAM_STARS.md).

## V10 current checkpoint — 2026-12-11 (MOCK cloud catalog connected)

- Current cloud evidence and acceptance gates: [V10 Cloud Staging Status](reports/V10_CLOUD_STAGING_STATUS.md). Worker deployment `6d07f9b5` and Pages deployment `4f294984` return/render the labelled mock fixture; `/api/config` remains MOCK with checkout/payments disabled. No SePay Test Mode event has been accepted by the public endpoint.
- This slice adds a VI/EN storefront and supplied logo, a disabled-by-default Cloudflare Worker, a Supabase mock-only schema, idempotent order/payment/fulfillment RPC source, and tests. Checkout requires a current terms version and explicit customer acceptance; its version and timestamp are stored on the order. Supplier mode is MOCK only. Telegram digital goods remain on Stars.
- CI run [48733084145](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48733084145) passed Worker **20/20**, syntax, PostgreSQL E2E and Python tests at SHA `5d31c535e7c36a7f77d7e4a2f78201f1e6f1c75d`; revalidation of the tracked Wrangler URL is pending. Read-only Worker runtime passed; this does not verify a SePay Test Mode webhook.
- The supplier API credential disclosed in chat remains exposed and must be rotated. It was not used. Preserve all prior implementation and the existing untracked `work/` directory.

# Latest V10.7 checkpoint — 2026-12-12

Telegram visible-functionality checkpoint: source adds real inline menu, active categories, searchable catalog, product detail, VI/EN selection and direct support. Unit **46/46** and local PostgreSQL 16 E2E **1/1** pass, including callback replay and outbox behavior. The reviewed menu migration and latest Worker source still need staging rollout and live Telegram verification; do not treat fixture tests as live acceptance. Supabase CLI/MCP is unavailable and Wrangler CLI auth is expired; do not push the Worker source until the staging migration can be applied safely. Cart, account/order history and warranty flows remain incomplete; checkout remains off.

Source SHA `595b45d6bea3fe5bf79da9cce7bb55f8e11d5c0d` is pushed to `main` and matches `origin/main`; GitHub Actions run `48855395602` passed. Cloudflare deployment row `11d32072` is Ready at 100% traffic. The owner completed Telegram Login Widget authentication; after fixing CSS that kept the hidden login panel visible, Chrome reloaded into the dashboard and rendered the read-only staging inventory row. Inventory writes remain disabled; checkout, payment and supplier purchase stay off. The customer storefront and `website-ban-al-va-premium` branch remain out of scope. Continue with remaining customer, warranty, notification, refund/compensation, financial, supplier read-only, and Telegram workflows. See [V10.7 Admin status](reports/V10_7_ADMIN_INTEGRATION_STATUS.md), [Admin API contract](docs/ADMIN_API_CONTRACT.md), and [TASKS](TASKS.md).

## Latest V11 checkpoint — Task 09 (2026-12-12)

Owner manual services now reuse the shared Admin/Worker/Supabase catalog and order pipeline. Worker tests **50/50** and isolated PostgreSQL 16 end-to-end **1/1** pass. Staging migration `20261212004000_owner_manual_service_management.sql` is applied once and recorded as `20261212020123`; RLS, service-role RPC rights and `MOCK` / checkout-off were verified. No supplier purchase or real refund/payment path was used. Source `6017107e285c7f4afa1787101430e072adb028b1` is pushed and exact-SHA CI [48917215229](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48917215229) passed. Cloudflare rollout and actual Telegram delivery remain unverified. See [Task 09 report](reports/V11_TASK09_MANUAL_SERVICES.md) and [progress register](reports/V11_OVERNIGHT_PROGRESS.md).

# LHBAppPremiumAI Shop — hướng dẫn bắt đầu

## Latest V10.9 checkpoint (2026-12-12)

Telegram inline menu source checkpoint `76114e5773a0455f0b1f02925aebbe2f3bca0b8c` is included in pushed `main` SHA `0c06a32b04ab3befdcfab2a2b012fbe23fd4c911`, matching `origin/main`. Migration `20261212000400_telegram_inline_store_menu.sql` is applied to verified Supabase staging and postflight confirms RLS/service-only RPC permissions; payment mode is `MOCK` and checkout is disabled. Worker tests **46/46**, syntax check and isolated PostgreSQL E2E **1/1** pass. No exact-SHA Actions run is visible; Cloudflare active version/traffic and fresh real Telegram menu replies remain unverified. Preserve the untracked `work/` and `UNIVERSAL_CHATGPT_SKILL_BRIDGE/` directories.

Customer-facing branding in this source is LHBAppPremiumAI Shop; internal BWD identifiers and existing data remain compatible. Owner logo: `assets/brand/logo.png`. Official support default: `@Lehoaibao09` (can be explicitly disabled with an empty `SUPPORT_USERNAME`).

V10 current checkpoint `1c4d722771f91cc383aa401fcecaab349b919e44` is pushed and CI passed on the exact SHA ([run 48743217041](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48743217041)). Supabase staging has the mock migration and least-privilege follow-up applied; staging grants and checkout-off state were verified. The Pages preview serves the requested VI/EN slogans; API is MOCK, checkout/payments disabled, with one labelled fixture product. Latest tests passed: Python 435/435, Worker 23/23, isolated PostgreSQL 1/1. No bot activation, supplier API call, or successful payment event has occurred. The supplier key disclosed in chat must be rotated before authenticated access.
Latest Telegram continuation: Supabase staging migration is verified (do not rerun). Owner-entered replacement secrets remain unread. The owner’s live check found no `/start` reply; the earlier success claim was incorrect. Source commit `005551e` is deployed Ready as Cloudflare version `7e1ac007`, but a fresh `/start` still did not get a bot reply. The live log stream returned no events and persistent Workers Observability is disabled. Current `TELEGRAM_START_VERIFIED` gate is FAIL. New source adds sanitized scheduler guard/task diagnostics; Worker tests 30/30 and syntax check pass, with next deploy and live diagnosis pending. Catalog/cart/orders/warranty/support/admin/Stars remain unported. Checkout remains disabled and payment/supplier modes remain MOCK. See [Telegram activation](reports/V10_TELEGRAM_ACTIVATION.md) and [owner actions](reports/OWNER_ACTION_REQUIRED.md).

The public CanBoSo Buyer API requires `customer_accounts` identifiers for `upgrade_account`; it does not document email as a substitute. BWD does not collect those identifiers, so automatic catalog purchase/checkout is disabled for this type. A legacy queued job is held for owner review without supplier calls. This is source/mock tested; HitMeow/key-wallet linkage remains unverified and parity denominators are unchanged.

Latest V9.6 source checkpoint `10056cfea81ef4419999dc20e2b8b5c6089ceb0e` paginates the Admin supplier/payment reconciliation queue; source checkpoint `02d4d5c805ad23a632fd338542ef09e7612d2b35` adds evidence-bound operating expenses to financial ledger v4 and Admin profit reports. Queue regression: 399/399; net profit and published coverage ratios remain incomplete and unchanged.

V9.6 direct comparison uses BWD source checkpoints `2e105d0998fe8129281125709dbe448939fae2b8` (slot inputs), `f04343d329f33b2374dff49300714e6ed826bbe2` (Terms acceptance gate) and `ac2550bc6a5f1d56083cf2277fed489dc95b30fb` (automatic order-history reconciliation). Current source follow-up adds evidence-bound operating expenses to financial ledger v4 and Admin profit reports; full regression passed 399 tests. See [CORE_RESELLER_COMPARISON.md](reports/CORE_RESELLER_COMPARISON.md) and [CORE_BUSINESS_CODE_AUDIT.md](reports/CORE_BUSINESS_CODE_AUDIT.md). The public embedded CanBoSo Swagger is OpenAPI 3.0.3 / Buyer API 2.3.0; it does not prove the buyer key/wallet belongs to HitMeow. Core matrix: 19/22 source/mock-or-contract verified (86.4%), 20/22 at least partial source (90.9%), 0/22 live verified; requested >95% is not met. Overall V9.1 denominator remains 37 applicable leaves and latest result 26/37 offline, 36/37 source-present, 0/37 live. Slot inputs stay encrypted; worker polls exact order history and sends only for matching completed+deliveredAt, honoring persisted `Retry-After`. Terms gate is mock-tested; owner-authored text is required before live checkout. Remaining gaps include complete net-profit inputs and HitMeow key/wallet confirmation. P0 remains first; preserve all modules and P1/P2 scope.

Before any authorized live checkout, the owner must confirm the supplier account/key relationship directly with HitMeow, then use the Admin supplier-balance panel to refresh the configured buyer key or enter a manual observation and set a threshold. Checkout requires a fresh sufficient observation. The UI identifies the balance as belonging to the configured CanBoSo buyer key until HitMeow linkage is verified. Supported slot email/duration fields follow the published schema in mock tests; unsupported requirements and pending supplier states remain fail-closed.

For digital-goods sales, `/paysupport` opens the same support channel as `/support`; internal compensation credit is not used as payment. Before live opening, the owner still needs to author and configure the Terms and Conditions; the acceptance flow is now present and gates live checkout.

V9.2 is complete and pushed to `main`; the final fetched `origin/main` matches. Ordinary refunds require an owner/admin decision; the existing Stars adapter and reconciliation remain in place. The separate typed internal-credit ledger is never usable for digital-goods checkout; owner-configured support, Telegram/Web Admin workflows and wallet XLSX export are connected. **324/324** offline tests pass. See [GOAL.md](GOAL.md), [TASKS.md](TASKS.md) and `reports/v9/V9.2_PLAN.md`.

## V9.2 operations

- Optional configuration: `SUPPORT_USERNAME`, `OWNER_TELEGRAM_ID`, and `SUPPORT_DISPLAY_NAME`. Web Admin `/settings` can update or reset the persisted support username without exposing credentials. The owner ID joins the existing Telegram Admin allowlist and receives refund review notifications.
- Customers can use `/support` for the VI/EN contact panel, `/warranty <order ID> <description>` for delivered-order support, and `/refund_request <order ID> <issue description>` to ask for manual review. Opening a request never triggers a refund.
- Telegram Admin finance commands: `/balance USER_ID`, `/addbalance USER_ID AMOUNT CREDIT_TYPE REASON`, `/subtractbalance ...`, `/setbalance ...`, `/compensate ORDER_ID AMOUNT REASON`, `/wallet_history USER_ID`, `/refund ORDER_ID`, `/refund_action REQUEST_ID ACTION NOTE`, and `/set_support USERNAME`. Mutations produce a one-use `/confirm_finance TOKEN` challenge.
- Web Admin adds `/wallet`, `/refunds`, and editable support settings. Credit changes use preview/confirm, CSRF and the append-only ledger; refund decisions use a separate confirm step. `/wallet/export.xlsx` exports filtered credit history.
- Credit types are `STORE_CREDIT`, `PROMOTIONAL_CREDIT`, `COMPENSATION_CREDIT`, and `RESELLER_BALANCE`; amounts are integer VND-denominated internal credit units. These do not represent Stars and cannot be applied to digital-goods checkout. A compensatory credit is not a refund.
- Stars refunds are issued only after an authorized admin confirms the refund decision. The existing `refundStarPayment` adapter records the actual result; uncertain outcomes remain in reconciliation. The API does not assume partial Stars refunds.

V9.1 continuation adds durable grouped cart checkout, atomic MOCK group payment, coordinated per-child Stars invoices with partial-payment resume, CanBoSo/mock/internal-inventory provider adapters, an append-only VND/XTR ledger for sales/refunds, evidence-bound supplier expenses, and encrypted warranty attachments through Admin or an explicit private Telegram media caption. Customer/Admin VI/EN source paths and combined mock journeys are covered by tests. The fixed 40-leaf/20-group register currently reports 26/37 offline verified, 36/37 source-present, and 0/37 live-verified. Offline evidence is not live verification or 99% parity. Remaining gaps are listed in `reports/v9/REMAINING_BLOCKERS.md`.

V9 source-scope upgrade is complete and pushed to `main` at `fb287807ee921a74b53f9bb571926c0d93c066f8` (`origin/main` verified equal). Mock-only encrypted license inventory and stale Stars-send recovery are implemented; the full offline suite passed 222 tests. See [GOAL.md](GOAL.md), [TASKS.md](TASKS.md), and `reports/v9/`. Mock evidence is not live supplier/payment verification.

Lịch sử V7: source acceptance audit đã push tại `820beb0ba8e767c45f87f8d94b24f68e0ec4498d`; V9 là đợt nâng cấp mới. Xem [GOAL.md](GOAL.md) và báo cáo V9 để biết trạng thái hiện tại.

## Kiểm thử offline

Không cần Bot Token, API Key hay dịch vụ đang chạy:

    .venv\Scripts\python.exe -m unittest -v

Kết quả gần nhất được ghi trong [reports/v9/TEST_RESULTS.md](reports/v9/TEST_RESULTS.md).

## Chế độ ứng dụng

- MOCK: catalog SQLite, giá thử, xác nhận VND giả lập và mã giao mẫu. API đại lý cũng chỉ cho phép tạo/xác nhận đơn mock.
- LIVE_READ_ONLY: đọc catalog CanBoSo khi được cấu hình; lệnh mua bị khóa.
- STARS_TEST: dùng Telegram test endpoint, DB riêng STARS_TEST_DB và khóa mã hóa giao hàng STARS_TEST_DELIVERY_KEY; adapter mua là giả lập.
- LIVE_PURCHASE: source có đường chạy Stars/CanBoSo, nhưng bị khóa mặc định. Chỉ hoạt động khi cấu hình riêng và BWD_ENABLE_LIVE_PURCHASE=1. Chế độ này không được bật trong lượt làm việc hiện tại.
- Kho license nội bộ: chỉ dùng với `SHOP_MODE=MOCK`. Cần khóa mã hóa riêng `INTERNAL_INVENTORY_KEY` (32 byte, 64 ký tự hex) dùng chung cho bot, worker và dashboard; thiết lập qua environment, không ghi khóa vào source. Admin tại `/internal-inventory` nhận sản phẩm tồn kho 0; hỗ trợ văn bản từng dòng hoặc tải TXT/CSV/XLSX, lưu mã hóa theo lô, tùy chọn hết hạn, thu hồi tồn khả dụng và xem audit/trạng thái mà không lộ giá trị mã. Mã XLSX phải là văn bản tĩnh, không có công thức. Phải sao lưu khóa tách biệt cùng database.
- Tệp bằng chứng bảo hành: tùy chọn `WARRANTY_ATTACHMENT_KEY` riêng (32 byte, 64 ký tự hex), không dùng lại khóa kho. Dashboard hoặc caption ảnh/tài liệu riêng tư `/warranty_attach <mã ticket>` nhận ảnh JPEG/PNG/WebP hoặc PDF tối đa 5 MiB, lưu AES-GCM mã hóa và ràng buộc theo ticket/chủ sở hữu; lượt xem/xóa có audit. Việc gửi caption là hành động khách chọn để dùng tệp làm bằng chứng bảo hành. Tệp không tự hết hạn; admin phải xóa khi chính sách retention kết thúc. Kiểm thử dùng tệp và transport giả; chưa gọi Telegram thật.

Unit tests gọi transport giả và không tạo giao dịch. Khởi chạy bot với token sẽ gửi request tới Telegram; không cần làm việc đó để chạy kiểm thử hoặc tiếp tục phát triển source.

## Các luồng khách hàng

- /start mở menu; /language rồi chọn Tiếng Việt hoặc English để lưu ngôn ngữ theo tài khoản. Admin allowlist dùng cùng lựa chọn này cho các phản hồi Telegram Admin đã dịch.
- /catalog, /categories, /category, /search duyệt sản phẩm.
- /product &lt;id&gt; xem chi tiết; /cart mở giỏ có nút chỉnh số lượng, xóa và xác nhận nhóm đơn. MOCK thanh toán nhóm nguyên tử; Stars xử lý lần lượt từng đơn con để hỗ trợ tiếp tục sau khi mới thanh toán một phần.
- /buy &lt;id&gt; &lt;qty&gt; tạo đơn mock trong MOCK hoặc hóa đơn Stars ở chế độ Stars. /orders, /order &lt;id&gt; xem lịch sử/chi tiết theo chủ đơn.
- /orders_export [csv|xlsx] hỗ trợ lọc from/to/status/product và chỉ xuất đơn của người gọi; CSV có UTF-8 BOM, XLSX có kiểu dữ liệu, tóm tắt doanh thu và bảo vệ chuỗi công thức. Khách cần ít nhất 11 đơn và tối đa 10.000 dòng; LIVE_READ_ONLY không cho export.
- /wallet và /transactions xem tối đa 10 giao dịch theo chủ; Stars balance do Telegram quản lý, BWD không giữ số dư nạp.
- /support &lt;mô tả&gt;, /warranty &lt;mã đơn&gt; &lt;mô tả&gt;, /tickets, /warranty_history quản lý yêu cầu của khách. Bảo hành yêu cầu đơn đã giao thuộc chính người yêu cầu.
- /subscribe &lt;id&gt; và /notifications theo dõi thông báo nhập kho. Gửi chủ động tắt mặc định.

## Dashboard và quản trị

Dashboard bind trên loopback tại http://127.0.0.1:8765/. Đặt ADMIN_PASSWORD trong môi trường local rồi chạy; chọn English/Tiếng Việt ở thanh điều hướng:

    .venv\Scripts\python.exe admin_web.py

Dashboard có báo cáo thanh toán tách VND/XTR, sổ tài chính bất biến, ghi chi phí nhà cung cấp có bằng chứng, biểu đồ 7 ngày, trạng thái đơn, tồn kho thấp, sản phẩm/metadata, quy tắc giá, ticket, đại lý và đối soát giao hàng/thông báo nhập kho. Stars charge reference bị ẩn khỏi trang. Không ghi nội dung giao hàng hoặc credential vào báo cáo.

Telegram Admin dùng allowlist ADMIN_IDS gồm ID số, phân tách bằng dấu phẩy. Lệnh /admin hiển thị các lệnh quản trị khả dụng. Không cấp quyền bằng username.

## API đại lý local

API hiện là mock-only và bind loopback tại http://127.0.0.1:8081/. Trong MOCK, python reseller.py issue &lt;nhãn&gt; tạo khóa BWD; sau đó chạy python reseller.py serve. OpenAPI nằm tại [docs/reseller-openapi.yaml](docs/reseller-openapi.yaml). Khóa này không phải CanBoSo API Key.

## CanBoSo và đối soát

LIVE_READ_ONLY cần cấu hình môi trường local phù hợp để đọc catalog. Không có dữ liệu hoặc credential nào được ghi trong hướng dẫn này. Endpoint tra cứu đơn chỉ đối soát bằng mã nhà cung cấp đã biết và không trả dữ liệu giao; nếu timeout không có mã, cần xử lý thủ công theo contract đã xác minh.

## Sao lưu và Docker

SQLite backup/restore: scripts/backup.ps1 trên Windows hoặc scripts/backup.sh trên Unix; khôi phục sang file mới để giữ nguyên DB nguồn. Dockerfile và Compose đã được kiểm tra cú pháp bằng `docker compose config --quiet`; test tĩnh xác nhận Dockerfile copy đầy đủ module Python của bot. Container/Engine chưa được chạy và chưa deploy.

Nếu chủ động muốn khởi chạy sau này, dùng `docker compose up --build bot` sau khi tự cấu hình môi trường cần thiết. SQLite được lưu trong volume `/data`.

## Tài liệu khác

- [GOAL.md](GOAL.md), [TASKS.md](TASKS.md), [HANDOFF.md](HANDOFF.md), [PROGRESS.md](PROGRESS.md)
- [Reverse-engineering evidence](docs/reverse-engineering/EVIDENCE.md), [Feature Matrix](docs/reverse-engineering/FEATURE_MATRIX.md)
- [CanBoSo API contract](docs/reverse-engineering/API_CONTRACT.md), [reseller OpenAPI](docs/reseller-openapi.yaml)
## Telegram activation — current source checkpoint

`@LHBAppPremiumAI_Bot` was created and branded. The former token was revoked; replacement secrets remain unread. A fresh Telegram Web check now shows an actual bot-authored `/start` reply, plus replies to `/admin` and `/language`; mark `TELEGRAM_START_VERIFIED` PASS for that observation. The earlier silence was not reproduced and its historical root cause remains unknown. The Telegram Supabase migration is already applied and verified; do not rerun it. `/language` selection is not available yet. See [Telegram Activation](reports/V10_TELEGRAM_ACTIVATION.md).

## V10.7 active checkpoint — 2026-12-12

Phase One is Telegram + Admin-only on `main`; the separate customer website remains deferred. The owner-only manual-service queue is deployed through the shared Worker/Supabase backend. Staging migration `20261212000200_admin_manual_services.sql` is applied and permission-checked. Worker `c3532e8c` serves the latest commit at 100% traffic; `/admin` and `/admin.js` return 200, logged-out session returns 401, and checkout/payments stay disabled. BotFather has the staging domain registered and the login button renders after a narrowly scoped Admin CSP fix, but the owner still needs to complete Telegram authorization. The live Admin view has not yet been authenticated. See [V10.7 status](reports/V10_7_ADMIN_INTEGRATION_STATUS.md), [Admin API contract](docs/ADMIN_API_CONTRACT.md) and [website handoff](docs/WEBSITE_INTEGRATION_HANDOFF.md).

## V10.9 checkpoint — 2026-12-12

- [x] Verified connected `supabase-lhb-staging` points to project `oniqwumjmixxfqxfkylj`; the previously approved inline menu migration is present. Staging remains `MOCK`, checkout disabled, and RLS enabled on the inspected `web_store_*` tables.
- [x] Added a Telegram MOCK cart source slice: private-chat callbacks for view/add/remove/clear, server-side stock/quantity checks, a 10-item bound, 7-day expiry, advisory locking, replay protection, and durable responses. It does not create orders, reserve stock, collect payment, or call a supplier.
- [x] Added an owner-session-only Admin Financial Ledger read view: service RPC only, newest 100 rows, no ledger metadata, idempotency keys, customer PII, or delivery payloads.
- [x] Local verification: Worker tests 48/48; PostgreSQL 16 integration 1/1; syntax and diff checks pass. The PostgreSQL test uses disposable local fixtures and fake webhook signing only.
- [ ] New migrations `20261212000500_telegram_mock_cart.sql` and `20261212000600_admin_financial_ledger_read.sql` are local-only and not yet applied to staging. Apply only with a compatible Worker release ready; otherwise the older Worker may display an unsupported cart button.
- [ ] Cloudflare deployment/version/traffic and fresh Telegram menu replies remain unverified in this session. Wrangler, Cloudflare token, dashboard/log connector are unavailable. Do not report `TELEGRAM_MENU_VERIFIED` or Admin live acceptance as PASS.
- [ ] SePay MCP is read-only; this does not verify Test Mode API authentication or complete the 7/8 API setup checklist. No sandbox key was read or used.

Feature checkpoint: `56ae9d41a6b4ea42c2138c93139acf014c611545` is pushed to `main`; `origin/main` matches. GitHub Actions run [48882657360](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48882657360) passed for this SHA. See [V10.9 checkpoint report](reports/V10_9_CHECKPOINT.md) for local test results and the remaining staging/live gates.

## V11 Task 10 checkpoint

Source commit `959438bb05e343b6ce57d620775fc4313a4995d0` is pushed and exact-SHA Actions run [48920404531](https://github.com/052205001004/bot-telegram-s-n-ph-m-al/actions/runs/48920404531) passed. Owner-only Telegram `/admin` menu and backend read screens have been added; callback authorization uses numeric `TELEGRAM_ADMIN_IDS`, and product state writes use the existing audited Admin RPC. Staging migration `telegram_admin_control_center` is applied as `20261212023617`; MOCK/checkout-disabled settings are unchanged. Local Worker tests (51/51), PostgreSQL 16 integration (1/1), and syntax checks passed. Cloudflare deployment/live Telegram acceptance are blocked by expired Wrangler authentication. Product/category forms and customer, warranty, refund/credit, notification, supplier, and inventory mutation workflows remain incomplete. See [Task 10 report](reports/V11_TASK10_TELEGRAM_ADMIN.md).
