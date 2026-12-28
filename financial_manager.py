import hashlib
import json
import math
import os
import re
import sys
import threading
from datetime import date, datetime

DATA_DIR = "data"
TRAN_FILE = os.path.join(DATA_DIR, "transactions.json")
USER_FILE = os.path.join(DATA_DIR, "users.json")
RATE_FILE = os.path.join(DATA_DIR, "rates.json")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
MAX_BACKUPS = 15
MAX_AMOUNT = 1_000_000_000_000
LARGE_AMOUNT_WARNING = 50_000_000
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,32}$")


def hash_password(password):
    return "sha256$" + hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(stored, raw):
    # Tuong thich nguoc voi du lieu cu dang plaintext
    if isinstance(stored, str) and stored.startswith("sha256$"):
        return stored == hash_password(raw)
    return stored == raw


def validate_transaction(date_str, desc, amount_str, trans_type):
    """Kiem tra toan bo rang buoc giao dich; tra ve (record_or_None, error_or_None, warnings_list)."""
    d = (date_str or "").strip()
    desc = (desc or "").strip()
    amt_raw = str(amount_str or "").strip().replace(",", "")
    warnings = []

    try:
        parsed_date = datetime.strptime(d, "%Y-%m-%d").date()
    except ValueError:
        return None, "Ngày không hợp lệ. Vui lòng nhập đúng YYYY-MM-DD (VD: 2026-12-28).", warnings

    if parsed_date.year < 2000 or parsed_date.year > date.today().year + 5:
        return None, f"Năm giao dịch ({parsed_date.year}) nằm ngoài phạm vi hợp lệ (2000–{date.today().year + 5}).", warnings
    if (parsed_date - date.today()).days > 365:
        warnings.append(f"Ngày giao dịch ({d}) ở khá xa trong tương lai.")

    if not desc:
        return None, "Chưa nhập nội dung giao dịch.", warnings
    if len(desc) > 200:
        return None, "Nội dung tối đa 200 ký tự.", warnings

    try:
        amt = float(amt_raw)
    except ValueError:
        return None, "Số tiền phải là con số hợp lệ.", warnings
    if not math.isfinite(amt) or amt <= 0:
        return None, "Số tiền phải lớn hơn 0 và không được là NaN/Infinity.", warnings
    if amt > MAX_AMOUNT:
        return None, f"Số tiền vượt quá giới hạn tối đa ({MAX_AMOUNT:,.0f} VND).", warnings
    if amt >= LARGE_AMOUNT_WARNING:
        warnings.append(f"Giao dịch giá trị lớn: {amt:,.0f} VND.")

    if trans_type not in ("Thu", "Chi"):
        return None, "Loại giao dịch chỉ được là 'Thu' hoặc 'Chi'.", warnings

    return {"date": d, "desc": desc, "amount": amt, "type": trans_type}, None, warnings


