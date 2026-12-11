

Latest V10 Telegram activation checkpoint began at source SHA `297ebc9752239bf731d0e86036921c1029801b13`. The user-authorized Telegram migration is verified in Supabase staging; do not rerun its non-idempotent SQL. Cloudflare deployed that source as ready Worker version `ee58cf4b`, still MOCK/checkout-off. The old BotFather token was revoked; no replacement token or Telegram webhook secret exists in Worker secrets, so live `getMe`, webhook, and /start remain blocked. Wrangler authentication is expired. This continuation sets the default supplier low-balance alert at 200,000 VND (strictly below), preserving owner thresholds; full Python suite passed 438/438 and focused balance tests 11/11. This change is not yet pushed or deployed. Full bot flows remain separate from the Worker. Details: `reports/V10_TELEGRAM_ACTIVATION.md`.

Earlier storefront work added offline dynamic VietQR PNG generation using pinned MIT `vietqr@1.2.0`; OCB BIN and receiver account are checked. Checkout cannot be enabled by an env flag alone. Hardened SQL helper permissions, idempotent Terms checks, stock locking and transaction-time validation. No live payment, cloud order, supplier purchase, or Telegram webhook was run; historical V10 cloud blockers remain in `reports/V10_CLOUD_STAGING_STATUS.md`.

## V10 current checkpoint — 2026-12-11 (source/mock; cloud verification pending)

- Current cloud evidence and acceptance gates: [V10 Cloud Staging Status](reports/V10_CLOUD_STAGING_STATUS.md). Supabase project `dncznikfkuqdbtgmdmer` is Healthy with zero migrations/backups; Cloudflare still has no Worker and no storefront URL. The migration has not been applied, and no SePay Test Mode event has passed through a public endpoint.
- This slice adds a VI/EN storefront and supplied logo, a disabled-by-default Cloudflare Worker, a Supabase mock-only schema, idempotent order/payment/fulfillment RPC source, and tests. Checkout requires a current terms version and explicit customer acceptance; its version and timestamp are stored on the order. Supplier mode is MOCK only. Telegram digital goods remain on Stars.
- Final checks: full Python regression **432/432 in 248.816 s**; Worker tests **15/15**; Storefront + SQL source contract **13/13**; Node syntax checks and staged `git diff --check` pass. These do not execute PostgreSQL or a live Cloudflare Worker. QR rendering, SePay Test Mode and live acceptance remain unverified.
- The supplier API credential disclosed in chat remains exposed and must be rotated. It was not used. Preserve all prior implementation and the existing untracked `work/` directory.

# Tiến độ hiện tại — LHBAppPremiumAI Shop (source BWD Auto Shop)

## V10 active checkpoint

### SePay OCB continuation

- OCB account/API connection and active owner VA were visible in SePay dashboard; no incoming balance event and no OCB webhook. Read-only inspection only.
- Added isolated mock/sandbox HMAC payment primitives, strict OCB/account/VA/amount/reference/time matching, encrypted payload persistence, and retry-safe DB transaction behavior. Telegram Stars remains separate; no QR, public endpoint, storefront integration, or supplier/delivery wiring exists yet.
- Focused tests **13/13**, full regression **419/419 in 249.237 s**, compileall, diff check and Compose config pass. Source commit `488d2aee6c0e55af3a341ba85f42b3b1707c4ded` is pushed and fetch-verified; the documentation checkpoint records this SHA. Gate-by-gate evidence is in `reports/SEPAY_INTEGRATION_REPORT.md`.

- Brand/logo integration and authenticated Dashboard asset route are under verification; internal schema, IDs, existing source and `work/` are preserved.
- The initial cloud profile check found no Supabase organization or Vercel project. Cloudflare account was accessible, but no app was deployed. Vercel Hobby is not suitable for commercial use.
- The supplier credential pasted into chat is not used; rotate before any live read. Bot token, owner ID, cloud migration and live staging remain owner/configuration blockers.
- Final full regression passed **406/406 in 261.413 s**; compileall, Compose config and diff checks pass. A temporary SQLite mock benchmark at 10/50/100 concurrent writes had zero errors but p95 grew to 2,135 ms at concurrency 100.
- Source commit `16495b05e2359e2bcd9f879e6403d0ae3ea5baca` and docs commit `1ea768ebe9cabbed7f32b540f62e2a77e48c36ca` are pushed and fetch-verified; this records the final report checkpoint.

