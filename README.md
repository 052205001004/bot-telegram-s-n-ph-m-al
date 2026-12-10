# LHBAppPremiumAI Shop (source lineage: BWD Auto Shop)

**Mọi ứng dụng Premium – Một nơi duy nhất.**

**All Your Premium Apps in One Place.**

Bản thử nghiệm chạy bằng Python 3.11 và SQLite. Dữ liệu danh mục, thanh toán và mã giao hàng đều là giả lập. Dùng PowerShell trong thư mục dự án:

    $env:BOT_TOKEN = '<token của bot thử nghiệm>'
    python shop.py

Trong chat riêng với bot, dùng /start, /catalog, /buy 1 2, lệnh /pay được trả về và /orders.

Kiểm thử local:

    python -m unittest -v

## Danh mục CanBoSo chỉ xem

Đặt SHOP_MODE=LIVE_READ_ONLY và cung cấp BOT_TOKEN, CANBOSO_API_KEY qua biến môi trường. Dùng /catalog 2 để chuyển trang và /search <tên> để tìm kiếm. Chế độ này khóa /buy và /pay. Mặc định SHOP_MODE=MOCK.

Hợp đồng GET products dùng query key theo tài liệu Swagger. Mã chỉ hiển thị giá VND, tập hợp sản phẩm trùng ID bị từ chối và tồn kho null được hiển thị là chưa rõ.

## Kho license nội bộ (chỉ MOCK)

Kho mã nội bộ chỉ được bật trong `SHOP_MODE=MOCK`; nó không thay đổi luồng thanh toán hoặc mua LIVE_PURCHASE. Tạo khóa AES-GCM 32 byte bằng PowerShell, lưu an toàn rồi cấu hình biến môi trường `INTERNAL_INVENTORY_KEY` dạng 64 ký tự hex cho bot, worker và admin web:

    $env:INTERNAL_INVENTORY_KEY = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))

Khởi động lại các tiến trình sau khi cấu hình. Mở `http://127.0.0.1:8765/internal-inventory`, chọn sản phẩm có tồn kho 0 để gán vào kho mã, sau đó nhập mỗi license trên một dòng. Các license và nội dung giao được mã hóa trong SQLite; khóa cần được sao lưu riêng và phải khôi phục cùng database. Nếu mất khóa, nội dung đã nhập không thể giải mã. Không dùng chức năng này làm bằng chứng kiểm thử payment hoặc giao hàng live.
