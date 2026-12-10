# BWD Auto Shop — bàn giao hoàn tất source

**Trạng thái:** `SOURCE_CODE_COMPLETE = TRUE`; acceptance audit không tìm thấy implementation task độc lập khả thi còn lại trong phạm vi source-first.

- Repository: https://github.com/052205001004/bot-telegram-s-n-ph-m-al
- Branch: `main`
- Source implementation commit: `820beb0ba8e767c45f87f8d94b24f68e0ec4498d`
- Tài liệu/handoff checkpoint đã push: `8bc0b01ddfcd6e4c1f7f026553e12946416ade1e`; remote được đối chiếu sau push.
- Regression trên source: 209/209 tests; `py_compile`, `git diff --check`, Docker static checks đạt.
- Goal Mode được đánh dấu complete sau khi push lần cuối và đối chiếu `origin/main`.

## Đã có trong source

Customer menu VI/EN, catalog/search/category groups, product detail, cart với checkout từng dòng, mock VND và Stars paths, order history/detail/CSV, wallet transaction history, support/warranty, restock, reseller mock API, Telegram Admin, Dashboard local, SQLite migrations/backup, CI và Docker configuration. Source mock/fixture tests bao phủ các luồng khả thi trong môi trường này.

## Giới hạn đã xác minh

- Chưa tạo bot hoặc dùng Bot Token/API key thật; chưa gọi Telegram/CanBoSo có xác thực, nạp tiền, mua/giao thật, deploy hay chạy container.
- Telegram Web được khảo sát theo giao diện người dùng có thể quan sát; không kích hoạt nút nạp/mua hoặc hành động làm đổi trạng thái. Các kết quả chưa thấy vẫn `UNKNOWN`.
- Reseller API là mock-only. Slot email change được chuyển manual review do chưa có provider contract đã xác minh.
- CanBoSo exact-order lookup cần mã supplier đã biết; trạng thái mua không rõ không được tự replay.
- Giỏ có thể chứa nhiều dòng nhưng checkout từng dòng; không có acceptance criterion/bằng chứng tham chiếu yêu cầu hóa đơn gộp SKU.
- Docker source/config được kiểm tra tĩnh; không sửa Docker Engine, không deploy theo phạm vi.

## Tiếp nhận

Đọc [START_HERE.md](../START_HERE.md), [GOAL.md](../GOAL.md), [TASKS.md](../TASKS.md) và [TEST_RESULTS.md](TEST_RESULTS.md). Kiểm thử offline không cần Bot Token hoặc API key.
