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

Trong `STARS_TEST` và `LIVE_PURCHASE`, `shop.main` chuyển `/buy`, `/orders` và cập nhật thanh toán qua handler Stars. `LIVE_PURCHASE` dùng `LiveCommerce`, kế thừa điều hướng Stars nhưng tạo quote và giao dịch nhà cung cấp qua các adapter riêng. Luồng `/buy` và `/orders` đã có kiểm thử tích hợp qua `main` với transport giả lập; kiểm thử này không gọi Telegram hoặc CanBoSo thật.

## Quy tắc nghiệp vụ

- Đăng ký và hồ sơ gắn với người gửi trong chat riêng. Đơn, giỏ, giao dịch, ticket, thông báo và tệp lịch sử được truy vấn theo chủ.
- Giá tham khảo VND mặc định cộng 13%, lợi nhuận tối thiểu 5.000 ₫, làm tròn lên bội 1.000 ₫. Quy tắc ghi theo SKU, nhóm BWD, kiểu hàng và toàn shop, ưu tiên SKU > nhóm > kiểu hàng > shop. Giá XTR tính theo tỷ lệ cấu hình.
- Sau xác nhận mock, worker có thể tiếp tục giao trên DB đã lưu. Với Stars, giao chỉ được lên lịch sau cập nhật thanh toán đã xác minh. Một giao dịch đã ghi nhận dùng lại kết quả khi Telegram gửi lại sự kiện.
- Worker mua lưu tác vụ trước khi gửi request rồi dùng mã đơn làm khóa idempotency. Nếu không rõ kết quả, đơn cần đối soát. Hàng đợi Telegram có bước nhận việc, gửi và lưu kết quả; đối soát trước khi thử lại lần gửi chưa rõ.
- Ví là trình xem giao dịch BWD. Telegram quản lý số dư Stars của khách; BWD không giữ số dư nạp. Màn tham chiếu có nút nạp/cập nhật nhưng thao tác và contract chưa được khảo sát, nên BWD không giả lập giá trị ví thật.
- Ticket bảo hành cần đơn đã giao thuộc khách. Với đơn Stars, yêu cầu cần đơn đã gửi và chưa hoàn tiền. Một đơn chỉ có một ticket bảo hành đang mở.
- FAQ là nội dung tĩnh song ngữ tại `/faq`. Ticket hỗ trợ lưu hội thoại text riêng: khách có thể dùng `/ticket_reply <id> <message>` để tiếp tục ticket đang mở của chính họ; tin dài 1–500 ký tự. `/ticket` hiển thị initial body, status, resolution và tối đa 5 tin mới nhất. Admin có thể xem tối đa 5 tin và gửi `/admin_reply`; gửi tin sau khi đóng bị từ chối. Tin nhắn admin và audit `reply_ticket` được ghi atomically trong cùng transaction.
- Người dùng phải đăng ký nhận thông báo nhập kho. Mỗi sự kiện tạo mục hộp thư riêng theo chủ. Gửi chủ động có cờ bật tắt riêng.
- API đại lý hỗ trợ kiểm thử local bằng khóa BWD và đơn mock. Xem [hợp đồng OpenAPI](../reseller-openapi.yaml).

## Giao diện Telegram và ngôn ngữ

- Catalog tra theo tên/loại hàng và phân trang. Nhóm BWD được tạo/gán riêng, tìm theo tên/SKU, dùng với dữ liệu mock và snapshot CanBoSo. Màn chi tiết có nút tăng/giảm số lượng, thêm giỏ và mua ngay; `/cart` có nút tăng/giảm, xóa và mua theo từng dòng. Nút mua bị ẩn khi checkout bị khóa, sản phẩm không hỗ trợ mua tự động, tồn không rõ hoặc không đủ.
- Callback Telegram chỉ xử lý trong private chat khi chat ID khớp sender ID; handler kiểm tra hình dạng callback, ID số, giới hạn số lượng, quyền sở hữu và tồn kho. Nút màn hình cũ cần message ID hợp lệ. Checkout callback được claim bền vững theo owner/message/product; khi Telegram gửi lại callback thì dùng lại hóa đơn hoặc phản hồi đã lưu thay vì tạo đơn mới.
- `/language` cho chọn `vi` hoặc `en`, có thể chọn bằng lệnh hoặc nhãn bàn phím. Lựa chọn lưu theo Telegram owner trong SQLite và tồn tại sau restart. Các màn khách hàng chính, menu, catalog, giỏ, lịch sử, hỗ trợ, bảo hành, wallet, thông báo, hóa đơn và lỗi đã có bản dịch. Độ phủ không toàn phần: dữ liệu tên sản phẩm/người dùng giữ nguyên; nội dung quản trị chưa được dịch đầy đủ.
- `/orders` hiển thị history theo chế độ; `/order <id>` hiển thị chi tiết theo chủ và chế độ. `/orders_export` chỉ khả dụng ở `MOCK`, `STARS_TEST`, `LIVE_PURCHASE`, yêu cầu tối thiểu 11 và tối đa 10.000 đơn của chủ. CSV có BOM UTF-8 và các cột mã đơn, mã sản phẩm, số lượng, số tiền, đơn vị, trạng thái. `LIVE_READ_ONLY` từ chối export.

