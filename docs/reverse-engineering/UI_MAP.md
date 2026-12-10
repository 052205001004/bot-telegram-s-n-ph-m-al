# Sơ đồ giao diện bot tham chiếu

| Màn | Điểm vào quan sát được | Nội dung hoặc điều khiển | Bằng chứng |
|---|---|---|---|
| Menu trong tin nhắn | `/start` | Mua hàng, Hồ sơ, Lịch sử mua, Ví, Liên kết API, Hỗ trợ, Bảo hành, Ngôn ngữ | TG-02 |
| Bàn phím nhanh | Chat riêng | Sản phẩm, Hỗ trợ, Ví, API, Bảo hành | IMG-01 |
| Danh mục | Mua hàng | Nhóm tên dịch vụ, nhóm khác, giá và tồn trên nút sản phẩm, làm mới | TG-03 |
| Chi tiết | Nút sản phẩm | Giá, tồn, mô tả và lời nhắc nhập số lượng | TG-04 |
| Hồ sơ | Hồ sơ | Thông tin khách và tổng giao dịch | TG-10 |
| Lịch sử | Lịch sử mua | Nút chọn đơn, hướng dẫn và nút tải Excel | TG-05 |
| Ví | Ví | Dòng số dư, nút nạp và cập nhật số dư; hành vi sau khi bấm chưa biết | TG-08, TG-13 |
| API | Liên kết API hoặc API | Liên kết Swagger và đường dẫn API được công bố | IMG-03 |
| Hỗ trợ | Hỗ trợ | Hướng dẫn liên hệ và vào Bảo hành | TG-06 |
| Bảo hành | Bảo hành | Báo lỗi, đổi email theo slot, lịch sử | TG-07 |
| Ngôn ngữ | Ngôn ngữ | Tiếng Việt và English | TG-09 |
| Nhập hàng | Tin bot trong chat | Tên, số lượng thêm, tồn, giá, giờ và nút Mua ngay | TG-01 |

Xem [nguồn quan sát](EVIDENCE.md) và [luồng BWD](USER_FLOWS.md).

## Giao diện BWD theo source

Các control dưới đây là thiết kế BWD ở commit đối chiếu, không phải callback được suy ra từ bot tham chiếu.

| Màn BWD | Controls / nội dung | Bảo vệ / giới hạn | Bằng chứng source và test |
|---|---|---|---|
| Main reply keyboard | Danh mục, đơn, hỗ trợ, bảo hành, tài khoản, ví, giỏ, API, ngôn ngữ; thông báo nhập kho được thêm khi bật module. Labels có VI/EN. | Lựa chọn ngôn ngữ lưu theo Telegram owner. | [bot_locale.py](../../bot_locale.py), [test_bot_locale.py](../../test_bot_locale.py) |
| Catalog | Một nút cho từng sản phẩm trong trang; trang hiển thị tối đa tám dòng. | Callback xác thực private chat và product ID. | [telegram_ui.py](../../telegram_ui.py), [test_telegram_ui.py](../../test_telegram_ui.py) |
| Product detail | Thông tin giá/tồn; metadata mô tả, thời hạn và chính sách bảo hành nếu operator đã nhập. Nút tăng/giảm, thêm vào giỏ, mua ngay. | Không có nút mua nếu read-only, hết/không rõ tồn hoặc loại hàng không hỗ trợ. Supplier catalog không cung cấp description/duration/warranty fields. | [telegram_ui.py](../../telegram_ui.py), [product_details.py](../../product_details.py), [test_bot_locale.py](../../test_bot_locale.py) |
| Cart | Từng sản phẩm có điều khiển tăng/giảm số lượng, xóa và nút mua dòng đó. Sản phẩm không còn trong catalog vẫn có thể xóa. | Callback kiểm tra owner, message ID, giới hạn số lượng, tồn và mode; read-only không cho sửa giỏ qua callback. Tap mua lặp dùng checkout claim theo owner/message/product và dùng lại invoice/response đã lưu. Checkout được tạo theo từng sản phẩm; chưa có hóa đơn gộp nhiều SKU vì chưa có acceptance criterion hoặc bằng chứng tham chiếu yêu cầu luồng đó. | [telegram_ui.py](../../telegram_ui.py), [cart.py](../../cart.py), [test_telegram_ui.py](../../test_telegram_ui.py) |
| Support thread | `/faq`, `/support`, `/ticket`, `/ticket_reply`; customer reads initial body and status plus recent messages, then can add text while ticket is OPEN. | Owner-scoped; reply body 1–500 characters; closed tickets reject new replies. Admin message and audit record are atomic. | [care.py](../../care.py), [test_care.py](../../test_care.py), [test_telegram_admin.py](../../test_telegram_admin.py) |
| Lịch sử và chi tiết đơn | `/orders` hiển thị lịch sử theo `MOCK` hoặc Stars mode; `/order <id>` hiển thị mã, sản phẩm, số lượng, tiền, đơn vị và trạng thái. | Truy vấn theo owner. Stars history tách khỏi đơn mock. | [stars_sandbox.py](../../stars_sandbox.py), [order_export.py](../../order_export.py), [test_bot_locale.py](../../test_bot_locale.py) |
| BWD restock message | Nội dung event và nút mua khi checkout được bật. | Callback riêng có claim bền vững; bị khóa nếu read-only hoặc push action không hợp lệ. | [restock.py](../../restock.py), [supplier_restock.py](../../supplier_restock.py), [test_restock.py](../../test_restock.py) |
| Admin dashboard ticket table | Recent ticket body/status, latest conversation messages, reply and close forms for open tickets. | Displays max 100 recent tickets, max two latest messages per ticket and 200 messages total; reports older count. Reply and audit share a transaction. | [admin_web.py](../../admin_web.py), [care.py](../../care.py), [test_admin_web.py](../../test_admin_web.py), [test_care.py](../../test_care.py) |

Callback handler trả lời query trước khi thực hiện hành động, từ chối group/non-owner chat và kiểm tra cấu trúc/giá trị ID. Checkout callback lưu kết quả để callback gửi lặp không tạo đơn thứ hai. Kiểm tra tích hợp checkout và history ở cả `STARS_TEST` lẫn `LIVE_PURCHASE` có trong [test_bot_locale.py](../../test_bot_locale.py); các tương tác inline được kiểm tra ở [test_telegram_ui.py](../../test_telegram_ui.py). Danh sách chi tiết, giới hạn bản dịch và CSV xem [ma trận tính năng](FEATURE_MATRIX.md) và [đặc tả](SPEC.md).
