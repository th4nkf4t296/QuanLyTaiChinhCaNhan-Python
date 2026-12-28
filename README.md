# Financial Manager — Ứng Dụng Quản Lý Tài Chính Cá Nhân (Python)

Đồ án học phần **Lập trình Python (Nhóm 3)** — HUIT.

## Nâng cấp v2 (Chuẩn kỹ sư & Ràng buộc chặt)
- **Tinh gọn:** hợp nhất logic kiểm tra ngày/năm nhuận/tiền thành `validate_transaction(...)` dùng chung, bỏ `print` debug.
- **Bảo mật & phân quyền:** băm mật khẩu SHA-256 (tương thích ngược tài khoản cũ), ràng buộc username/mật khẩu ≥ 6 ký tự, chặn `user` thường sửa giao dịch.
- **Cảnh báo thông minh:** xác nhận khi số dư bị âm, giao dịch `>= 50M VND`, giao dịch trùng, ngày tương lai xa; thanh cảnh báo ngân sách đổi màu tự động.
- **Hiệu năng & màu sắc:** tải tỷ giá USD/VND trong daemon thread, giới hạn 15 bản backup mới nhất, bộ lọc `Tất cả / Thu / Chi`, bảng màu Slate Dark + Emerald/Rose/Indigo/Amber.
- **Tự kiểm thử:** `python financial_manager.py --test` (`PYTHON_SELF_CHECK_OK`).