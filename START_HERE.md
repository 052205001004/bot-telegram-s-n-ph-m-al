# BWD Auto Shop — hướng dẫn bắt đầu

V9.1 source and verification continue from `main` base `36e2f44293f899b8b619fd84f85e3f034d3f67bd`; older V9 text below is historical. Current source includes customer/admin CSV/XLSX exports, encrypted internal inventory batches, reseller self-service, manual warranty lifecycle/review, a safe supplier registry boundary, CanBoSo API 2.3.0 balance adapter, payment filters, and a draft order-group model with atomic MOCK confirmation. Telegram invoice coordination/recovery and other source-feasible gaps remain active. The 40-leaf/20-group register and transparent ratios are in `reports/v9/FINAL_PARITY_REPORT.md`. Offline evidence is not live verification or 99% parity.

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

Unit tests gọi transport giả và không tạo giao dịch. Khởi chạy bot với token sẽ gửi request tới Telegram; không cần làm việc đó để chạy kiểm thử hoặc tiếp tục phát triển source.

## Các luồng khách hàng

- /start mở menu; /language rồi chọn Tiếng Việt hoặc English để lưu ngôn ngữ theo tài khoản.
- /catalog, /categories, /category, /search duyệt sản phẩm.
- /product &lt;id&gt; xem chi tiết; /cart mở giỏ có nút chỉnh số lượng, xóa và mua từng sản phẩm.
- /buy &lt;id&gt; &lt;qty&gt; tạo đơn mock trong MOCK hoặc hóa đơn Stars ở chế độ Stars. /orders, /order &lt;id&gt; xem lịch sử/chi tiết theo chủ đơn.
- /orders_export [csv|xlsx] hỗ trợ lọc from/to/status/product và chỉ xuất đơn của người gọi; CSV có UTF-8 BOM, XLSX có kiểu dữ liệu, tóm tắt doanh thu và bảo vệ chuỗi công thức. Khách cần ít nhất 11 đơn và tối đa 10.000 dòng; LIVE_READ_ONLY không cho export.
- /wallet và /transactions xem tối đa 10 giao dịch theo chủ; Stars balance do Telegram quản lý, BWD không giữ số dư nạp.
- /support &lt;mô tả&gt;, /warranty &lt;mã đơn&gt; &lt;mô tả&gt;, /tickets, /warranty_history quản lý yêu cầu của khách. Bảo hành yêu cầu đơn đã giao thuộc chính người yêu cầu.
- /subscribe &lt;id&gt; và /notifications theo dõi thông báo nhập kho. Gửi chủ động tắt mặc định.

## Dashboard và quản trị

Dashboard bind trên loopback tại http://127.0.0.1:8765/. Đặt ADMIN_PASSWORD trong môi trường local rồi chạy:

    .venv\Scripts\python.exe admin_web.py

Dashboard có báo cáo thanh toán tách VND/XTR, biểu đồ 7 ngày, trạng thái đơn, tồn kho thấp, sản phẩm/metadata, quy tắc giá, ticket, đại lý và đối soát giao hàng/thông báo nhập kho. Thông báo `SENDING` quá 60 giây chuyển sang `NEEDS_REVIEW`; thao tác retry yêu cầu xác nhận chưa gửi và người nhận vẫn đăng ký. Không ghi nội dung giao hàng hoặc credential vào báo cáo.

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
