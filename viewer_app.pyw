import os
import sys
import time
import win32gui
import win32process
import psutil
from pynput import keyboard
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import messagebox, ttk

# --- CẤU HÌNH ---
# Đường dẫn lưu trữ trong AppData để ẩn và lưu trữ lâu dài
APPDATA_DIR = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), "System31")
LOG_FILE_PATH = os.path.join(APPDATA_DIR, "System31.txt")
SCREENSHOTS_DIR = os.path.join(APPDATA_DIR, "System31_screenshots")

# Đảm bảo các thư mục/file tồn tại để tránh lỗi
os.makedirs(APPDATA_DIR, exist_ok=True)
if not os.path.exists(LOG_FILE_PATH):
    try:
        with open(LOG_FILE_PATH, "w", encoding="utf-8") as f:
            pass
    except Exception:
        pass

os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

def load_logs_from_file():
    if os.path.exists(LOG_FILE_PATH):
        try:
            with open(LOG_FILE_PATH, "r", encoding="utf-8") as f:
                return f.read()
        except Exception:
            return "[!] Lỗi: Không thể đọc file nhật ký."
    return "[i] Chưa có nhật ký hoạt động nào được ghi nhận."

def get_screenshots_list():
    if not os.path.exists(SCREENSHOTS_DIR):
        return []
    try:
        files = [f for f in os.listdir(SCREENSHOTS_DIR) if f.lower().endswith('.png')]
        files.sort(reverse=True)  # Mới nhất xếp trước
        return files
    except Exception:
        return []

# Trạng thái ứng dụng
main_root_instance = None
current_visible_window = None  # "main", or None (hidden)

# Hằng số giao diện
BG_MAIN = "#121212"
BG_CARD = "#1e1e1e"
BG_INPUT = "#2d2d2d"
FG_MAIN = "#e0e0e0"
FG_MUTED = "#888888"
ACCENT = "#00adb5"
ACCENT_HOVER = "#00f5ff"
BORDER_COLOR = "#333333"

# --- XỬ LÝ HOTKEY ĐỂ HIỆN LẠI GIAO DIỆN ---
pressed_keys = set()

def on_press(key):
    global current_visible_window
    try:
        if key == keyboard.Key.ctrl_l or key == keyboard.Key.ctrl_r:
            pressed_keys.add('ctrl')
        elif key == keyboard.Key.alt_l or key == keyboard.Key.alt_r:
            pressed_keys.add('alt')
        elif key == keyboard.Key.shift_l or key == keyboard.Key.shift_r:
            pressed_keys.add('shift')
        elif hasattr(key, 'char') and key.char is not None:
            pressed_keys.add(key.char.lower())
            
        if 'ctrl' in pressed_keys and 'alt' in pressed_keys and 'shift' in pressed_keys and 'k' in pressed_keys:
            show_main_from_background()
    except Exception:
        pass

def on_release(key):
    try:
        if key == keyboard.Key.ctrl_l or key == keyboard.Key.ctrl_r:
            pressed_keys.discard('ctrl')
        elif key == keyboard.Key.alt_l or key == keyboard.Key.alt_r:
            pressed_keys.discard('alt')
        elif key == keyboard.Key.shift_l or key == keyboard.Key.shift_r:
            pressed_keys.discard('shift')
        elif hasattr(key, 'char') and key.char is not None:
            pressed_keys.discard(key.char.lower())
    except Exception:
        pass

class MainApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Trình Quản Lý Nhật Ký Giám Sát")
        self.root.geometry("1100x700")
        self.root.configure(bg=BG_MAIN)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_background)
        
        self.screenshots = []
        self.create_layout()
        self.load_data()

    def create_layout(self):
        header = tk.Frame(self.root, bg=BG_CARD, height=60, bd=0, highlightthickness=0)
        header.pack(fill=tk.X, side=tk.TOP)
        header.pack_propagate(False)
        
        tk.Label(
            header, 
            text="ACTIVITY MONITORING PORTAL (PERSISTENT FILE MODE)", 
            font=("Segoe UI", 12, "bold"), 
            bg=BG_CARD, 
            fg=ACCENT
        ).pack(side=tk.LEFT, padx=20, pady=15)
        
        # Nút ẩn xuống khay/nền
        self.btn_hide = tk.Button(
            header, 
            text="🔌 Chạy Ngầm", 
            command=self.hide_to_background, 
            font=("Segoe UI", 9, "bold"),
            bg="#d9534f", 
            fg="white", 
            activebackground="#c9302c",
            activeforeground="white",
            relief=tk.FLAT,
            bd=0,
            padx=15,
            cursor="hand2"
        )
        self.btn_hide.pack(side=tk.RIGHT, padx=10, pady=12)

        self.btn_refresh = tk.Button(
            header, 
            text="🔄 Tải Lại", 
            command=self.load_data, 
            font=("Segoe UI", 9, "bold"),
            bg=ACCENT, 
            fg="#121212", 
            activebackground=ACCENT_HOVER,
            activeforeground="#121212",
            relief=tk.FLAT,
            bd=0,
            padx=15,
            cursor="hand2"
        )
        self.btn_refresh.pack(side=tk.RIGHT, padx=10, pady=12)
        self.btn_refresh.bind("<Enter>", lambda e: self.btn_refresh.configure(bg=ACCENT_HOVER))
        self.btn_refresh.bind("<Leave>", lambda e: self.btn_refresh.configure(bg=ACCENT))

        workspace = tk.Frame(self.root, bg=BG_MAIN)
        workspace.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        # Cột Trái
        left_panel = tk.Frame(workspace, bg=BG_CARD, bd=1, highlightbackground=BORDER_COLOR, highlightthickness=1)
        left_panel.place(relx=0.0, rely=0.0, relwidth=0.58, relheight=1.0)
        
        title_left = tk.Label(
            left_panel, 
            text=" Nhật ký hoạt động ghi nhận trên file", 
            font=("Segoe UI", 11, "bold"), 
            bg=BG_CARD, 
            fg=ACCENT,
            anchor="w"
        )
        title_left.pack(fill=tk.X, padx=15, pady=12)
        
        log_container = tk.Frame(left_panel, bg=BG_CARD)
        log_container.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 15))
        
        self.log_text = tk.Text(
            log_container, 
            wrap=tk.WORD, 
            font=("Consolas", 10), 
            bg=BG_INPUT, 
            fg=FG_MAIN, 
            insertbackground=FG_MAIN,
            relief=tk.FLAT, 
            bd=0
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)
        
        scrollbar_log = ttk.Scrollbar(log_container, orient=tk.VERTICAL, command=self.log_text.yview)
        scrollbar_log.pack(fill=tk.Y, side=tk.RIGHT)
        self.log_text.configure(yscrollcommand=scrollbar_log.set)
        
        # Cột Phải
        right_panel = tk.Frame(workspace, bg=BG_CARD, bd=1, highlightbackground=BORDER_COLOR, highlightthickness=1)
        right_panel.place(relx=0.6, rely=0.0, relwidth=0.4, relheight=1.0)
        
        title_right = tk.Label(
            right_panel, 
            text=" Ảnh chụp màn hình lưu trên ổ đĩa", 
            font=("Segoe UI", 11, "bold"), 
            bg=BG_CARD, 
            fg=ACCENT,
            anchor="w"
        )
        title_right.pack(fill=tk.X, padx=15, pady=12)

        self.image_container = tk.Frame(right_panel, bg=BG_INPUT, bd=1, highlightbackground=BORDER_COLOR, highlightthickness=1)
        self.image_container.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 10))
        
        self.image_label = tk.Label(
            self.image_container, 
            text="Chọn ảnh từ danh sách bên dưới để xem", 
            font=("Segoe UI", 10), 
            bg=BG_INPUT, 
            fg=FG_MUTED
        )
        self.image_label.pack(fill=tk.BOTH, expand=True)

        listbox_container = tk.Frame(right_panel, bg=BG_CARD)
        listbox_container.pack(fill=tk.X, side=tk.BOTTOM, padx=15, pady=(0, 15))
        
        self.file_listbox = tk.Listbox(
            listbox_container, 
            height=6, 
            font=("Segoe UI", 9), 
            bg=BG_INPUT, 
            fg=FG_MAIN, 
            selectbackground=ACCENT,
            selectforeground="#121212",
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0
        )
        self.file_listbox.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)
        self.file_listbox.bind('<<ListboxSelect>>', self.show_image)
        
        scrollbar_list = ttk.Scrollbar(listbox_container, orient=tk.VERTICAL, command=self.file_listbox.yview)
        scrollbar_list.pack(fill=tk.Y, side=tk.RIGHT)
        self.file_listbox.configure(yscrollcommand=scrollbar_list.set)

    def load_data(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete('1.0', tk.END)
        logs = load_logs_from_file()
        self.log_text.insert(tk.END, logs)
        self.log_text.config(state=tk.DISABLED)
        
        self.file_listbox.delete(0, tk.END)
        self.screenshots = get_screenshots_list()
        if self.screenshots:
            for idx, filename in enumerate(self.screenshots):
                try:
                    parts = filename.replace("screenshot_", "").replace(".png", "").split("_")
                    date_part = parts[0]
                    time_part = parts[1]
                    formatted_time = f"{time_part[0:2]}:{time_part[2:4]}:{time_part[4:6]} ({date_part[6:8]}/{date_part[4:6]}/{date_part[0:4]})"
                except Exception:
                    formatted_time = filename
                self.file_listbox.insert(tk.END, f"{idx + 1}. {formatted_time}")
        else:
            self.file_listbox.insert(tk.END, "Không có ảnh nào trên ổ đĩa")

    def show_image(self, event):
        selection = self.file_listbox.curselection()
        if not selection:
            return
        
        idx_str = self.file_listbox.get(selection[0])
        if idx_str == "Không có ảnh nào trên ổ đĩa":
            return
            
        try:
            idx = selection[0]
            filename = self.screenshots[idx]
            filepath = os.path.join(SCREENSHOTS_DIR, filename)
            
            img = Image.open(filepath)
            
            container_w = self.image_container.winfo_width()
            container_h = self.image_container.winfo_height()
            if container_w <= 10 or container_h <= 10:
                container_w = 400
                container_h = 350
                
            img_copy = img.copy()
            img_copy.thumbnail((container_w - 20, container_h - 20))
            photo = ImageTk.PhotoImage(img_copy)
            
            self.image_label.config(image=photo, text="")
            self.image_label.image = photo 
        except Exception as e:
            self.image_label.config(image="", text=f"[!] Lỗi: Không thể tải hình ảnh này.\n{str(e)}")

    def hide_to_background(self):
        global current_visible_window
        self.root.withdraw()
        current_visible_window = None

def show_main_from_background():
    global current_visible_window, main_root_instance
    if current_visible_window == "main":
        return
        
    current_visible_window = "main"
    if main_root_instance is None:
        open_main_app()
    else:
        main_root_instance.deiconify()
        if hasattr(main_root_instance, 'app_ref'):
            main_root_instance.app_ref.load_data()

def open_main_app():
    global current_visible_window, main_root_instance
    current_visible_window = "main"
    if main_root_instance is None:
        main_root_instance = tk.Tk()
        style = ttk.Style()
        style.theme_use('clam')
        style.configure(
            "Vertical.TScrollbar", 
            gripcount=0, 
            background="#333333", 
            troughcolor="#1e1e1e", 
            bordercolor="#1e1e1e", 
            lightcolor="#333333", 
            darkcolor="#333333", 
            arrowsize=12
        )
        style.map(
            "Vertical.TScrollbar", 
            background=[('active', ACCENT), ('pressed', ACCENT)]
        )
        app = MainApp(main_root_instance)
        main_root_instance.app_ref = app
        main_root_instance.mainloop()
    else:
        main_root_instance.deiconify()
        if hasattr(main_root_instance, 'app_ref'):
            main_root_instance.app_ref.load_data()

if __name__ == "__main__":
    # Kích hoạt listener phím bấm để hiện lại giao diện khi gõ Hotkey (Ctrl + Alt + Shift + K)
    keyboard_listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    keyboard_listener.start()

    # Mở thẳng giao diện chính
    open_main_app()