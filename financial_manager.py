# -------------------------------
# 1. Import và khai báo đường dẫn
# -------------------------------
import json, os, requests, tkinter as tk
import re 
from tkinter import ttk, messagebox, font
from datetime import datetime

# Cấu hình đường dẫn
DATA_DIR = "data"
TRAN_FILE = os.path.join(DATA_DIR, "transactions.json")
USER_FILE = os.path.join(DATA_DIR, "users.json")
RATE_FILE = os.path.join(DATA_DIR, "rates.json")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")

# -------------------------------
# 2. Lớp DataHandler (Xử lý dữ liệu nền tảng)
# -------------------------------
class DataHandler:
    def __init__(self):
        os.makedirs(BACKUP_DIR, exist_ok=True)
        for f in [TRAN_FILE, USER_FILE, RATE_FILE]:
            if not os.path.exists(f):
                with open(f, "w", encoding="utf-8") as fp:
                    json.dump([], fp)

    def doc_du_lieu(self, file):
        try:
            with open(file, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return [] 

    def ghi_du_lieu(self, file, data):
        try:
            old_data = self.doc_du_lieu(file)
            if old_data:
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                backup_name = os.path.join(BACKUP_DIR, f"{os.path.basename(file)}_{timestamp}.json")
                with open(backup_name, "w", encoding="utf-8") as b:
                    json.dump(old_data, b, indent=4, ensure_ascii=False)
        except FileNotFoundError:
            pass 

        with open(file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

# -------------------------------
# 3. Lớp UserManager (Quản lý User & Phân quyền)
# -------------------------------
class UserManager:
    def __init__(self, handler):
        self.handler = handler
        self.users = self.handler.doc_du_lieu(USER_FILE)

    def dang_nhap(self, username, password):
        for u in self.users:
            if u["username"] == username and u["password"] == password:
                return u 
        return None

    def dang_ky(self, username, password):
        if not username or not password:
            messagebox.showwarning("Lỗi", "Tên đăng nhập và mật khẩu không được để trống")
            return False
        if any(u["username"] == username for u in self.users):
            messagebox.showerror("Lỗi", "Tên đăng nhập đã tồn tại")
            return False
        
        role = "admin" if len(self.users) == 0 else "user"
        
        self.users.append({"username": username, "password": password, "role": role})
        self.handler.ghi_du_lieu(USER_FILE, self.users)
        messagebox.showinfo("Thành công", f"Đăng ký thành công! Vai trò: {role}")
        return True

# -------------------------------
# 4. Lớp TransactionManager (CRUD Giao dịch)
# -------------------------------
class TransactionManager:
    def __init__(self, handler):
        self.handler = handler
        self.transactions = self.handler.doc_du_lieu(TRAN_FILE)

    def them(self, trans):
        self.transactions.append(trans)
        self.handler.ghi_du_lieu(TRAN_FILE, self.transactions)

    def xoa(self, idx):
        try:
            del self.transactions[idx]
            self.handler.ghi_du_lieu(TRAN_FILE, self.transactions)
            return True
        except IndexError:
            return False
            
    def sua(self, idx, data):
        try:
            self.transactions[idx] = data
            self.handler.ghi_du_lieu(TRAN_FILE, self.transactions)
            return True
        except IndexError:
            return False

# -------------------------------
# 5. Lớp APIRate (API & Lưu lịch sử tỷ giá)
# -------------------------------
class APIRate:
    URL = "https://open.er-api.com/v6/latest/USD"
    
    def __init__(self, handler):
        self.handler = handler
        self.rates_history = self.handler.doc_du_lieu(RATE_FILE)

    def lay_ty_gia(self):
        try:
            r = requests.get(self.URL, timeout=10)
            data = r.json()
            
            if data.get("result") == "success":
                rate = data.get("rates", {}).get("VND")
                if rate:
                    rate_float = float(rate)
                    
                    record = {
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "rate": rate_float,
                        "base": "USD",
                        "target": "VND"
                    }
                    self.rates_history.append(record)
                    self.handler.ghi_du_lieu(RATE_FILE, self.rates_history)

                    rate_str = f"1 USD = {rate_float:,.2f} VND"
                    return (rate_str, rate_float)
            
            return ("Lỗi dữ liệu API", None)
        except Exception as e:
            print(f"API Error: {e}")
            return ("Lỗi kết nối", None)

# -------------------------------
# 6. Giao diện chính AppGUI
# -------------------------------
class AppGUI:
    def __init__(self, root):
        self.root = root
        self.root.geometry("1000x750")
        self.root.title("Financial Manager Pro")

        self.data = DataHandler()
        self.users = UserManager(self.data)
        self.trans = TransactionManager(self.data)
        self.api = APIRate(self.data)
        
        self.usd_vnd_rate = None 
        self.muc_dang_sua = None
        self.current_user = None 
        
        self.thiet_lap_style() 
        self.current_frame = None
        self.man_hinh_dang_nhap()

    def thiet_lap_style(self):
        """Cấu hình màu sắc, font chữ và theme"""
        self.style = ttk.Style()
        if "vista" in self.style.theme_names():
            self.style.theme_use('vista')
        elif "xpnative" in self.style.theme_names():
            self.style.theme_use('xpnative')
        else:
            self.style.theme_use('clam')
 
        try:
            self.FONT_NORMAL = font.Font(family="Segoe UI", size=10)
            self.FONT_BOLD = font.Font(family="Segoe UI", size=10, weight="bold")
            self.FONT_HEADER = font.Font(family="Segoe UI", size=12, weight="bold")
            self.FONT_TITLE = font.Font(family="Segoe UI", size=18, weight="bold")
        except:
            self.FONT_NORMAL = font.Font(family="Arial", size=10)
            self.FONT_BOLD = font.Font(family="Arial", size=10, weight="bold")
            self.FONT_HEADER = font.Font(family="Arial", size=12, weight="bold")
            self.FONT_TITLE = font.Font(family="Arial", size=18, weight="bold")

        self.style.configure(".", font=self.FONT_NORMAL)
        self.style.configure("Treeview.Heading", font=self.FONT_BOLD, rowheight=30)
        self.style.configure("Treeview", rowheight=28)
        self.style.configure("TLabelframe.Label", font=self.FONT_HEADER, foreground="#333")

        self.COLOR_PRIMARY = "#0d6efd"   
        self.COLOR_PRIMARY_HOVER = "#0b5ed7"
        self.COLOR_SUCCESS = "#198754"    
        self.COLOR_SUCCESS_HOVER = "#157347"
        self.COLOR_DANGER = "#dc3545"     
        self.COLOR_DANGER_HOVER = "#bb2d3b"
        self.COLOR_WARNING = "#ffc107"   
        self.COLOR_WARNING_HOVER = "#ffca2c"
        self.COLOR_SECONDARY = "#6c757d"  
        self.COLOR_SECONDARY_HOVER = "#5c636a"

    def xoa_man_hinh(self):
        if self.current_frame:
            self.current_frame.destroy()

    def tao_nut(self, parent, text, command, bg_color, hover_color, fg_color="white"):
        btn = tk.Button(parent, text=text, command=command, font=self.FONT_BOLD,
                        bg=bg_color, fg=fg_color, 
                        relief="raised", borderwidth=0, cursor="hand2",
                        activebackground=hover_color, activeforeground=fg_color,
                        padx=15, pady=8)
        btn.bind("<Enter>", lambda e: btn.config(bg=hover_color))
        btn.bind("<Leave>", lambda e: btn.config(bg=bg_color))
        return btn

    def man_hinh_dang_nhap(self):
        self.xoa_man_hinh()
        self.root.title("Đăng nhập Hệ thống")
        self.current_frame = tk.Frame(self.root, bg="#f0f2f5")
        self.current_frame.pack(expand=True, fill=tk.BOTH)
        login_box = tk.Frame(self.current_frame, bg="white", padx=40, pady=40, relief="raised", borderwidth=1)
        login_box.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
        tk.Label(login_box, text="FINANCIAL MANAGER", font=self.FONT_TITLE, bg="white", fg="#333").pack(pady=(0, 20))
        tk.Label(login_box, text="Tên đăng nhập:", font=self.FONT_BOLD, bg="white").pack(anchor=tk.W, pady=(10, 0))
        self.user_entry = ttk.Entry(login_box, width=35, font=self.FONT_NORMAL)
        self.user_entry.pack(pady=5, ipady=3)
        tk.Label(login_box, text="Mật khẩu:", font=self.FONT_BOLD, bg="white").pack(anchor=tk.W, pady=(10, 0))
        self.pass_entry = ttk.Entry(login_box, width=35, show="•", font=self.FONT_NORMAL)
        self.pass_entry.pack(pady=5, ipady=3)
        btn_frame = tk.Frame(login_box, bg="white")
        btn_frame.pack(pady=30)
        self.tao_nut(btn_frame, "ĐĂNG NHẬP", self.xu_ly_dang_nhap, self.COLOR_PRIMARY, self.COLOR_PRIMARY_HOVER).pack(side=tk.LEFT, padx=5)
        self.tao_nut(btn_frame, "ĐĂNG KÝ", self.xu_ly_dang_ky, self.COLOR_SUCCESS, self.COLOR_SUCCESS_HOVER).pack(side=tk.LEFT, padx=5)
        self.user_entry.focus()

    def xu_ly_dang_nhap(self):
        u = self.user_entry.get()
        p = self.pass_entry.get()
        user_info = self.users.dang_nhap(u, p)
        if user_info:
            self.current_user = user_info
            self.man_hinh_chinh()
        else:
            messagebox.showerror("Lỗi", "Sai thông tin đăng nhập!")

    def xu_ly_dang_ky(self):
        u = self.user_entry.get()
        p = self.pass_entry.get()
        if self.users.dang_ky(u, p):
            self.pass_entry.delete(0, tk.END)

    def man_hinh_chinh(self):
        self.xoa_man_hinh()
        role = "Quản trị viên" if self.current_user['role'] == 'admin' else "Người dùng"
        self.root.title(f"Quản lý tài chính - {self.current_user['username']} ({role})")
        self.current_frame = ttk.Frame(self.root)
        self.current_frame.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(self.current_frame, bg=self.COLOR_PRIMARY, height=60)
        header.pack(fill=tk.X)
        tk.Label(header, text="QUẢN LÝ THU CHI CÁ NHÂN", font=self.FONT_TITLE, bg=self.COLOR_PRIMARY, fg="white").pack(side=tk.LEFT, padx=20, pady=10)
        logout_btn = tk.Button(header, text="Đăng xuất", command=self.man_hinh_dang_nhap, 
                               font=self.FONT_BOLD, bg="white", fg=self.COLOR_DANGER, relief="flat")
        logout_btn.pack(side=tk.RIGHT, padx=20, pady=10)

        content = ttk.Frame(self.current_frame, padding=10)
        content.pack(fill=tk.BOTH, expand=True)

        input_frame = ttk.LabelFrame(content, text="Thông tin giao dịch", padding=15)
        input_frame.pack(fill=tk.X, pady=(0, 10))
        self.input_frame_ref = input_frame
        input_frame.columnconfigure(1, weight=1)
        input_frame.columnconfigure(3, weight=2)
        input_frame.columnconfigure(5, weight=1)
        input_frame.columnconfigure(7, weight=1)

        ttk.Label(input_frame, text="Ngày (YYYY-MM-DD):").grid(row=0, column=0, padx=5, pady=10, sticky=tk.W)
        self.date_entry = ttk.Entry(input_frame)
        self.date_entry.insert(0, datetime.now().strftime('%Y-%m-%d'))
        self.date_entry.grid(row=0, column=1, padx=5, pady=10, sticky=tk.EW)

        ttk.Label(input_frame, text="Nội dung:").grid(row=0, column=2, padx=15, pady=10, sticky=tk.W)
        self.desc_entry = ttk.Entry(input_frame)
        self.desc_entry.grid(row=0, column=3, padx=5, pady=10, sticky=tk.EW)

        ttk.Label(input_frame, text="Số tiền (VND):").grid(row=0, column=4, padx=15, pady=10, sticky=tk.W)
        self.amount_entry = ttk.Entry(input_frame)
        self.amount_entry.grid(row=0, column=5, padx=5, pady=10, sticky=tk.EW)

        ttk.Label(input_frame, text="Loại:").grid(row=0, column=6, padx=15, pady=10, sticky=tk.W)
        self.type_combo = ttk.Combobox(input_frame, values=["Chi", "Thu"], state="readonly", width=10)
        self.type_combo.current(0)
        self.type_combo.grid(row=0, column=7, padx=5, pady=10, sticky=tk.EW)

        self.add_btn = self.tao_nut(input_frame, "THÊM MỚI", self.xu_ly_them, self.COLOR_SUCCESS, self.COLOR_SUCCESS_HOVER)
        self.add_btn.grid(row=0, column=8, padx=(20, 5), pady=5, sticky=tk.NS)

        action_frame = ttk.Frame(content)
        action_frame.pack(fill=tk.X, pady=5)
        search_frm = ttk.Frame(action_frame)
        search_frm.pack(side=tk.LEFT)
        ttk.Label(search_frm, text="Tìm kiếm:").pack(side=tk.LEFT, padx=(0, 5))
        self.search_entry = ttk.Entry(search_frm, width=30)
        self.search_entry.pack(side=tk.LEFT, padx=5)
        self.tao_nut(search_frm, "Tìm", self.xu_ly_tim, self.COLOR_WARNING, self.COLOR_WARNING_HOVER, "black").pack(side=tk.LEFT, padx=5)
        self.tao_nut(search_frm, "Làm mới", self.hien_thi_danh_sach, self.COLOR_SECONDARY, self.COLOR_SECONDARY_HOVER).pack(side=tk.LEFT, padx=5)

        if self.current_user['role'] == 'admin':
            self.del_btn = self.tao_nut(action_frame, "XÓA MỤC CHỌN", self.xu_ly_xoa, self.COLOR_DANGER, self.COLOR_DANGER_HOVER)
            self.del_btn.pack(side=tk.RIGHT)
        else:
            ttk.Label(action_frame, text="[Chỉ xem & Thêm]", foreground="gray", font=self.FONT_BOLD).pack(side=tk.RIGHT, padx=10)

        tree_frame = ttk.Frame(content)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        cols = ("date", "desc", "amount", "type")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="extended")
        self.tree.heading("date", text="Ngày giao dịch")
        self.tree.heading("desc", text="Nội dung chi tiết")
        self.tree.heading("amount", text="Số tiền (VND)")
        self.tree.heading("type", text="Loại")
        self.tree.column("date", width=150, anchor=tk.CENTER)
        self.tree.column("desc", width=400)
        self.tree.column("amount", width=180, anchor=tk.E)
        self.tree.column("type", width=100, anchor=tk.CENTER)
        sb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tree.bind('<<TreeviewSelect>>', self.xu_ly_chon_bang)

        footer = tk.Frame(self.current_frame, bg="#f8f9fa", height=50)
        footer.pack(fill=tk.X, side=tk.BOTTOM)
        self.lbl_thu = tk.Label(footer, text="Thu: 0", font=self.FONT_HEADER, bg="#f8f9fa", fg=self.COLOR_SUCCESS)
        self.lbl_thu.pack(side=tk.LEFT, padx=20, pady=10)
        self.lbl_chi = tk.Label(footer, text="Chi: 0", font=self.FONT_HEADER, bg="#f8f9fa", fg=self.COLOR_DANGER)
        self.lbl_chi.pack(side=tk.LEFT, padx=20, pady=10)
        self.lbl_du = tk.Label(footer, text="Dư: 0", font=self.FONT_HEADER, bg="#f8f9fa", fg=self.COLOR_PRIMARY)
        self.lbl_du.pack(side=tk.LEFT, padx=20, pady=10)
        self.lbl_usd = tk.Label(footer, text="($ 0.00 USD)", font=self.FONT_BOLD, bg="#f8f9fa", fg="#6f42c1")
        self.lbl_usd.pack(side=tk.LEFT, padx=10, pady=10)
        self.lbl_rate = tk.Label(footer, text="Đang tải tỷ giá...", font=("Segoe UI", 9, "italic"), bg="#f8f9fa", fg="#666")
        self.lbl_rate.pack(side=tk.RIGHT, padx=20, pady=10)

        self.hien_thi_danh_sach()
        self.xu_ly_api_auto()

    def hien_thi_danh_sach(self, source=None):
        for item in self.tree.get_children():
            self.tree.delete(item)
        data = source if source else list(enumerate(self.trans.transactions))
        total_thu, total_chi = 0, 0
        for i, trans in reversed(data):
            amt = trans['amount']
            if trans['type'] == 'Thu':
                total_thu += amt
                tag = 'thu'
            else:
                total_chi += amt
                tag = 'chi'
            self.tree.insert("", "end", iid=i, values=(trans['date'], trans['desc'], f"{amt:,.0f}", trans['type']), tags=(tag,))
        self.tree.tag_configure('thu', foreground=self.COLOR_SUCCESS)
        self.tree.tag_configure('chi', foreground=self.COLOR_DANGER)
        self.lbl_thu.config(text=f"Tổng thu: {total_thu:,.0f} VND")
        self.lbl_chi.config(text=f"Tổng chi: {total_chi:,.0f} VND")
        bal = total_thu - total_chi
        self.lbl_du.config(text=f"Số dư: {bal:,.0f} VND")
        if self.usd_vnd_rate:
            self.lbl_usd.config(text=f"(~ $ {bal/self.usd_vnd_rate:,.2f} USD)")

    def dat_lai_form(self):
        self.muc_dang_sua = None
        self.desc_entry.delete(0, tk.END)
        self.amount_entry.delete(0, tk.END)
        self.date_entry.delete(0, tk.END); self.date_entry.insert(0, datetime.now().strftime('%Y-%m-%d'))
        self.add_btn.config(text="THÊM MỚI", command=self.xu_ly_them, bg=self.COLOR_SUCCESS, activebackground=self.COLOR_SUCCESS_HOVER)
        if hasattr(self, 'cancel_btn'): self.cancel_btn.destroy()

    def xu_ly_them(self):
        # 1. Lấy dữ liệu từ giao diện
        d = self.date_entry.get().strip() 
        desc = self.desc_entry.get().strip()
        amt = self.amount_entry.get().strip()
        typ = self.type_combo.get()

        # 2. KIỂM TRA ĐỊNH DẠNG NGÀY (Regex)
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
            messagebox.showwarning("Lỗi", "Ngày sai định dạng YYYY-MM-DD (Ví dụ: 2025-12-31)")
            return

        # 3. KIỂM TRA LOGIC NGÀY THÁNG 
        try:
            parts = d.split('-')
            nam = int(parts[0])
            thang = int(parts[1])
            ngay = int(parts[2])

           
            print(f"Đang kiểm tra: Năm {nam}, Tháng {thang}, Ngày {ngay}")

            # Kiểm tra tháng 1-12
            if thang < 1 or thang > 12:
                messagebox.showwarning("Lỗi", f"Tháng {thang} không tồn tại!")
                return

            # Xác định ngày tối đa của tháng đó
            ngay_max = 31
            if thang in [4, 6, 9, 11]:
                ngay_max = 30
            elif thang == 2:
                # Logic năm nhuận chuẩn xác
                if (nam % 400 == 0) or (nam % 4 == 0 and nam % 100 != 0):
                    ngay_max = 29
                else:
                    ngay_max = 28
            
            print(f"-> Tháng {thang} có max {ngay_max} ngày.") # Debug

            # SO SÁNH QUAN TRỌNG
            if ngay < 1 or ngay > ngay_max:
                messagebox.showwarning("Lỗi ngày", f"Tháng {thang}/{nam} chỉ có từ 1 đến {ngay_max} ngày.\nBạn nhập: {ngay}")
                return # <--- Lệnh này CHẮC CHẮN chặn việc lưu xuống dưới

        except ValueError:
            messagebox.showwarning("Lỗi", "Dữ liệu ngày tháng không phải là số!")
            return

        # 4. KIỂM TRA TIỀN VÀ NỘI DUNG
        if not desc:
            messagebox.showwarning("Thiếu thông tin", "Chưa nhập nội dung chi tiêu!")
            return
            
        try:
            amt = float(amt)
            if amt <= 0:
                messagebox.showwarning("Lỗi", "Số tiền phải lớn hơn 0")
                return
        except ValueError:
            messagebox.showwarning("Lỗi", "Số tiền phải là con số hợp lệ!")
            return 
        
        # 5. LƯU DỮ LIỆU (Chỉ chạy khi tất cả các lệnh return ở trên KHÔNG bị kích hoạt)
        print("-> Dữ liệu hợp lệ, đang lưu...") # Debug
        self.trans.them({"date": d, "desc": desc, "amount": amt, "type": typ})
        self.hien_thi_danh_sach()
        self.dat_lai_form()
    def xu_ly_xoa(self):
        sel = self.tree.selection()
        if not sel: return messagebox.showwarning("Chú ý", "Hãy chọn dòng cần xóa!")
        if messagebox.askyesno("Xác nhận", "Bạn có chắc muốn xóa các mục đã chọn?"):
            for iid in sorted([int(x) for x in sel], reverse=True):
                self.trans.xoa(iid)
            self.hien_thi_danh_sach()
            self.dat_lai_form()

    def xu_ly_chon_bang(self, e):
        sel = self.tree.selection()
        if not sel: return
        idx = int(sel[0])
        data = self.trans.transactions[idx]
        self.date_entry.delete(0, tk.END); self.date_entry.insert(0, data['date'])
        self.desc_entry.delete(0, tk.END); self.desc_entry.insert(0, data['desc'])
        self.amount_entry.delete(0, tk.END); self.amount_entry.insert(0, data['amount'])
        self.type_combo.set(data['type'])
        self.muc_dang_sua = idx
        self.add_btn.config(text="LƯU SỬA", command=self.xu_ly_sua, bg=self.COLOR_PRIMARY, activebackground=self.COLOR_PRIMARY_HOVER)
        if not hasattr(self, 'cancel_btn') or not self.cancel_btn.winfo_exists():
            self.cancel_btn = self.tao_nut(self.input_frame_ref, "HỦY", self.dat_lai_form, self.COLOR_SECONDARY, self.COLOR_SECONDARY_HOVER)
            self.cancel_btn.grid(row=0, column=9, padx=5, sticky=tk.NS)

    def xu_ly_sua(self):
        # 0. Kiểm tra xem có đang chọn dòng nào để sửa không
        if self.muc_dang_sua is None: 
            return

        # 1. LẤY DỮ LIỆU
        d = self.date_entry.get().strip()
        desc = self.desc_entry.get().strip()
        amt = self.amount_entry.get().strip()
        typ = self.type_combo.get()

        # 2. KIỂM TRA ĐỊNH DẠNG (Regex)
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
            messagebox.showwarning("Lỗi", "Ngày sai định dạng YYYY-MM-DD")
            return

        # 3. KIỂM TRA LOGIC NGÀY 
        try:
            parts = d.split('-')
            nam = int(parts[0])
            thang = int(parts[1])
            ngay = int(parts[2])

            # Kiểm tra tháng
            if thang < 1 or thang > 12:
                messagebox.showwarning("Lỗi", "Tháng phải từ 1 đến 12")
                return

            # Tính ngày tối đa của tháng đó
            ngay_max = 31
            if thang in [4, 6, 9, 11]:
                ngay_max = 30
            elif thang == 2:
                # Logic năm nhuận
                if (nam % 400 == 0) or (nam % 4 == 0 and nam % 100 != 0):
                    ngay_max = 29
                else:
                    ngay_max = 28
            
 
            if ngay < 1 or ngay > ngay_max:
                messagebox.showwarning("Lỗi ngày", f"Tháng {thang}/{nam} chỉ có từ 1 đến {ngay_max} ngày.\nBạn nhập: {ngay}")
                return # <--- Dừng lại ngay, không cho lưu

        except ValueError:
            messagebox.showwarning("Lỗi", "Ngày tháng phải là số!")
            return

        # 4. KIỂM TRA TIỀN & NỘI DUNG
        if not desc:
            messagebox.showwarning("Thiếu thông tin", "Chưa nhập nội dung!")
            return

        try:
            amt_float = float(amt)
            if amt_float <= 0: raise ValueError
        except:
            messagebox.showwarning("Lỗi", "Số tiền phải là con số > 0!")
            return

        # 5. LƯU SỬA (Chỉ chạy khi mọi thứ ở trên đã OK)
        self.trans.sua(self.muc_dang_sua, {"date": d, "desc": desc, "amount": amt_float, "type": typ})
        self.hien_thi_danh_sach()
        self.dat_lai_form()
    def xu_ly_tim(self):
        k = self.search_entry.get().lower()
        if not k: return self.hien_thi_danh_sach()
        res = []
        for i, t in enumerate(self.trans.transactions):
            if k in t['desc'].lower() or k in t['date'] or k in str(t['amount']):
                res.append((i, t))
        self.hien_thi_danh_sach(res)

    def xu_ly_api_auto(self):
        txt, val = self.api.lay_ty_gia()
        if val:
            self.usd_vnd_rate = val
            self.lbl_rate.config(text=f"Tỷ giá hôm nay: {txt}", fg="#198754", font=("Segoe UI", 10, "bold italic"))
            self.hien_thi_danh_sach()
        else:
            self.lbl_rate.config(text="Không thể cập nhật tỷ giá", fg="#dc3545")
        self.root.after(3600000, self.xu_ly_api_auto)