## V9.1 continuation — 2026-12-10 (active)

- Resumed from actual `main` base `36e2f44293f899b8b619fd84f85e3f034d3f67bd`; origin matched. Existing `work/` left untouched.
- Added uncommitted CSV/XLSX customer/admin exports with date/status/product filters, owner scoping, revenue summary, typed XLSX values, formula-safety, authenticated admin route and `orders.created_at` migration.
- Added a bounded CanBoSo Buyer API 2.3.0 balance parser/adapter with fixture tests; no live API request.
- Final full regression: 252/252 in 51.177 s; supplier/warranty focused tests: 26/26; compile: 71 root Python files. `git diff --check` passes.
- Register: 40 leaves/20 groups; 37 applicable; 19/37 verified offline, 36/37 source present, 0/37 live verified. Exact proprietary reference parity is not calculable; no 99% claim.
- Independent review found and the final code closes late-response, cross-registry stale-lease, and malformed terminal-claim failover paths. Failover still requires a provider adapter that implements terminal fencing; none is live-wired.

## V9 checkpoint — 2026-12-10

- Deep source/reference inventory and license review complete; reports/v9 contains the matrices and provenance.
- Added mock-only encrypted per-license inventory and recovery of stale Stars send claims to manual review.
- Final offline suite: 222/222 passed in 58.833 s; independent reviewer verified the inventory and worker fixes.
- No live payment/provider/bot action, Docker Engine, deployment, or changes to user database/credentials/worktrees.
- Shipped as `fb287807ee921a74b53f9bb571926c0d93c066f8`; fetched `origin/main` matches local HEAD. No independent source task remains in assessed scope.

## V9 baseline checkpoint (historical; superseded by final checkpoint above)

- Goal: `FEATURE_PARITY_UPGRADE_COMPLETE = TRUE` for assessed source scope.
- Baseline `main`/`origin/main`: `f9fe1d8356e80ce268dfc3554ef7e8fa38535ee1`.
- Baseline regression: 209/209 passed in 54.137 s.
- Source inventory complete; references and license/API analyses in progress.
- Confirmed gaps are leads for evidence-backed triage, not all automatically implementation requirements.
- Preserved `work/`, databases, credentials, configuration, and all existing worktrees.
- Next: finish repo/function/license comparison; assess product legality and API contract; build gap/test matrix; implement feasible P0/P1 items.

**Mốc:** 2026-12-10, source `820beb0ba8e767c45f87f8d94b24f68e0ec4498d`, tài liệu đã push trong `8bc0b01ddfcd6e4c1f7f026553e12946416ade1e`; remote đã đối chiếu.

- **Goal Mode:** hoàn tất sau khi exit predicate và lần push cuối đã được xác minh.
- **Kiểm thử:** `.venv\Scripts\python.exe -m unittest -q` — 209 tests, `OK`; `py_compile`, `git diff --check`, Docker static module closure và `docker compose config --quiet` đạt.
- **Mới nhất:** `820beb0` hoàn thiện phân trang/health/danh mục/giá Dashboard, thêm khóa pricing theo category, hỗ trợ ID danh mục 19 chữ số trong các handler, sửa nhãn refund chi tiết đơn và vá hai lỗi VI/EN từ review.
- **Ngôn ngữ:** chọn VI/EN qua `/language`, lưu theo khách; các luồng customer phổ biến được dịch và test.
- **CSV:** `/orders_export`, chỉ lấy lịch sử của chủ tài khoản, ngưỡng 11 đơn, tối đa 10.000; mock được test.
- **UI:** catalog/chi tiết, bàn phím số lượng, giỏ per-item, ticket/history, Stars invoice/history, wallet và restock đã có đường mock/test.
- **Admin:** Telegram allowlist và Dashboard local có giá theo shop/loại hàng/SKU/danh mục, sản phẩm/metadata, nhóm và gán sản phẩm, ticket/warranty, reseller keys, delivery/restock review, supplier health, audit, báo cáo thanh toán, biểu đồ và tồn kho.
- **Migrations:** SQLite migration theo component/version, backup/restore helper; không yêu cầu PostgreSQL/Redis trong GOAL hiện hành.
- **Mới hoàn thành:** ticket hỗ trợ nhiều lượt, review thông báo nhập kho và kiểm tra Docker image runtime module closure.
- **Review:** Dashboard, pricing, customer categories, reseller pagination, warranty dedupe và VI/EN đã được review; lỗi cuối đã sửa. Đổi email slot được xử lý manual review vì chưa có provider API contract đã xác minh.

