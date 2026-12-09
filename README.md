# BWD Auto Shop

Bản thử nghiệm chạy bằng Python 3.11 và SQLite. Dữ liệu danh mục, thanh toán và mã giao hàng đều là giả lập. Dùng PowerShell trong thư mục dự án:

    $env:BOT_TOKEN = '<token của bot thử nghiệm>'
    python shop.py

Trong chat riêng với bot, dùng /start, /catalog, /buy 1 2, lệnh /pay được trả về và /orders.

Kiểm thử local:

    python -m unittest -v
