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
| TG-08 | Ví | Có dòng số dư, nút Nạp vào ví và nút Cập nhật số dư. Quan sát bổ sung qua Telegram Web ngày 2026-12-10 xác nhận các control này; không mở thao tác và không ghi lại giá trị số dư. Luồng nạp/cập nhật vẫn chưa được khảo sát. |
| TG-09 | Ngôn ngữ | Có Tiếng Việt và English. Chưa đổi lựa chọn trong phiên khảo sát. |
| TG-10 | Hồ sơ | Có màn thông tin khách và tổng giá trị đã giao dịch. |

Nguồn IMG: ảnh chụp Telegram Web do người dùng gửi.

| ID | Bề mặt | Quan sát |
|---|---|---|
| IMG-01 | Bàn phím nhanh | Có Sản phẩm, Hỗ trợ, Ví, API và Bảo hành. |
| IMG-02 | Thẻ nhập hàng | Có lượng thêm, tồn hiện tại, giá, giờ và nút mua. |
| IMG-03 | Màn liên kết API | Dẫn tới Swagger CanBoSo, mô tả endpoint danh mục và endpoint mua từ ví. |

Phiên quan sát không thực hiện giao dịch. Telegram Explorer CLI trả `NotLoggedInError` vì máy thiếu Telegram API ID/hash; skill cấm agent tự chạy `login`. Danh sách công cụ phiên không có REA MCP nên không gọi REA. Các mục TG trên dựa vào cây trợ năng của tab Telegram Web, còn IMG dựa vào ảnh người dùng cung cấp.

## Ghi chú phiên khảo sát bổ sung — 2026-12-10

Lượt đầu không gắn được Chrome debugger. Sau đó đã dùng CUA native để đọc cửa sổ Chrome đang mở đúng chat bot; cây trợ năng và màn hình xác nhận các thao tác chỉ xem:

| ID | Bề mặt hoặc thao tác | Quan sát |
|---|---|---|
| TG-11 | Chọn Sản phẩm | Bot gửi lời chào và hướng dẫn chọn sản phẩm, rồi hiển thị nhiều nút nhóm dịch vụ, nút sản phẩm có giá/tồn rút gọn và nút Cập nhật sản phẩm. Không chọn sản phẩm hoặc làm mới. |
| TG-12 | Chọn Hỗ trợ | Bot hiển thị kênh hỗ trợ nhanh, liên hệ quản trị viên để tư vấn/hợp tác/bảo hành, và hướng dẫn gửi bảo hành từ menu bot. Không mở chat liên hệ hoặc tạo ticket. |
| TG-13 | Chọn Ví | Bot hiển thị một dòng số dư cùng nút Nạp vào ví và Cập nhật số dư. Chỉ mở màn menu; không chọn hai nút, không ghi số dư và không tạo giao dịch. |

Không ghi lại số dư, tên người dùng, lịch sử mua, API key hoặc dữ liệu giao hàng hiển thị trong phiên. Không bấm nút mua, nạp ví, API hay bảo hành. Không thực hiện giao dịch.

Kiểm tra công cụ trong phiên: `tg-skill` doctor báo bot mode chưa cấu hình token và account mode thiếu thư viện Telethon; không đăng nhập hoặc cài thư viện. Danh sách MCP hiện hành không có REA MCP. Telegram Web native của Chrome đã đọc được hai màn trên; Telegram Explorer không được dùng để gửi hoặc đọc chat trong lượt này.
