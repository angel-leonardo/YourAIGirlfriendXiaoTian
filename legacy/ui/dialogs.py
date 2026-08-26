"""
ui/dialogs.py - 对话框组件
"""
import re
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime


class DateSearchDialog:
    """按日期查找聊天记录"""
    def __init__(self, parent, on_search):
        self.on_search = on_search
        self.dlg = tk.Toplevel(parent)
        self.dlg.title("查找聊天记录")
        self.dlg.geometry("300x150")
        self.dlg.transient(parent)
        self.dlg.grab_set()

        frame = ttk.Frame(self.dlg, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="选择日期：").grid(row=0, column=0, sticky="w", pady=8)
        self.var_date = tk.StringVar()
        self.var_date.set(datetime.now().strftime("%Y-%m-%d"))
        date_entry = ttk.Entry(frame, textvariable=self.var_date, width=15)
        date_entry.grid(row=0, column=1, sticky="w", padx=(10, 0), pady=8)

        ttk.Button(frame, text="查找", command=self._search).grid(row=1, column=0, columnspan=2, pady=10)

    def _search(self):
        date_str = self.var_date.get().strip()
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
            messagebox.showwarning("格式错误", "请输入正确的日期格式，如 2026-07-28")
            return
        self.dlg.destroy()
        self.on_search(date_str)