## Exit predicate

Không còn implementation task khả thi chưa thực hiện. Tài liệu đã đồng bộ và push; Feature Matrix, 209 test, Docker static checks và các giới hạn live được ghi nhận. Các hành động live vẫn pending theo chỉ dẫn người dùng.

Live Telegram, CanBoSo xác thực, giao dịch thật, Docker Engine và deploy vẫn là giới hạn theo chỉ dẫn người dùng; source/fixtures được kiểm tra offline. Các ghi chú V4–V6 bên dưới là lịch sử.

## V4

- Đã push baseline lên origin/main.
- Đã đọc hợp đồng GET products từ Swagger và tích hợp danh mục chỉ xem với tìm kiếm, phân trang.
- Chưa xác minh GET có xác thực vì không có CANBOSO_API_KEY trong biến môi trường hoặc .env.
- Phiên hiện tại không cung cấp tool REA hoặc Telegram riêng. Chrome có tab Telegram Web. Chưa tạo bot mới, chưa xác minh owner ID.
- Docker Desktop Linux Engine chưa phản hồi.

## V5
- Đã triển khai tài khoản khách và ticket hỗ trợ/bảo hành, với kiểm tra quyền trên đơn đã giao.
- Đã thêm CI, Dockerfile, Compose và START_HERE. SQLite vẫn là kho dữ liệu hiện tại.
- Chưa dùng REA MCP do phiên không có tool. Chưa tương tác trực tiếp với bot tham chiếu.
- Còn thiếu Stars, worker mua và giao thật, ví, API đại lý, dashboard, Telegram admin, thông báo nhập hàng và migration có phiên bản.

## Worker giả lập
- Đã tách xác nhận/trừ kho và tạo mã giao. Bảng mock_payments được bổ sung khi mở SQLite, giữ nguyên đơn cũ.
- Đã kiểm thử khởi động lại worker, sai số tiền, xác nhận lặp và trừ kho một lần.
- Worker chỉ lưu mã giả lập. Chưa có hàng đợi gửi Telegram hay gọi mua nhà cung cấp.

## V6
- Đang chạy Goal Mode. Tiêu chí đầy đủ trong GOAL.md.
- Migration cho schema shop đã có phiên bản và rollback. Cần nối các schema bổ sung.
- Nhánh song song: API đại lý, quản trị, thông báo tồn kho. Luồng chính tiếp tục Stars và hàng đợi giao.

- Admin web local và đóng ticket đã kiểm thử, chưa có Telegram admin hoặc quản lý giá/sản phẩm.
- API đại lý mock local có xác thực, thu hồi khóa, giới hạn lượt và idempotency. Còn OpenAPI, phân trang và kiểm thử live.
- Thông báo nhập hàng mock đã có đăng ký, hộp thư bền vững và chống trùng. Chưa có gửi chủ động qua Telegram.
- Tiếp theo: Stars, hàng đợi gửi Telegram, CanBoSo purchase và quan sát bot tham chiếu. SOURCE_CODE_COMPLETE = FALSE.

- Stars: đã có module hóa đơn XTR, xác thực pre-checkout và ghi giao dịch cùng job giao hàng. Kiểm thử qua update và transport giả lập. Chưa nối vào polling đang chạy, chưa mua qua CanBoSo và chưa có hoàn tiền. Nếu gửi bị timeout, job chuyển NEEDS_REVIEW; job SENDING sau khi tiến trình chết cũng cần đối soát trước khi gửi lại.
- Đại lý: phân trang và xoay khóa đã hợp nhất, hợp đồng tĩnh tại docs/reseller-openapi.yaml.

