# Bằng chứng quan sát bot tham chiếu

Nguồn TG: cây trợ năng của phiên Telegram Web mở đúng chat bot tham chiếu ngày 2026-12-10 theo giờ Asia/Bangkok. Bảng ghi nhãn chức năng và hành vi thấy được. Chi tiết đơn, số dư, dữ liệu tài khoản và thông tin xác thực được lược khỏi tài liệu.

| ID | Bề mặt hoặc thao tác | Quan sát |
|---|---|---|
| TG-01 | Tin nhập hàng trong chat | Có tên hàng, lượng tăng, tồn hiện tại, giá, giờ và nút Mua ngay. |
| TG-02 | `/start` | Bot gửi menu trong tin nhắn với Mua hàng, Hồ sơ, Lịch sử mua, Ví, Liên kết API, Hỗ trợ, Bảo hành và Ngôn ngữ. |
| TG-03 | Mua hàng | Có nhóm theo tên dịch vụ và nhóm khác. Nút từng sản phẩm có tên, giá rút gọn và tồn; danh mục có nút làm mới. |
| TG-04 | Chọn một sản phẩm | Có giá, tồn, mô tả và lời nhắc nhập số lượng trong khoảng hiển thị. Phiên khảo sát dừng trước bước nhập số lượng. |
| TG-05 | Lịch sử mua | Có nút chọn đơn và nút tải toàn bộ lịch sử bằng Excel. Tin nhắn nhắc mốc từ 11 đơn. Chưa mở đơn hoặc tải tệp. |
| TG-06 | Hỗ trợ | Có hướng dẫn liên hệ để tư vấn và bảo hành, cùng hướng dẫn dùng menu Bảo hành. |
| TG-07 | Bảo hành | Có Báo lỗi, Yêu cầu đổi email (slot) và Lịch sử bảo hành. Chưa gửi yêu cầu. |
| TG-08 | Ví | Có dòng số dư, nút Nạp vào ví và nút Cập nhật số dư. Chưa mở thao tác nạp hoặc cập nhật. |
| TG-09 | Ngôn ngữ | Có Tiếng Việt và English. Chưa đổi lựa chọn trong phiên khảo sát. |
| TG-10 | Hồ sơ | Có màn thông tin khách và tổng giá trị đã giao dịch. |

Nguồn IMG: ảnh chụp Telegram Web do người dùng gửi.

| ID | Bề mặt | Quan sát |
|---|---|---|
| IMG-01 | Bàn phím nhanh | Có Sản phẩm, Hỗ trợ, Ví, API và Bảo hành. |
| IMG-02 | Thẻ nhập hàng | Có lượng thêm, tồn hiện tại, giá, giờ và nút mua. |
| IMG-03 | Màn liên kết API | Dẫn tới Swagger CanBoSo, mô tả endpoint danh mục và endpoint mua từ ví. |

Phiên quan sát không thực hiện giao dịch. Telegram Explorer CLI trả `NotLoggedInError` vì máy thiếu Telegram API ID/hash; skill cấm agent tự chạy `login`. Danh sách công cụ phiên không có REA MCP nên không gọi REA. Các mục TG trên dựa vào cây trợ năng của tab Telegram Web, còn IMG dựa vào ảnh người dùng cung cấp.