## Quản trị và API đại lý

- Web Admin có overview `/`, operations, categories/pricing, customers/orders/payments, reseller keys và settings routes. Overview có biểu đồ thanh toán VND giả lập 7 ngày UTC, Stars 7 ngày UTC khi có bảng Stars, trạng thái đơn và tối đa 8 sản phẩm tồn thấp. Operations có supplier health, khách gần đây, catalog snapshot, tác vụ đang xử lý/cần đối soát, biên gộp ước tính (VND, chưa trừ phí), audit và review giao/nhập kho. Dashboard chỉ cho review delivery khi mode/khóa cho phép; job `SENDING` yêu cầu dừng worker và kiểm tra trước khi xử lý. Category mapping/pricing form chỉ sửa dữ liệu BWD; catalog supplier không bị sửa. Settings chỉ hiển thị runtime values đã lọc.
- Telegram Admin có allowlist cho danh sách/chi tiết ticket, warranties, orders, customers, reseller keys, subscribers và product categories; đóng ticket, chỉnh stock ở mock, đặt markup theo shop/kind/category/SKU, xóa nhóm và hủy đăng ký nhập kho. `/refund` thuộc Stars handler với allowlist riêng. Delivery review được thực hiện trên Web Admin khi mode và khóa cho phép.
- Dashboard overview hiển thị tối đa 100 ticket mới nhất, không quá 2 tin mới nhất cho mỗi ticket và không quá 200 tin trên toàn màn; hiển thị số tin cũ đã lược. Admin reply trong Dashboard chỉ chấp nhận ticket OPEN và được ghi cùng audit trong một transaction.
- API reseller BWD là local mock-only; quy trình không khởi động server trừ khi `SHOP_MODE=MOCK`, POST tạo đơn và mock-confirm bị khóa ở mode khác, server bind loopback. Tách biệt API này khỏi adapter mua CanBoSo. Xem [OpenAPI](../reseller-openapi.yaml).

## Giới hạn dữ liệu sản phẩm supplier

Parser catalog CanBoSo chỉ đọc product ID, name, giá VND, available stock và loại sản phẩm tùy chọn. Contract này không có description, duration hoặc warranty policy; BWD chỉ hiển thị các trường đó nếu operator lưu metadata thủ công. Chưa có provider contract được xác minh cho thay đổi email slot nên BWD không triển khai hành động này. API tra cứu đối soát supplier hiện trả code, status và quantity; không trả dữ liệu giao hoặc credentials, nên đối soát không tự hoàn tất giao hàng. Khi kết quả mua không rõ và chưa có mã đơn supplier đã biết, BWD giữ `NEEDS_REVIEW` thay vì tự replay vì chưa thể xác minh hậu quả của lần mua đầu.

## Mẫu tin nhắn BWD

| Màn | Dữ liệu hiển thị | Hành động kế tiếp |
|---|---|---|
| Chào mừng | Tên BWD và chỉ báo chế độ chỉ xem hoặc cửa hàng thử nghiệm theo bản chạy | Mở Danh mục hoặc mục khách hàng trên bàn phím |
| Chi tiết | Mã, tên, giá tham khảo, tồn, số lượng, tạm tính; metadata mô tả/thời hạn/bảo hành khi đã nhập | Nút tăng/giảm, `Thêm vào giỏ`, `Mua ngay`, hoặc `/cart_set <mã> 1` |
| Giỏ | Mã, số lượng, giá tham khảo từng dòng | Nút tăng/giảm, xóa, mua từng sản phẩm; `/confirm_cart <mã>` hoặc `/cart_set <mã> 0` |
| Xác nhận mock | Tổng tiền VND thử | `/pay <mã đơn>` |
| Hóa đơn Stars | Nhãn hóa đơn và số XTR | Thanh toán bằng giao diện Telegram khi chế độ cho phép |
| Lịch sử | Mã đơn, tiền hoặc XTR, trạng thái; `/order <id>` xem chi tiết theo chủ | Chuyển trang hoặc `/orders_export` trong chế độ có checkout và đạt giới hạn 11–10.000 đơn |
| Hỗ trợ và bảo hành | Cách tạo yêu cầu, mã ticket và trạng thái | Theo dõi bằng `/tickets` |
| Nhập hàng | Sản phẩm, lượng thêm, tồn mới, giá và thời gian | Xem hộp thư; tin push có `Mua ngay` khi bật checkout/push |

[Luồng khách hàng](USER_FLOWS.md) mô tả cách đi qua các màn. [START_HERE.md](../../START_HERE.md) có hướng dẫn chạy và đối soát.