- CanBoSo: đã thêm adapter POST cho sản phẩm account thông thường theo Swagger, có Idempotency-Key, kiểm tra phản hồi và trạng thái cần đối soát. Mặc định khóa. Đã kiểm thử HTTP giả lập, chưa nối worker hoặc gọi POST thật.

- Fulfillment: ghép SKU cố định theo đơn Stars. Worker claim trước khi gọi, dùng mã đơn làm idempotency key và đưa kết quả hợp lệ vào hàng đợi giao. Timeout hoặc kết quả chờ chuyển NEEDS_REVIEW. Tiến trình chết khi PURCHASING để lại dấu vết và không tự mua lại. Chưa nối chế độ chạy thật. Dữ liệu giao tạm nằm trong SQLite đến khi gửi thành công; cần bảo vệ kho dữ liệu trước khi bật live.

- Queue Stars lưu payload AES-GCM theo mã đơn, chuyển dữ liệu cũ sang dạng mã hóa khi khởi tạo và xóa payload khi gửi thành công. Sai khóa hoặc lỗi gửi đưa job vào NEEDS_REVIEW. Các bản sao SQLite tạo trước khi mã hóa có thể còn dữ liệu cũ. Chưa nối cấu hình khóa vào bot hoặc worker chạy thật.

- STARS_TEST: polling endpoint test riêng của Telegram, hóa đơn XTR và adapter demo. Kiểm thử update-to-delivery bằng transport giả lập, chưa xác minh mạng Telegram test. Production purchase vẫn chưa nối. Còn đối soát, hoàn tiền và lịch sử trạng thái Stars cho khách.

- Stars sandbox có lịch sử XTR theo chủ đơn và lệnh đối soát local có nhật ký. Lỗi Telegram được hàng đợi bắt để ghi NEEDS_REVIEW. Còn hoàn tiền, đối soát mua nhà cung cấp và cấu hình live.

- Đã thêm hoàn tiền sandbox có quyền admin và chặn worker theo transaction. Kiểm thử refund trùng, timeout và cạnh tranh với giao hàng. Chưa kiểm thử API qua mạng hoặc làm màn hình đối soát hoàn tiền.

- Đối soát hoàn tiền: STARS_TEST nhận refunded_payment trong chat riêng, đối chiếu người mua, payload, XTR, số tiền và mã giao dịch. Sự kiện lặp không gửi yêu cầu refund lần nữa. Đơn đã hoàn bị chặn nếu còn chờ mua hoặc gửi. Sự kiện bên ngoài đến sau khi worker đã bắt đầu gọi mạng cần đối soát riêng.

- LIVE_READ_ONLY lưu ảnh chụp CanBoSo theo SKU, giữ ID khi sản phẩm quay lại, làm mới theo yêu cầu với cache 60 giây và ghi rõ dữ liệu cũ khi lỗi. Đã kiểm thử bằng fixture, chưa GET có xác thực và chưa dùng SKU trong checkout live.

- Checkout CanBoSo: đã có module ghép ID danh mục vào SKU, tạo báo giá XTR theo tỷ lệ cấu hình và kiểm tra snapshot còn mới, giá và tồn trước pre-checkout. Kiểm thử xuyên suốt đến worker với adapter giả lập. Chưa bật checkout trong polling live, chưa kiểm thử với nhà cung cấp thật.

- Đã nối đường chạy LIVE_PURCHASE với CanBoSo, Stars và worker. Mặc định khóa bằng BWD_ENABLE_LIVE_PURCHASE=0. Chưa kích hoạt. Giá VND/Star cấu hình riêng, DB live riêng và cần khóa mã hóa riêng. Pre-checkout từ chối nếu snapshot cũ từ 15 giây trở lên. Chưa có đồng bộ nền và đối soát mua CanBoSo.

