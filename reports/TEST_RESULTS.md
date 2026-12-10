# BWD Auto Shop — kết quả kiểm thử

Ngày chạy: 2026-12-10, Asia/Bangkok. Source commit: `820beb0ba8e767c45f87f8d94b24f68e0ec4498d`.

## Hồi quy

- Lệnh: `.venv\Scripts\python.exe -m unittest -q`
- Kết quả: **209 tests, OK**.
- `py_compile` trên 18 module Python đã đổi/thêm: đạt.
- `git diff --check`: đạt trên source trước commit.
- `docker compose config --quiet`: đạt; chỉ parse cấu hình, không khởi động Engine/container.
- `test_docker_config` nằm trong hồi quy đầy đủ và kiểm tra Dockerfile/Compose bằng cấu hình tĩnh.
- `origin/main` tại lần kiểm tra source trùng SHA với commit trên.

Kiểm thử chạy bằng SQLite tạm, fixtures và transport giả. Bao gồm luồng mock thanh toán/giao hàng, xác nhận lặp, retry an toàn và trạng thái cần đối soát; API reseller; Dashboard/Telegram Admin; warranty; thông báo tồn kho; VI/EN; phân trang/tìm kiếm nhóm; pricing; migrations; backup/restore; Docker module closure. Không khởi chạy bot, không gọi Telegram/CanBoSo có xác thực, không thực hiện giao dịch, mua hàng hay gửi thông báo thật.

## Phạm vi chưa kiểm thử live

Telegram bot thật, CanBoSo API có xác thực, mua/giao sản phẩm, gửi CSV qua Telegram, Docker Engine/container và deployment chưa được xác minh. Việc tra cứu chính xác đơn CanBoSo chỉ có thể dùng mã nhà cung cấp đã biết; trạng thái mua không rõ được giữ để đối soát thủ công. Các phần này vẫn `LIVE_TEST_PENDING` hoặc cần provider contract đã xác minh.
