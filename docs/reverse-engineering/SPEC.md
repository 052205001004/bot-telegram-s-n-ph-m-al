# Đặc tả hành vi BWD Auto Shop

## Phạm vi

BWD là bot Telegram bán sản phẩm số với mẫu tin nhắn, dữ liệu, bảng giá, luồng mua và API đại lý riêng. [Bằng chứng](EVIDENCE.md) ghi nhận những gì đã thấy ở giao diện tham chiếu. [Ma trận tính năng](FEATURE_MATRIX.md) ghi mức hỗ trợ và dẫn kiểm thử của từng nhóm.

## Chế độ chạy

| Chế độ | Catalog | Checkout và giao |
|---|---|---|
| `MOCK` | Hàng mẫu trong SQLite | Xác nhận giá trị VND giả lập và giao mã demo. Có thể kiểm thử nghiệp vụ bằng fixtures, transport giả lập và DB tạm. |
| `STARS_TEST` | Hàng mẫu, DB sandbox | Hóa đơn XTR và dữ liệu giao demo trên đường chạy Telegram test. |
| `LIVE_READ_ONLY` | Dữ liệu CanBoSo làm mới vào SQLite | Khóa checkout. Hiển thị chỉ báo dữ liệu cũ nếu làm mới lỗi. |
| `LIVE_PURCHASE` | Dữ liệu CanBoSo làm mới vào SQLite | Đường chạy kích hoạt bằng cấu hình riêng, kiểm tra lại giá, tồn và tuổi dữ liệu trước khi chấp nhận hóa đơn. Hóa đơn XTR dẫn tới worker mua rồi giao qua Telegram. |

## Quy tắc nghiệp vụ

- Đăng ký và hồ sơ gắn với người gửi trong chat riêng. Đơn, giỏ, giao dịch, ticket, thông báo và tệp lịch sử được truy vấn theo chủ.
- Giá tham khảo VND mặc định cộng 13%, lợi nhuận tối thiểu 5.000 ₫, làm tròn lên bội 1.000 ₫. Quy tắc ghi theo SKU, kiểu hàng và toàn shop, với SKU ưu tiên cao nhất. Giá XTR tính theo tỷ lệ cấu hình.
- Sau xác nhận mock, worker có thể tiếp tục giao trên DB đã lưu. Với Stars, giao chỉ được lên lịch sau cập nhật thanh toán đã xác minh. Một giao dịch đã ghi nhận dùng lại kết quả khi Telegram gửi lại sự kiện.
- Worker mua lưu tác vụ trước khi gửi request rồi dùng mã đơn làm khóa idempotency. Nếu không rõ kết quả, đơn cần đối soát. Hàng đợi Telegram có bước nhận việc, gửi và lưu kết quả; đối soát trước khi thử lại lần gửi chưa rõ.
- Ví là trình xem giao dịch BWD. Telegram quản lý số dư Stars của khách.
- Ticket bảo hành cần đơn đã giao thuộc khách. Với đơn Stars, yêu cầu cần đơn đã gửi và chưa hoàn tiền. Một đơn chỉ có một ticket bảo hành đang mở.
- Người dùng phải đăng ký nhận thông báo nhập kho. Mỗi sự kiện tạo mục hộp thư riêng theo chủ. Gửi chủ động có cờ bật tắt riêng.
- API đại lý hỗ trợ kiểm thử local bằng khóa BWD và đơn mock. Xem [hợp đồng OpenAPI](../reseller-openapi.yaml).

## Mẫu tin nhắn BWD

| Màn | Dữ liệu hiển thị | Hành động kế tiếp |
|---|---|---|
| Chào mừng | Tên BWD và chỉ báo chế độ chỉ xem hoặc cửa hàng thử nghiệm theo bản chạy | Mở Danh mục hoặc mục khách hàng trên bàn phím |
| Chi tiết | Mã, tên, giá tham khảo, tồn | `/cart_set <mã> 1` |
| Giỏ | Mã, số lượng, giá tham khảo từng dòng | `/confirm_cart <mã>` hoặc `/cart_set <mã> 0` |
| Xác nhận mock | Tổng tiền VND thử | `/pay <mã đơn>` |
| Hóa đơn Stars | Nhãn hóa đơn và số XTR | Thanh toán bằng giao diện Telegram khi chế độ cho phép |
| Lịch sử | Mã đơn, tiền hoặc XTR, trạng thái | Chuyển trang hoặc xuất CSV trong chế độ có checkout |
| Hỗ trợ và bảo hành | Cách tạo yêu cầu, mã ticket và trạng thái | Theo dõi bằng `/tickets` |
| Nhập hàng | Sản phẩm, lượng thêm và tồn mới | Xem hoặc xác nhận mục hộp thư |

[Luồng khách hàng](USER_FLOWS.md) mô tả cách đi qua các màn. [START_HERE.md](../../START_HERE.md) có hướng dẫn chạy và đối soát.
