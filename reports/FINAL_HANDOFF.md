# BWD Auto Shop — bàn giao source

**Trạng thái:** source implementation và acceptance audit khả thi đã hoàn tất; tài liệu cuối được đưa vào cùng đợt shipping này.

- Repository: https://github.com/052205001004/bot-telegram-s-n-ph-m-al
- Branch: `main`
- Source commit: `820beb0ba8e767c45f87f8d94b24f68e0ec4498d`
- Regression: 209/209 tests; `py_compile`, `git diff --check`, Docker static checks đạt.
- Goal Mode: active cho tới khi tài liệu được push và remote SHA đối chiếu.
- Handoff checklist: GOAL/TASKS/HANDOFF/PROGRESS/START_HERE, reverse-engineering Feature Matrix, evidence/spec/flows, test results và feature completion được đồng bộ với source.

## Đã có trong source

Customer menu VI/EN, catalog/search/category groups, product detail, cart với checkout từng dòng, mock VND và Stars paths, order history/detail/CSV, wallet transaction history, support/warranty, restock, reseller mock API, Telegram Admin, Dashboard local, SQLite migrations/backup, CI và Docker configuration. Source mock/fixture tests bao phủ các luồng khả thi trong môi trường này.

## Giới hạn đã xác minh

- Chưa tạo bot hoặc dùng Bot Token/API key thật; chưa gọi Telegram/CanBoSo có xác thực, nạp tiền, mua/giao thật, deploy hay chạy container.
- Tham chiếu Telegram Web được khảo sát theo giao diện người dùng có thể quan sát; trạng thái sau các control chưa bấm còn `UNKNOWN`.
- Reseller API là mock-only. Slot email change yêu cầu provider API chưa có contract xác minh nên được chuyển manual review.
- CanBoSo exact-order lookup cần mã supplier đã biết; không replay khi trạng thái mua chưa rõ. Đây là giới hạn an toàn của provider contract, không được che bằng suy đoán.
- Giỏ cho phép nhiều dòng nhưng checkout từng dòng; chưa có acceptance criterion/bằng chứng tham chiếu yêu cầu hóa đơn gộp SKU.
- Docker source/config được kiểm tra tĩnh; không sửa Docker Engine và không deploy theo phạm vi.

## Tiếp nhận

Đọc [START_HERE.md](../START_HERE.md), [GOAL.md](../GOAL.md), [TASKS.md](../TASKS.md) và [TEST_RESULTS.md](TEST_RESULTS.md). Không có thao tác live nào cần để chạy kiểm thử offline.
