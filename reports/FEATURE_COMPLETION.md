# V6. Phạm vi và bằng chứng hiện tại

| Nhóm tiêu chí GOAL.md | Bằng chứng | Trạng thái |
|---|---|---|
| Khảo sát, đặc tả, ma trận | docs/reverse-engineering | Có ảnh và đặc tả độc lập. Còn khảo sát trực tiếp và các tài liệu chi tiết được yêu cầu. |
| Bot, menu, catalog, giỏ, giá | shop.py, catalog_ui.py, catalog_snapshot.py, cart.py, pricing.py | Đã có đường chạy; chưa xác minh UI qua Telegram thật. |
| Checkout, thanh toán, ví, hoàn tiền | supplier_checkout.py, stars.py, refunds.py, wallet.py | Đã kiểm thử fixture; cần xác minh Telegram test và quy trình xử lý ngoại lệ. |
| Nhà cung cấp, worker, hàng đợi | purchase.py, fulfillment.py, background.py, review_purchase.py | Có contract và fixture. Chưa tra cứu hoặc mua thực tế. Mua đã gửi nhưng chưa biết mã cần đối soát thủ công. |
| Thông báo, hỗ trợ, bảo hành | restock.py, supplier_restock.py, care.py | Kiểm thử local. Chưa gửi live. |
| Đại lý, quản trị web/Telegram | reseller.py, admin_web.py, telegram_admin.py | Đại lý mock; dashboard hiển thị đơn, giá, ticket. Quản trị đầy đủ sản phẩm và vận hành chưa hoàn tất. |
| Dữ liệu và vận hành | schema.py, db_copy.py, compose.yaml, START_HERE.md | Có migration theo module và backup local. Chưa chuẩn hóa toàn bộ schema về runner và chưa chạy container. |
| Tích hợp và bàn giao | test_*.py, workflow GitHub, TASKS.md | 55 bài local đạt. Điều kiện SOURCE_CODE_COMPLETE chưa đạt. |
