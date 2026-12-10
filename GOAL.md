# BWD Auto Shop V6

Trạng thái hiện tại: SOURCE_CODE_COMPLETE = TRUE.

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

- Goal Mode: hoàn tất sau khi push checkpoint cuối và đối chiếu SHA remote.
- `SOURCE_CODE_COMPLETE = TRUE`: acceptance audit không còn implementation task độc lập khả thi trong phạm vi source-first.
- Source đã push trên `main` tại `820beb0ba8e767c45f87f8d94b24f68e0ec4498d`; `origin/main` trùng SHA.
- Tài liệu, Feature Matrix, evidence, spec, flow và handoff đã push tại checkpoint docs `8bc0b01ddfcd6e4c1f7f026553e12946416ade1e`; `origin/main` khớp sau push.
- Hồi quy source: **209/209 đạt** (`.venv\Scripts\python.exe -m unittest -q`); `git diff --check`, `py_compile` và `docker compose config --quiet` đạt.
- Commit `820beb0` hoàn thiện nhóm danh mục/giá Dashboard, health snapshot nhà cung cấp, phân trang API/ledger, retry warranty slot có idempotency, dịch lỗi VI/EN, chấp nhận category ID 19 chữ số hợp lệ và nhãn refund chính xác ở chi tiết đơn.
- Đã review độc lập acceptance criteria, Feature Matrix, Dashboard, pricing, category mapping, warranty, reseller API và luồng VI/EN. Các lỗi cuối đã sửa/test trước commit source.
- Đã rà hành vi Telegram Web ở mức giao diện người dùng có thể quan sát (TG-01..TG-13). Những hành động có thể mua, nạp hoặc thay đổi trạng thái không được kích hoạt; trạng thái còn lại được ghi `UNKNOWN`.
- Không thay đổi acceptance criteria. Chưa thực hiện live bot, giao dịch, API nhà cung cấp có xác thực, Docker Engine hoặc deploy theo phạm vi hiện hành.
- Không còn task implementation độc lập khả thi. Các phần cần credential/provider contract hoặc kiểm thử live được đánh dấu `LIVE_TEST_PENDING`; source mock/offline tương ứng đã được triển khai và kiểm tra tối đa theo contract đã xác minh.
