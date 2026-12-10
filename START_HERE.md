# Bắt đầu với BWD Auto Shop

Mã nguồn và commit mới nhất: https://github.com/052205001004/bot-telegram-s-n-ph-m-al/commits/main/

Chạy kiểm thử không cần token: `python -m unittest -v`.

Khi sẵn sàng thử trên Telegram, tạo bot qua @BotFather và đặt BOT_TOKEN cho tiến trình trên máy local. Đặt SHOP_MODE=LIVE_READ_ONLY và CANBOSO_API_KEY để thử danh mục thật. Chế độ này khóa lệnh mua và xác nhận thanh toán. Chạy `python shop.py` rồi gửi /start và /catalog trong chat riêng. SQLite tự tạo schema và lưu dữ liệu theo SHOP_DB.

Với Docker, sao chép .env.example thành .env, điền cấu hình local rồi chạy `docker compose up --build`. Compose dùng volume riêng cho SQLite. Chưa kiểm thử container thực tế. Chưa có dashboard, quyền admin hay chế độ LIVE_PURCHASE có thể kích hoạt.

## Worker giả lập
Chạy `python worker.py` trong chế độ MOCK để tiếp tục các đơn đã xác nhận được lưu trong SQLite. Worker và bot phải dùng cùng SHOP_DB. Lệnh /pay vẫn trả mã ngay khi xử lý thành công. Xác nhận lại hoặc chạy lại worker dùng mã cũ và không trừ kho lần nữa.

## Quản trị và API local
- Web quản trị: đặt ADMIN_PASSWORD, chạy `python admin_web.py` và mở http://127.0.0.1:8765/ bằng tài khoản admin.
- API đại lý mock: chạy `python reseller.py issue <label>` để tạo khóa, sau đó `python reseller.py serve` trên http://127.0.0.1:8081. Dùng cùng SHOP_DB với bot. POST tạo đơn chờ xử lý.
- Trong bot MOCK, menu Thông báo mở hộp thư nhập hàng theo đăng ký.

## Cài phụ thuộc cho triển khai local
Tạo môi trường Python bằng `python -m venv .venv`, sau đó chạy ` .venv\Scripts\python.exe -m pip install -r requirements.txt` và dùng Python trong môi trường này để chạy tests. Module Stars nhận khóa mã hóa AES riêng qua constructor. Luồng chạy thật chưa được nối cấu hình khóa.

## Thử Stars trong môi trường test của Telegram
`SHOP_MODE=STARS_TEST` dùng Telegram endpoint `/test`, token riêng `TELEGRAM_TEST_BOT_TOKEN`, DB riêng `STARS_TEST_DB` (mặc định stars-test.sqlite) và khóa 32 byte dạng hex trong `STARS_TEST_DELIVERY_KEY`. Đặt `STARS_TEST_UNIT_PRICE` nếu muốn đổi giá demo mặc định 10 test Stars. Chỉ dùng DB sandbox. Chạy `python shop.py` với Python đã cài phụ thuộc và gửi `/buy 1 2`. Adapter sandbox luôn tạo mã mẫu.

Trong STARS_TEST, /orders hiển thị lịch sử XTR và trạng thái gửi của khách. Nếu đơn dừng ở SENDING hoặc NEEDS_REVIEW, dừng bot để không có người gửi cạnh tranh, đối chiếu chat thử nghiệm rồi dùng `python review_delivery.py <mã đơn> confirm-sent "<tham chiếu>"` nếu đã giao. Chỉ dùng `retry` sau khi xác minh chưa giao. Ghi tham chiếu ngắn, tránh nội dung giao hàng hoặc thông tin xác thực.

Trong STARS_TEST, có thể cấu hình `STARS_TEST_ADMIN_IDS` bằng danh sách ID Telegram thử nghiệm, phân cách bằng dấu phẩy. Lệnh `/refund <mã đơn> <lý do>` dành cho admin và chỉ áp dụng trước khi worker bắt đầu mua hoặc giao. Nếu kết quả không rõ, đơn được giữ để đối soát. Không tự gọi lại.

