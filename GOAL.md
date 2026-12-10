# BWD Auto Shop V6

Trạng thái hiện tại: SOURCE_CODE_COMPLETE = FALSE.

SOURCE_CODE_COMPLETE = TRUE khi tất cả điều kiện sau được đáp ứng:

- Hoàn thành tối đa việc khảo sát hành vi hợp lệ của bot tham chiếu.
- Có đầy đủ đặc tả chức năng.
- Có Feature Matrix.
- Có Telegram Bot implementation.
- Có toàn bộ customer menus.
- Có product catalog.
- Có pricing engine.
- Có checkout.
- Có payment service.
- Có Telegram Stars implementation.
- Có supplier purchase adapter cho contract đã xác minh.
- Có order state machine.
- Có durable fulfillment worker.
- Có Telegram delivery queue.
- Có order history.
- Có wallet và transaction history phù hợp.
- Có restock notifications.
- Có warranty management.
- Có support tickets.
- Có reseller API.
- Có API key management.
- Có Telegram Admin Panel.
- Có Web Admin Dashboard.
- Có database models.
- Có versioned migrations.
- Có Docker configuration.
- Có automated tests.
- Có GitHub Actions.
- Có START_HERE.md.
- Có HANDOFF.md.
- Có hướng dẫn kích hoạt live.
- Tất cả kiểm thử khả thi đã được thực hiện.
- Toàn bộ source code khả thi đã được commit và push lên GitHub.
- Không còn task implementation độc lập khả thi chưa thực hiện.

Không thay đổi tiêu chí hoàn thành chỉ để kết thúc sớm.

Các chức năng cần credential hoặc kiểm thử live được phép đánh dấu LIVE_TEST_PENDING, nhưng source code tương ứng vẫn phải được triển khai tối đa.

## Checkpoint — 2026-12-10

- Goal Mode: `active`; đang hoàn tất shipping và kiểm tra cuối của tài liệu.
- `SOURCE_CODE_COMPLETE = FALSE` cho đến khi tài liệu đồng bộ được push và xác minh đầy đủ.
- Source đã push trên `main` tại `820beb0ba8e767c45f87f8d94b24f68e0ec4498d`; `origin/main` trùng SHA.
- Hồi quy source: **209/209 đạt** (`.venv\Scripts\python.exe -m unittest -q`); `git diff --check`, `py_compile` và `docker compose config --quiet` đạt.
- Commit `820beb0` hoàn thiện nhóm danh mục/giá Dashboard, health snapshot nhà cung cấp, phân trang API/ledger, retry warranty slot có idempotency, dịch lỗi VI/EN, chấp nhận category ID 19 chữ số hợp lệ và nhãn refund chính xác ở chi tiết đơn.
- Đã review độc lập Feature Matrix, Dashboard, pricing, category mapping, warranty và luồng VI/EN. Hai review cuối đã phát hiện và các sửa lỗi liên quan nằm trong commit này.
- Không thay đổi acceptance criteria. Chưa thực hiện live bot, giao dịch, API nhà cung cấp có xác thực, Docker Engine hoặc deploy theo phạm vi hiện hành.
- Còn lại trong checkpoint này: kiểm tra liên kết/diff và nội dung docs, commit/push tài liệu, đối chiếu remote SHA, rồi ghi nhận exit predicate.
