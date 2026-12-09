# Bắt đầu với BWD Auto Shop

Mã nguồn và commit mới nhất: https://github.com/052205001004/bot-telegram-s-n-ph-m-al/commits/main/

Chạy kiểm thử không cần token: `python -m unittest -v`.

Khi sẵn sàng thử trên Telegram, tạo bot qua @BotFather và đặt BOT_TOKEN cho tiến trình trên máy local. Đặt SHOP_MODE=LIVE_READ_ONLY và CANBOSO_API_KEY để thử danh mục thật. Chế độ này khóa lệnh mua và xác nhận thanh toán. Chạy `python shop.py` rồi gửi /start và /catalog trong chat riêng. SQLite tự tạo schema và lưu dữ liệu theo SHOP_DB.

Với Docker, sao chép .env.example thành .env, điền cấu hình local rồi chạy `docker compose up --build`. Compose dùng volume riêng cho SQLite. Chưa kiểm thử container thực tế. Chưa có dashboard, quyền admin hay chế độ LIVE_PURCHASE có thể kích hoạt.
