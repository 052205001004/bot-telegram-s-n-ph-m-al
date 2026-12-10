# BWD Auto Shop — đối chiếu mức hoàn thành

**Checkpoint source:** `820beb0ba8e767c45f87f8d94b24f68e0ec4498d`. **Goal:** source review đã đối chiếu các acceptance criteria khả thi; `SOURCE_CODE_COMPLETE` được chốt sau khi đồng bộ tài liệu và xác minh push.

| Nhóm | Mức hỗ trợ hiện có | Kiểm chứng / giới hạn |
|---|---|---|
| Reverse engineering và đặc tả | Ảnh người dùng, Telegram Web observations, feature matrix, spec, flows, command/keyboard/API/state maps, rules và templates | Hành vi tham chiếu chưa thấy tiếp tục được ghi `UNKNOWN`; không suy diễn kết quả của nút nạp, refresh hoặc giao dịch. |
| Telegram bot, ngôn ngữ, catalog, nhóm và giỏ | Customer menu, VI/EN theo owner, tìm kiếm/phân trang, chi tiết/meta, BWD groups/assignments, persistent cart | MOCK_TESTED; checkout theo từng sản phẩm, không có bằng chứng/criterion yêu cầu invoice gộp nhiều SKU. Không có live bot trong phiên. |
| Checkout, Stars, order history, CSV | Mock VND, Stars invoice/payment handlers, owner-scoped history/detail/export | 209 tests pass. CSV UTF-8 BOM có điều kiện/ngưỡng và giới hạn; gửi qua Telegram chưa kiểm thử qua mạng. |
| Supplier purchase, worker, delivery queue | Adapter cho contract đã xác minh, idempotency, durable claims/queue, encrypted delivery payload, retry/reconciliation states | Fixture/transport mock; mua/giao thật và kết quả CanBoSo cần xác minh. Đơn không có mã supplier được giữ để đối soát thủ công, không tự replay. |
| Wallet, warranty, support, restock | Lịch sử theo owner, threaded tickets, warranty eligibility/history, opt-in inbox và delivery worker | MOCK_TESTED; BWD không giữ số dư nạp. Đổi email slot chuyển manual review do chưa có provider contract đã xác minh. |
| Reseller API và key management | API local/mock, bearer keys, pagination, idempotency, rate limits, rotate/revoke | Không có contract thanh toán reseller thật; server chỉ MOCK/loopback. |
| Telegram Admin và Web Dashboard | Allowlist, ticket/order/customer/reseller/stock/markup operations; dashboard categories, pricing, supplier health, payment/order reports, delivery/restock review, settings snapshot | Unit/HTTP tests pass. Local dashboard chưa deploy; không cho thay dữ liệu catalog supplier từ form. |
| Database/migrations/backup | SQLite component/version migrations, rollback, backup/restore | Migration/backup tests pass; PostgreSQL/Redis không phải acceptance criterion. |
| Docker, CI, hướng dẫn | Dockerfile, Compose, GitHub Actions, START_HERE và hướng dẫn cấu hình | Compose parse và source module closure pass; container chưa chạy, Docker Engine không bị thay đổi. |

Chi tiết đối chiếu theo source/test nằm tại [FEATURE_MATRIX.md](../docs/reverse-engineering/FEATURE_MATRIX.md) và [TEST_RESULTS.md](TEST_RESULTS.md). Không đánh đồng `LIVE_TEST_PENDING` với source đã được live-verify.