- LIVE_PURCHASE làm mới danh mục và xử lý giao hàng trên hai luồng nền riêng. Polling không gọi CanBoSo khi xem hoặc tạo hóa đơn; snapshot quá hạn chặn tạo hóa đơn và pre-checkout. Lỗi refresh thử lại sau 60 giây. Chưa kiểm thử giới hạn API trên dịch vụ thật.

- Đối soát CanBoSo đã có GET chính xác theo mã đã lưu và nhật ký trạng thái, không phát sinh mua/giao. Đơn chưa biết mã nhà cung cấp vẫn cần đối chiếu thủ công. Fixture đạt, chưa gọi API có xác thực thật.

- Telegram Admin có allowlist theo ID, quản lý ticket, kho mock và nhật ký thao tác. Đơn Stars đã gửi và chưa hoàn tiền đủ điều kiện mở bảo hành. Chưa có quản lý giá và chưa bật live.

- Quản lý giá CanBoSo qua Telegram admin theo toàn shop, loại hàng của nhà cung cấp hoặc SKU. Có nhật ký, ưu tiên SKU và so lại giá khi pre-checkout. Chưa có giá mặc định tùy biến cho hàng mock hay quản lý quy tắc qua web.

- Web admin có xem/lưu quy tắc giá, bảo vệ bằng đăng nhập và CSRF. Shop mock và API đại lý áp dụng giá mới cho đơn mới.

- Worker gửi thông báo nhập kho mock theo opt-in, mặc định tắt, có dedupe khi restart và trạng thái NEEDS_REVIEW. Đã kiểm thử transport giả lập. Chưa có thông báo nền cho danh mục CanBoSo live.

- Thông báo CanBoSo tạo từ snapshot tăng tồn, tách khỏi inbox mock. LIVE_RESTOCK_PUSH mặc định tắt. Đã kiểm thử giả lập, chưa gửi qua Telegram thật.

- Thêm backup/restore SQLite sang tệp mới và script khởi động PowerShell/sh. Kiểm thử backup với WAL, khôi phục đọc lại đơn và lỗi dữ liệu nguồn.

- Đã thêm chi tiết sản phẩm và giỏ lưu theo chủ sở hữu, hỗ trợ checkout từng sản phẩm. Chưa hỗ trợ gộp nhiều SKU vào một hóa đơn.

- Menu Ví hiển thị tối đa 10 giao dịch của chủ đơn theo chế độ, gồm trạng thái hoàn Stars. Không giữ số dư nạp. Menu API dẫn tới hợp đồng BWD và luồng liên hệ hỗ trợ cấp khóa.

- Bot đã có /categories, /category và tìm kiếm/phân trang trên cả mock và CanBoSo. Tài liệu luồng BWD phân biệt phần thiết kế với hành vi tham chiếu chưa quan sát.

- API đại lý mock đã có bước xác nhận và giao, kiểm tra quyền theo khóa, số tiền và xử lý gọi lặp. Không có giao dịch tiền thật qua API đại lý.

- Dashboard hiển thị 50 đơn mới, tách giá trị XTR và VND, cho biết tình trạng mua/giao/hoàn. Không render mã charge hoặc nội dung giao. Chưa có thao tác quản trị nhà cung cấp từ dashboard.

- Migration: bảng khách/ticket, đại lý, schema thông báo và nhật ký update đã chuyển sang runner có phiên bản. Fixture DB cũ xác nhận giữ nguyên đăng ký, inbox và trigger nhập hàng.

- Dashboard local tạo/cập nhật sản phẩm mock có xác thực, CSRF và nhật ký. Tăng kho dùng trigger thông báo hiện có. Ở chế độ live không cho sửa dữ liệu nhà cung cấp qua form này.

- Đã khảo sát trực tiếp Telegram Web: /start, menu Mua hàng, danh mục và chi tiết trước nhập số lượng. Chưa khảo sát xác nhận thanh toán, ví, lịch sử, bảo hành và đổi ngôn ngữ.

- Đã quan sát thêm các màn khách qua Telegram Web. BWD đã bổ sung phân trang lịch sử 10 đơn và số đơn trong hồ sơ. Chưa xuất Excel, chưa triển khai lựa chọn ngôn ngữ và chưa xác minh bước sau khi nhập số lượng.