class DataHandler:
    def __init__(self, base_dir=DATA_DIR):
        self.base_dir = base_dir
        self.backup_dir = os.path.join(base_dir, "backups")
        os.makedirs(self.backup_dir, exist_ok=True)
        for name in ("transactions.json", "users.json", "rates.json"):
            path = os.path.join(base_dir, name)
            if not os.path.exists(path):
                with open(path, "w", encoding="utf-8") as fp:
                    json.dump([], fp)

    def path_of(self, filename):
        return os.path.join(self.base_dir, filename)

    def doc_du_lieu(self, file):
        try:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return []

    def ghi_du_lieu(self, file, data):
        old_data = self.doc_du_lieu(file)
        if old_data:
            ts = datetime.now().strftime("%Y%m%d%H%M%S%f")
            prefix = os.path.basename(file)
            backup_path = os.path.join(self.backup_dir, f"{prefix}_{ts}.json")
            with open(backup_path, "w", encoding="utf-8") as b:
                json.dump(old_data, b, indent=2, ensure_ascii=False)
            self._prune_backups(prefix)
        with open(file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def _prune_backups(self, prefix):
        backups = sorted(
            f for f in os.listdir(self.backup_dir) if f.startswith(prefix + "_")
        )
        for old in backups[:-MAX_BACKUPS]:
            try:
                os.remove(os.path.join(self.backup_dir, old))
            except OSError:
                pass


class UserManager:
    def __init__(self, handler):
        self.handler = handler
        self.user_file = handler.path_of("users.json")
        self.users = self.handler.doc_du_lieu(self.user_file)

    def dang_nhap(self, username, password):
        u_clean = (username or "").strip()
        for u in self.users:
            if u.get("username") == u_clean and verify_password(u.get("password", ""), password):
                return u
        return None

    def dang_ky(self, username, password):
        u_clean = (username or "").strip()
        if not USERNAME_RE.match(u_clean):
            return False, "Tên đăng nhập chỉ gồm chữ, số, dấu '_' (3–32 ký tự)."
        if len(password or "") < 6:
            return False, "Mật khẩu phải có ít nhất 6 ký tự."
        if any(u.get("username") == u_clean for u in self.users):
            return False, "Tên đăng nhập đã tồn tại."
        role = "admin" if not self.users else "user"
        self.users.append({"username": u_clean, "password": hash_password(password), "role": role})
        self.handler.ghi_du_lieu(self.user_file, self.users)
        return True, f"Đăng ký thành công! Vai trò: {role}"


class TransactionManager:
    def __init__(self, handler):
        self.handler = handler
        self.tran_file = handler.path_of("transactions.json")
        self.transactions = self.handler.doc_du_lieu(self.tran_file)

    def balance(self, exclude_idx=None):
        thu = sum(t["amount"] for i, t in enumerate(self.transactions) if i != exclude_idx and t["type"] == "Thu")
        chi = sum(t["amount"] for i, t in enumerate(self.transactions) if i != exclude_idx and t["type"] == "Chi")
        return thu, chi, thu - chi

    def is_duplicate(self, record, exclude_idx=None):
        return any(
            i != exclude_idx
            and t["date"] == record["date"]
            and t["desc"].strip().lower() == record["desc"].strip().lower()
            and float(t["amount"]) == float(record["amount"])
            and t["type"] == record["type"]
            for i, t in enumerate(self.transactions)
        )

    def them(self, trans):
        self.transactions.append(trans)
        self.handler.ghi_du_lieu(self.tran_file, self.transactions)

    def sua(self, idx, data):
        if 0 <= idx < len(self.transactions):
            self.transactions[idx] = data
            self.handler.ghi_du_lieu(self.tran_file, self.transactions)
            return True
        return False

    def xoa(self, idx):
        if 0 <= idx < len(self.transactions):
            del self.transactions[idx]
            self.handler.ghi_du_lieu(self.tran_file, self.transactions)
            return True
        return False


class APIRate:
    URL = "https://open.er-api.com/v6/latest/USD"

    def __init__(self, handler):
        self.handler = handler
        self.rate_file = handler.path_of("rates.json")
        self.rates_history = self.handler.doc_du_lieu(self.rate_file)

    def lay_ty_gia(self):
        try:
            import requests
            r = requests.get(self.URL, timeout=8)
            data = r.json()
            if data.get("result") == "success":
                rate = data.get("rates", {}).get("VND")
                if rate:
                    val = float(rate)
                    self.rates_history.append({
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "rate": val,
                        "base": "USD",
                        "target": "VND",
                    })
                    self.handler.ghi_du_lieu(self.rate_file, self.rates_history[-30:])
                    return f"1 USD = {val:,.2f} VND", val
            return "Lỗi dữ liệu API", None
        except Exception:
            return "Ngoại tuyến (chưa cập nhật tỷ giá)", None


def run_app():
    import tkinter as tk
    from tkinter import font, messagebox, ttk

    # Bang mau hien dai: Slate Dark + Emerald / Rose / Indigo / Amber
    C_BG = "#F1F5F9"
    C_CARD = "#FFFFFF"
    C_HEADER = "#0F172A"
    C_PRIMARY = "#4F46E5"
    C_PRIMARY_H = "#4338CA"
    C_SUCCESS = "#059669"
    C_SUCCESS_H = "#047857"
    C_DANGER = "#E11D48"
    C_DANGER_H = "#BE123C"
    C_WARNING = "#D97706"
    C_WARNING_H = "#B45309"
    C_MUTED = "#64748B"

    class AppGUI:
        def __init__(self, root):
            self.root = root
            self.root.geometry("1080x740")
            self.root.minsize(920, 620)
            self.root.configure(bg=C_BG)

            self.data = DataHandler()
            self.users = UserManager(self.data)
            self.trans = TransactionManager(self.data)
            self.api = APIRate(self.data)

            self.usd_vnd_rate = None
            self.muc_dang_sua = None
            self.current_user = None
            self.current_frame = None
            self.cancel_btn = None

            self.style = ttk.Style()
            self.style.theme_use("clam" if "clam" in self.style.theme_names() else self.style.theme_names()[0])
            self.FONT = font.Font(family="Segoe UI", size=10)
            self.FONT_BOLD = font.Font(family="Segoe UI", size=10, weight="bold")
            self.FONT_HEAD = font.Font(family="Segoe UI", size=12, weight="bold")
            self.FONT_TITLE = font.Font(family="Segoe UI", size=18, weight="bold")
            self.style.configure(".", font=self.FONT)
            self.style.configure("Treeview", rowheight=30, background=C_CARD, fieldbackground=C_CARD)
            self.style.configure("Treeview.Heading", font=self.FONT_BOLD, background="#E2E8F0", foreground=C_HEADER)
            self.style.configure("TLabelframe", background=C_BG)
            self.style.configure("TLabelframe.Label", font=self.FONT_HEAD, foreground=C_HEADER, background=C_BG)
            self.man_hinh_dang_nhap()

        def clear(self):
            if self.current_frame:
                self.current_frame.destroy()

        def btn(self, parent, text, cmd, bg, hover, fg="white"):
            b = tk.Button(
                parent, text=text, command=cmd, font=self.FONT_BOLD, bg=bg, fg=fg,
                relief="flat", bd=0, cursor="hand2", activebackground=hover,
                activeforeground=fg, padx=14, pady=7
            )
            b.bind("<Enter>", lambda _e: b.config(bg=hover))
            b.bind("<Leave>", lambda _e: b.config(bg=bg))
            return b

        def man_hinh_dang_nhap(self):
            self.clear()
            self.current_user = None
            self.root.title("Financial Manager Pro — Đăng nhập")
            self.current_frame = tk.Frame(self.root, bg=C_HEADER)
            self.current_frame.pack(expand=True, fill=tk.BOTH)

            box = tk.Frame(self.current_frame, bg=C_CARD, padx=44, pady=38)
            box.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
            tk.Label(box, text="FINANCIAL MANAGER", font=self.FONT_TITLE, bg=C_CARD, fg=C_HEADER).pack(pady=(0, 4))
            tk.Label(box, text="Quản lý thu chi & cảnh báo ngân sách", font=self.FONT, bg=C_CARD, fg=C_MUTED).pack(pady=(0, 20))

            tk.Label(box, text="Tên đăng nhập (3–32 ký tự):", font=self.FONT_BOLD, bg=C_CARD, fg=C_HEADER).pack(anchor=tk.W)
            self.user_entry = ttk.Entry(box, width=36, font=self.FONT)
            self.user_entry.pack(pady=(4, 12), ipady=4)

            tk.Label(box, text="Mật khẩu (tối thiểu 6 ký tự):", font=self.FONT_BOLD, bg=C_CARD, fg=C_HEADER).pack(anchor=tk.W)
            self.pass_entry = ttk.Entry(box, width=36, show="•", font=self.FONT)
            self.pass_entry.pack(pady=(4, 20), ipady=4)

            row = tk.Frame(box, bg=C_CARD)
            row.pack(fill=tk.X)
            self.btn(row, "ĐĂNG NHẬP", self.xu_ly_dang_nhap, C_PRIMARY, C_PRIMARY_H).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 6))
            self.btn(row, "ĐĂNG KÝ", self.xu_ly_dang_ky, C_SUCCESS, C_SUCCESS_H).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(6, 0))
            tk.Label(box, text="Lưu ý: Tài khoản đầu tiên sẽ nhận quyền Quản trị viên (Admin).", font=("Segoe UI", 8, "italic"), bg=C_CARD, fg=C_MUTED).pack(pady=(14, 0))
            self.user_entry.focus()

        def xu_ly_dang_nhap(self):
            info = self.users.dang_nhap(self.user_entry.get(), self.pass_entry.get())
            if info:
                self.current_user = info
                self.man_hinh_chinh()
            else:
                messagebox.showerror("Sai thông tin", "Tên đăng nhập hoặc mật khẩu không chính xác!")

        def xu_ly_dang_ky(self):
            ok, msg = self.users.dang_ky(self.user_entry.get(), self.pass_entry.get())
            if ok:
                self.pass_entry.delete(0, tk.END)
                messagebox.showinfo("Thành công", msg)
            else:
                messagebox.showwarning("Không hợp lệ", msg)

        def man_hinh_chinh(self):
            self.clear()
            is_admin = self.current_user["role"] == "admin"
            role_label = "Admin" if is_admin else "User"
            self.root.title(f"Financial Manager Pro — {self.current_user['username']} ({role_label})")

            self.current_frame = tk.Frame(self.root, bg=C_BG)
            self.current_frame.pack(fill=tk.BOTH, expand=True)

            # Header
            header = tk.Frame(self.current_frame, bg=C_HEADER, height=62)
            header.pack(fill=tk.X)
            tk.Label(header, text="QUẢN LÝ THU CHI CÁ NHÂN", font=self.FONT_TITLE, bg=C_HEADER, fg="white").pack(side=tk.LEFT, padx=20, pady=12)
            self.btn(header, "Đăng xuất", self.man_hinh_dang_nhap, C_DANGER, C_DANGER_H).pack(side=tk.RIGHT, padx=20, pady=12)
            tk.Label(header, text=f"{self.current_user['username']} • {role_label}", font=self.FONT_BOLD, bg=C_HEADER, fg="#38BDF8").pack(side=tk.RIGHT, padx=10)

            # Alert Banner (tu dong hien thi canh bao ngan sach)
            self.alert_bar = tk.Label(self.current_frame, text="", font=self.FONT_BOLD, pady=6)

            content = tk.Frame(self.current_frame, bg=C_BG, padx=14, pady=10)
            content.pack(fill=tk.BOTH, expand=True)

            # Form nhap
            form = ttk.LabelFrame(content, text="Thông tin giao dịch", padding=12)
            form.pack(fill=tk.X, pady=(0, 10))
            self.input_frame_ref = form
            for c, w in ((1, 1), (3, 2), (5, 1), (7, 1)):
                form.columnconfigure(c, weight=w)

            ttk.Label(form, text="Ngày (YYYY-MM-DD):").grid(row=0, column=0, padx=5, pady=6, sticky=tk.W)
            self.date_entry = ttk.Entry(form)
            self.date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
            self.date_entry.grid(row=0, column=1, padx=5, pady=6, sticky=tk.EW)

            ttk.Label(form, text="Nội dung:").grid(row=0, column=2, padx=(12, 5), pady=6, sticky=tk.W)
            self.desc_entry = ttk.Entry(form)
            self.desc_entry.grid(row=0, column=3, padx=5, pady=6, sticky=tk.EW)

            ttk.Label(form, text="Số tiền (VND):").grid(row=0, column=4, padx=(12, 5), pady=6, sticky=tk.W)
            self.amount_entry = ttk.Entry(form)
            self.amount_entry.grid(row=0, column=5, padx=5, pady=6, sticky=tk.EW)

            ttk.Label(form, text="Loại:").grid(row=0, column=6, padx=(12, 5), pady=6, sticky=tk.W)
            self.type_combo = ttk.Combobox(form, values=["Chi", "Thu"], state="readonly", width=8)
            self.type_combo.current(0)
            self.type_combo.grid(row=0, column=7, padx=5, pady=6, sticky=tk.EW)

            self.add_btn = self.btn(form, "THÊM MỚI", self.xu_ly_them, C_SUCCESS, C_SUCCESS_H)
            self.add_btn.grid(row=0, column=8, padx=(12, 4), pady=4)

            # Action bar
            bar = tk.Frame(content, bg=C_BG)
            bar.pack(fill=tk.X, pady=6)
            tk.Label(bar, text="Tìm:", bg=C_BG, font=self.FONT_BOLD, fg=C_HEADER).pack(side=tk.LEFT, padx=(0, 6))
            self.search_entry = ttk.Entry(bar, width=28)
            self.search_entry.pack(side=tk.LEFT, padx=(0, 8))
            self.filter_type = ttk.Combobox(bar, values=["Tất cả", "Thu", "Chi"], state="readonly", width=9)
            self.filter_type.current(0)
            self.filter_type.pack(side=tk.LEFT, padx=(0, 8))
            self.btn(bar, "Lọc", self.xu_ly_tim, C_WARNING, C_WARNING_H, "#0F172A").pack(side=tk.LEFT, padx=3)
            self.btn(bar, "Làm mới", self.reset_filter, C_MUTED, "#475569").pack(side=tk.LEFT, padx=3)

            if is_admin:
                self.btn(bar, "XÓA MỤC CHỌN", self.xu_ly_xoa, C_DANGER, C_DANGER_H).pack(side=tk.RIGHT)
            else:
                tk.Label(bar, text="Quyền User: chỉ thêm & xem (liên hệ Admin để sửa/xóa)", bg=C_BG, fg=C_MUTED, font=self.FONT_BOLD).pack(side=tk.RIGHT)

            # Table
            tree_wrap = tk.Frame(content, bg=C_CARD)
            tree_wrap.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
            self.tree = ttk.Treeview(tree_wrap, columns=("date", "desc", "amount", "type"), show="headings", selectmode="extended")
            for col, title, w, anc in (
                ("date", "Ngày giao dịch", 140, tk.CENTER),
                ("desc", "Nội dung chi tiết", 440, tk.W),
                ("amount", "Số tiền (VND)", 180, tk.E),
                ("type", "Loại", 90, tk.CENTER),
            ):
                self.tree.heading(col, text=title)
                self.tree.column(col, width=w, anchor=anc)
            sb = ttk.Scrollbar(tree_wrap, orient=tk.VERTICAL, command=self.tree.yview)
            self.tree.configure(yscroll=sb.set)
            sb.pack(side=tk.RIGHT, fill=tk.Y)
            self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self.tree.bind("<<TreeviewSelect>>", self.xu_ly_chon_bang)

            # Footer metrics
            footer = tk.Frame(self.current_frame, bg=C_HEADER, height=52)
            footer.pack(fill=tk.X, side=tk.BOTTOM)
            self.lbl_thu = tk.Label(footer, font=self.FONT_HEAD, bg=C_HEADER, fg="#34D399")
            self.lbl_chi = tk.Label(footer, font=self.FONT_HEAD, bg=C_HEADER, fg="#FB7185")
            self.lbl_du = tk.Label(footer, font=self.FONT_HEAD, bg=C_HEADER, fg="#38BDF8")
            self.lbl_usd = tk.Label(footer, font=self.FONT_BOLD, bg=C_HEADER, fg="#FBBF24")
            self.lbl_rate = tk.Label(footer, text="Đang tải tỷ giá...", font=("Segoe UI", 9, "italic"), bg=C_HEADER, fg="#94A3B8")
            for wdg in (self.lbl_thu, self.lbl_chi, self.lbl_du, self.lbl_usd):
                wdg.pack(side=tk.LEFT, padx=16, pady=12)
            self.lbl_rate.pack(side=tk.RIGHT, padx=18)

            self.hien_thi_danh_sach()
            self.xu_ly_api_auto()

        def reset_filter(self):
            self.search_entry.delete(0, tk.END)
            self.filter_type.current(0)
            self.hien_thi_danh_sach()

        def hien_thi_danh_sach(self, source=None):
            for item in self.tree.get_children():
                self.tree.delete(item)
            rows = source if source is not None else list(enumerate(self.trans.transactions))
            total_thu, total_chi = 0.0, 0.0
            for idx, (orig_i, t) in enumerate(reversed(rows)):
                amt = float(t["amount"])
                if t["type"] == "Thu":
                    total_thu += amt
                    tag = "thu"
                else:
                    total_chi += amt
                    tag = "chi"
                zebra = "even" if idx % 2 == 0 else "odd"
                self.tree.insert("", "end", iid=str(orig_i), values=(t["date"], t["desc"], f"{amt:,.0f}", t["type"]), tags=(tag, zebra))

            self.tree.tag_configure("thu", foreground=C_SUCCESS)
            self.tree.tag_configure("chi", foreground=C_DANGER)
            self.tree.tag_configure("even", background="#FFFFFF")
            self.tree.tag_configure("odd", background="#F8FAFC")

            bal = total_thu - total_chi
            self.lbl_thu.config(text=f"Thu: {total_thu:,.0f}₫")
            self.lbl_chi.config(text=f"Chi: {total_chi:,.0f}₫")
            self.lbl_du.config(text=f"Dư: {bal:,.0f}₫")
            self.lbl_usd.config(text=f"(~ ${bal / self.usd_vnd_rate:,.2f})" if self.usd_vnd_rate else "")

            # Thanh canh bao ngan sach tu dong
            if bal < 0:
                self.alert_bar.config(text=f"CẢNH BÁO: Số dư đang âm ({bal:,.0f}₫)! Hãy kiểm soát chi tiêu.", bg="#FEE2E2", fg="#991B1B")
                self.alert_bar.pack(fill=tk.X, before=self.current_frame.winfo_children()[1] if len(self.current_frame.winfo_children()) > 1 else None)
            elif total_thu > 0 and total_chi >= 0.8 * total_thu:
                pct = total_chi * 100 / total_thu
                self.alert_bar.config(text=f"LƯU Ý: Chi tiêu đã đạt {pct:.0f}% tổng thu nhập.", bg="#FEF3C7", fg="#92400E")
                self.alert_bar.pack(fill=tk.X, after=self.current_frame.winfo_children()[0])
            else:
                self.alert_bar.pack_forget()

        def dat_lai_form(self):
            self.muc_dang_sua = None
            self.desc_entry.delete(0, tk.END)
            self.amount_entry.delete(0, tk.END)
            self.date_entry.delete(0, tk.END)
            self.date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
            self.add_btn.config(text="THÊM MỚI", command=self.xu_ly_them, bg=C_SUCCESS, activebackground=C_SUCCESS_H)
            if self.cancel_btn and self.cancel_btn.winfo_exists():
                self.cancel_btn.destroy()
                self.cancel_btn = None

        def _check_and_confirm(self, exclude_idx=None):
            record, err, warnings = validate_transaction(
                self.date_entry.get(), self.desc_entry.get(), self.amount_entry.get(), self.type_combo.get()
            )
            if err:
                messagebox.showwarning("Dữ liệu không hợp lệ", err)
                return None

            if self.trans.is_duplicate(record, exclude_idx=exclude_idx):
                warnings.append("Phát hiện giao dịch trùng (cùng ngày, nội dung, số tiền và loại).")

            thu, chi, _ = self.trans.balance(exclude_idx=exclude_idx)
            new_bal = (thu + record["amount"] - chi) if record["type"] == "Thu" else (thu - chi - record["amount"])
            if record["type"] == "Chi" and new_bal < 0:
                warnings.append(f"Sau giao dịch này số dư sẽ bị ÂM ({new_bal:,.0f}₫).")

            if warnings:
                detail = "\n• ".join(warnings)
                if not messagebox.askyesno("Cảnh báo xác nhận", f"Vui lòng xác nhận trước khi lưu:\n\n• {detail}\n\nTiếp tục lưu?"):
                    return None
            return record

        def xu_ly_them(self):
            rec = self._check_and_confirm()
            if not rec:
                return
            self.trans.them(rec)
            self.hien_thi_danh_sach()
            self.dat_lai_form()

        def xu_ly_sua(self):
            if self.muc_dang_sua is None:
                return
            if self.current_user["role"] != "admin":
                messagebox.showerror("Không đủ quyền", "Chỉ tài khoản Admin mới được phép chỉnh sửa giao dịch!")
                self.dat_lai_form()
                return
            rec = self._check_and_confirm(exclude_idx=self.muc_dang_sua)
            if not rec:
                return
            self.trans.sua(self.muc_dang_sua, rec)
            self.hien_thi_danh_sach()
            self.dat_lai_form()

        def xu_ly_xoa(self):
            sel = self.tree.selection()
            if not sel:
                messagebox.showwarning("Chú ý", "Hãy chọn ít nhất 1 giao dịch cần xóa!")
                return
            if messagebox.askyesno("Xác nhận xóa", f"Bạn có chắc chắn muốn xóa {len(sel)} giao dịch đã chọn?"):
                for iid in sorted((int(x) for x in sel), reverse=True):
                    self.trans.xoa(iid)
                self.hien_thi_danh_sach()
                self.dat_lai_form()

        def xu_ly_chon_bang(self, _e):
            sel = self.tree.selection()
            if not sel or self.current_user["role"] != "admin":
                return
            idx = int(sel[0])
            data = self.trans.transactions[idx]
            self.date_entry.delete(0, tk.END); self.date_entry.insert(0, data["date"])
            self.desc_entry.delete(0, tk.END); self.desc_entry.insert(0, data["desc"])
            self.amount_entry.delete(0, tk.END); self.amount_entry.insert(0, str(data["amount"]))
            self.type_combo.set(data["type"])
            self.muc_dang_sua = idx
            self.add_btn.config(text="LƯU SỬA", command=self.xu_ly_sua, bg=C_PRIMARY, activebackground=C_PRIMARY_H)
            if not (self.cancel_btn and self.cancel_btn.winfo_exists()):
                self.cancel_btn = self.btn(self.input_frame_ref, "HỦY", self.dat_lai_form, C_MUTED, "#475569")
                self.cancel_btn.grid(row=0, column=9, padx=4)

        def xu_ly_tim(self):
            k = self.search_entry.get().strip().lower()
            ftype = self.filter_type.get()
            res = [
                (i, t) for i, t in enumerate(self.trans.transactions)
                if (ftype == "Tất cả" or t["type"] == ftype)
                and (not k or k in t["desc"].lower() or k in t["date"] or k in str(t["amount"]))
            ]
            self.hien_thi_danh_sach(res)

        def xu_ly_api_auto(self):
            def worker():
                txt, val = self.api.lay_ty_gia()
                def update_ui():
                    if not self.root.winfo_exists():
                        return
                    if val:
                        self.usd_vnd_rate = val
                        self.lbl_rate.config(text=txt, fg="#34D399")
                        self.hien_thi_danh_sach()
                    else:
                        self.lbl_rate.config(text=txt, fg="#FBBF24")
                try:
                    self.root.after(0, update_ui)
                except tk.TclError:
                    pass

            threading.Thread(target=worker, daemon=True).start()
            self.root.after(3600000, self.xu_ly_api_auto)

    root = tk.Tk()
    AppGUI(root)
    root.mainloop()


