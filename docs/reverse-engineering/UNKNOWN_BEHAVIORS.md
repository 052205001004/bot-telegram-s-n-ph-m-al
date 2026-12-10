# Mục chưa xác minh ở bot tham chiếu

Danh sách này chỉ ghi điều chưa được xác minh ở **bot tham chiếu**. Nó không phải backlog BWD; trạng thái code BWD nằm trong [ma trận tính năng](FEATURE_MATRIX.md) và các mô tả BWD riêng ở [SPEC.md](SPEC.md), [USER_FLOWS.md](USER_FLOWS.md) và [UI_MAP.md](UI_MAP.md). Bằng chứng có ngày và giới hạn nguồn được lưu ở [EVIDENCE.md](EVIDENCE.md).

- Danh mục. Hành vi khi tìm kiếm, phân trang, làm mới và chọn hàng đã hết tồn.
- Checkout. Sau prompt số lượng ở TG-04, chưa biết các bước nhập, giới hạn áp dụng, xác nhận/hủy, thời điểm kiểm tra tồn, thanh toán và thông báo kết quả.
- Nút tương tác. Ảnh/tree ghi nhận nhãn nút, nhưng chưa có callback payload hoặc kết quả sau khi nhấn các nút danh mục, mua, nạp/cập nhật ví, bảo hành, ngôn ngữ và restock. Màn Ví đã mở để xem control; không kích hoạt nạp/cập nhật.
- Đơn hàng. Nội dung màn chi tiết, trạng thái được hiển thị, định dạng và cột thực tế của tệp Excel/CSV.
- Ví. Luồng nạp, làm mới số dư và lịch sử giao dịch riêng.
- Bảo hành. Điều kiện chọn đơn, quy trình gửi báo lỗi hoặc đổi email và nội dung lịch sử.
- Hỗ trợ. Phản hồi sau khi khách liên hệ.
- Ngôn ngữ. Phản hồi sau khi chọn, phạm vi bản dịch và việc lưu lựa chọn theo phiên hay theo khách.
- Đại lý và nhập hàng. Cấp, xoay, thu hồi khóa, quản lý đăng ký thông báo và quy tắc chống trùng.
- Nội bộ. Cách quản trị, đồng bộ tồn, xác thực thanh toán và xử lý sự kiện trùng nằm ngoài quan sát giao diện khách.

Các mục menu và thông tin API đã thấy nằm trong [bằng chứng](EVIDENCE.md). Những khả năng mới của BWD như callback giỏ, CSV, lưu ngôn ngữ, dashboard và reseller mock không làm giảm các unknown này vì chưa quan sát thấy cùng hành vi trên bot tham chiếu.