## Đối soát CanBoSo
Sau khi có cấu hình live hợp lệ, `python review_purchase.py <mã đơn BWD>` đọc trạng thái theo mã CanBoSo đã lưu và ghi nhật ký. API tra cứu không trả dữ liệu giao. Đơn timeout chưa có mã CanBoSo cần đối chiếu thủ công với nhà cung cấp, không mua lại chỉ vì thiếu mã.

## Quản trị Telegram
Khai báo ADMIN_IDS với các ID số cách nhau bằng dấu phẩy rồi dùng /admin trong chat riêng. Có xem danh sách yêu cầu, đóng ticket và xem danh mục. Trong MOCK, /admin_stock cập nhật kho mẫu và ghi nhật ký.

Quy tắc giá CanBoSo: admin dùng `/admin_markup shop * 1300`, `/admin_markup kind account 1500` hoặc `/admin_markup sku <SKU> 1700`. 100 điểm cơ bản bằng 1%. Quy tắc SKU ưu tiên hơn nhóm loại hàng rồi mới đến toàn shop. Catalog áp dụng cùng công thức với báo giá và hóa đơn cũ bị từ chối nếu giá thay đổi.

Dashboard local có biểu mẫu Quy tắc giá dùng cùng dữ liệu với bot. Với sản phẩm thử nghiệm ID 1, chọn SKU và nhập `mock:1`. Quy tắc áp dụng cho đơn mới, giá đã lưu ở đơn cũ vẫn giữ nguyên.

Thông báo gửi chủ động cho hàng mock mặc định tắt. Khi dùng bot thử nghiệm riêng, `MOCK_RESTOCK_PUSH=1` cho phép worker gửi thông báo đến khách đã đăng ký qua /subscribe. Nếu hủy đăng ký trước khi worker lấy thông báo, lượt gửi bị hủy. Timeout chuyển sang đối soát và không tự gửi lại.

Danh mục CanBoSo có ID sản phẩm để dùng với /subscribe. Inbox nhập hàng dùng được trong chế độ đọc và mua. Đặt `LIVE_RESTOCK_PUSH=1` nếu muốn gửi thông báo tới người đã đăng ký; mặc định chỉ hiện trong inbox.

## Sao lưu và khôi phục SQLite
- Sao lưu: `./scripts/backup.ps1 -Source shop.sqlite -Destination bwd-backup.sqlite`. Trên Unix dùng `sh scripts/backup.sh shop.sqlite bwd-backup.sqlite`.
- Khôi phục thử sang tệp mới: `./scripts/backup.ps1 -Source bwd-backup.sqlite -Destination bwd-restored.sqlite`. Xác minh đơn và cấu hình trước khi chuyển SHOP_DB hoặc LIVE_SHOP_DB. Dừng tiến trình trước khi đổi đường dẫn DB.
- Bản sao được kiểm tra tính toàn vẹn và khóa ngoại. Tệp đã tồn tại không bị ghi đè. Thư mục đích cần hỗ trợ hard link, ví dụ NTFS. Giữ bản sao và khóa mã hóa live ở nơi có quyền truy cập phù hợp.
- Script khởi động local: `./scripts/start.ps1` hoặc `sh scripts/start.sh`, sau khi đặt các biến môi trường cần dùng.

## Chi tiết và giỏ hàng
Dùng `/product <mã>`, `/cart_set <mã> <số lượng>` và `/cart`. `/confirm_cart <mã>` đặt từng sản phẩm bằng số lượng đã lưu và kiểm tra lại tồn kho. LIVE_READ_ONLY chỉ xem. Giỏ mock, sandbox và CanBoSo có vùng dữ liệu riêng.

Đại lý có thể xác nhận đơn mock qua `POST /api/v1/orders/<mã>/mock-confirm` với Bearer key, gửi JSON có `total_vnd` đúng số tiền của đơn. Phản hồi chứa `mock_delivery`. Gọi lại cùng đơn không trừ kho lần nữa. Lệnh này chỉ dùng với API mock.

Dashboard local trong MOCK có mục Sản phẩm giả lập. ID 0 tạo mới; nhập ID hiện có để chỉnh tên, giá vốn và tồn. Tăng tồn tạo thông báo cho khách đã đăng ký. Đơn trước khi chỉnh giá giữ tổng tiền cũ.
