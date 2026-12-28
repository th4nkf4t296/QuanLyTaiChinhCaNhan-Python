# Financial Manager — Ứng Dụng Quản Lý Tài Chính Cá Nhân

Đồ án học phần **Lập trình Python** — Khoa Công nghệ Thông tin, Trường Đại học Công Thương TP.HCM (HUIT).

## Thành viên thực hiện (Nhóm 3)
- **Dương Thành Phát** (2001240353) — Nhóm trưởng (Thiết kế GUI Dashboard, style/theme, hiển thị tổng thu/chi, đóng gói `.exe`)
- **Cao Tấn Phát** (2001240352)

## Tính năng chính
- Quản lý giao dịch thu/chi (Thêm, Sửa, Xóa, Tìm kiếm, Lọc).
- Đăng ký / Đăng nhập & phân quyền người dùng (Admin / User).
- Tự động cập nhật tỷ giá **USD / VND** thời gian thực qua API.
- Lưu trữ dữ liệu dạng **JSON** kèm cơ chế tự động sao lưu (`backups`).

## Hướng dẫn chạy
```bash
pip install -r requirements.txt
python main.py
```
*(Tài khoản đăng ký đầu tiên sẽ được cấp quyền Admin.)*