# BWD Auto Shop

Bản thử nghiệm chạy bằng Python 3.11 và SQLite. Dữ liệu danh mục, thanh toán và mã giao hàng đều là giả lập. Dùng PowerShell trong thư mục dự án:

    $env:BOT_TOKEN = '<token của bot thử nghiệm>'
    python shop.py

Trong chat riêng với bot, dùng /start, /catalog, /buy 1 2, lệnh /pay được trả về và /orders.

Kiểm thử local:

    python -m unittest -v

## Danh mục CanBoSo chỉ xem

Đặt SHOP_MODE=LIVE_READ_ONLY và cung cấp BOT_TOKEN, CANBOSO_API_KEY qua biến môi trường. Dùng /catalog 2 để chuyển trang và /search <tên> để tìm kiếm. Chế độ này khóa /buy và /pay. Mặc định SHOP_MODE=MOCK.

Hợp đồng GET products dùng query key theo tài liệu Swagger. Mã chỉ hiển thị giá VND, tập hợp sản phẩm trùng ID bị từ chối và tồn kho null được hiển thị là chưa rõ.