def run_self_check():
    import tempfile
    # Kiem thu rang buoc ngay, so tien, noi dung, loai
    rec, err, warns = validate_transaction("2026-02-29", "Sai nam nhuan", "10000", "Chi")
    assert rec is None and err is not None
    rec, err, warns = validate_transaction("2024-02-29", "Dung nam nhuan", "150000", "Thu")
    assert rec is not None and err is None and not warns
    rec, err, warns = validate_transaction("2026-12-28", "Qua lon", "60000000", "Chi")
    assert rec is not None and any("giá trị lớn" in w for w in warns)
    rec, err, _ = validate_transaction("2026-12-28", "Am tien", "-500", "Chi")
    assert rec is None and err is not None
    rec, err, _ = validate_transaction("2026-12-28", "NaN tien", "nan", "Chi")
    assert rec is None and err is not None

    with tempfile.TemporaryDirectory() as tmp:
        dh = DataHandler(tmp)
        um = UserManager(dh)
        ok, _ = um.dang_ky("ab", "123456")
        assert not ok  # username qua ngan
        ok, _ = um.dang_ky("admin_1", "123")
        assert not ok  # mat khau < 6
        ok, _ = um.dang_ky("admin_1", "secret123")
        assert ok and um.users[0]["role"] == "admin"
        assert um.users[0]["password"].startswith("sha256$")
        assert um.dang_nhap("admin_1", "secret123") is not None
        assert um.dang_nhap("admin_1", "wrong") is None
        ok, _ = um.dang_ky("user_2", "secret456")
        assert ok and um.users[1]["role"] == "user"

        tm = TransactionManager(dh)
        tm.them({"date": "2026-12-01", "desc": "Luong", "amount": 1000000.0, "type": "Thu"})
        assert tm.is_duplicate({"date": "2026-12-01", "desc": "luong", "amount": 1000000.0, "type": "Thu"})
        thu, chi, bal = tm.balance()
        assert thu == 1000000.0 and chi == 0.0 and bal == 1000000.0
        for i in range(20):
            tm.them({"date": "2026-12-02", "desc": f"Item {i}", "amount": 1000.0, "type": "Chi"})
        backups = [f for f in os.listdir(dh.backup_dir) if f.startswith("transactions.json_")]
        assert len(backups) <= MAX_BACKUPS
    print("PYTHON_SELF_CHECK_OK")


if __name__ == "__main__":
    if "--test" in sys.argv:
        run_self_check()
    else:
        run_app()
