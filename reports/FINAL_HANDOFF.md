# Trạng thái BWD Auto Shop

- COMPLETED: Khảo sát ba ảnh, công thức giá, danh mục mẫu, tạo đơn, xác nhận thanh toán và giao mã giả lập, xem đơn theo chủ sở hữu.
- MOCK_TESTED: Ba bài kiểm thử Python pass, gồm cạnh tranh tồn kho và xác nhận lại cùng đơn.
- PENDING: Xác minh hợp đồng CanBoSo, đồng bộ nguồn hàng, hỗ trợ và bảo hành, API đại lý, quản trị, worker, PostgreSQL, Redis và triển khai Docker.
- PENDING: BotFather, owner ID, token, thao tác Telegram trực tiếp và smoke test.
- BLOCKED: Docker CLI có sẵn nhưng Docker Engine chưa phản hồi qua pipe dockerDesktopLinuxEngine.

## V4

- Đã push baseline lên origin/main.
- Đã đọc hợp đồng GET products từ Swagger và tích hợp danh mục chỉ xem với tìm kiếm, phân trang.
- Chưa xác minh GET có xác thực vì không có CANBOSO_API_KEY trong biến môi trường hoặc .env.
- Phiên hiện tại không cung cấp tool REA hoặc Telegram riêng. Chrome có tab Telegram Web. Chưa tạo bot mới, chưa xác minh owner ID.
- Docker Desktop Linux Engine chưa phản hồi.

## V5
- Đã triển khai tài khoản khách và ticket hỗ trợ/bảo hành, với kiểm tra quyền trên đơn đã giao.
- Đã thêm CI, Dockerfile, Compose và START_HERE. SQLite vẫn là kho dữ liệu hiện tại.
- Chưa dùng REA MCP do phiên không có tool. Chưa tương tác trực tiếp với bot tham chiếu.
- Còn thiếu Stars, worker mua và giao thật, ví, API đại lý, dashboard, Telegram admin, thông báo nhập hàng và migration có phiên bản.
