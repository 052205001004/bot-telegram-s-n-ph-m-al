# Luồng khách hàng BWD

1. Gửi `/start` trong chat riêng. Bot lưu hồ sơ và hiện bàn phím chính. `/account` hiện ngày đăng ký và số đơn.
2. Dùng `/catalog <trang>`, `/categories`, `/category <nhóm> <trang>` hoặc `/search <tên>` để duyệt. Dùng `/product <mã>` để xem giá và tồn.
3. Chọn số lượng bằng `/buy <mã> <số lượng>`, hoặc lưu bằng `/cart_set <mã> <số lượng>` và dùng `/confirm_cart <mã>` cho từng mặt hàng. `/cart` hiện giỏ. Đặt số lượng 0 để xóa mặt hàng.
4. Trong MOCK, dùng `/pay <mã đơn>` để xác nhận thử. STARS_TEST và LIVE_PURCHASE dùng hóa đơn Stars. LIVE_READ_ONLY khóa mua.
5. Dùng `/orders <trang>` để xem đơn theo chủ. `/orders_export` gửi CSV trong chế độ có checkout. `/wallet` hoặc `/transactions` xem giao dịch của chủ đơn.
6. Gửi `/support <mô tả>` để mở yêu cầu hỗ trợ. Gửi `/warranty <mã đơn> <mô tả>` cho đơn đã giao thuộc chính khách. Dùng `/tickets` để xem trạng thái.
7. Dùng `/subscribe <mã sản phẩm>` để theo dõi nhập hàng, `/notifications` để đọc hộp thư, `/notification_read <mã sự kiện>` để đánh dấu đã đọc và `/unsubscribe <mã sản phẩm>` để hủy. Gửi Telegram chủ động mặc định tắt.
8. Mở `/api` để đọc đặc tả đại lý BWD và yêu cầu cấp khóa qua hỗ trợ.

Đối chiếu lệnh và bằng chứng kiểm thử theo [ma trận](FEATURE_MATRIX.md). Các màn tham chiếu nằm trong [sơ đồ giao diện](UI_MAP.md).
