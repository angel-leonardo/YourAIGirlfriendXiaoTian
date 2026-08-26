"""
settings.py - 设置持久化 + 设置对话框
"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

from config import SETTINGS_FILE


def load_settings():
    """从 settings.ini 加载设置，缺省值自动填充"""
    defaults = {
        "heartbeat_min": "5",
        "heartbeat_max": "10",
        "heartbeat_enabled": "true",
        "sleep_start": "0",
        "sleep_end": "8",
        "cleanup_rate": "5",
        "reaction_min": "1",
        "reaction_max": "5",
        "page_size": "100",
        # v0.4 新增
        "heartbeat_preset_ratio": "30",
        "heartbeat_news_ratio": "35",
        "heartbeat_personalized_ratio": "35",
        "daily_share_enabled": "true",
        "daily_share_min": "1",
        "daily_share_max": "2",
        # v0.6 新增
        "interrupt_drop_ratio": "60",  # 被打断时丢包概率
        "bg_color": "#f5f5f5",
        "bg_image_path": "",
        # v0.8 新增
        "identity": "大学生",            # 小甜的身份
        "script_share_ratio": "40",      # 心跳时剧本分享概率(%)
    }
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    key, val = line.split("=", 1)
                    defaults[key.strip()] = val.strip()
    return defaults


def save_settings(settings):
    """将设置写入 settings.ini"""
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        for k, v in settings.items():
            f.write(f"{k}={v}\n")


class SettingsDialog:
    """设置对话框"""
    def __init__(self, parent, settings, on_save):
        self.settings = settings
        self.on_save = on_save
        self.dlg = tk.Toplevel(parent)
        self.dlg.title("设置")
        self.dlg.geometry("380x620")
        self.dlg.transient(parent)
        self.dlg.grab_set()

        frame = ttk.Frame(self.dlg, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        row = 0
        def _add(label, widget):
            nonlocal row
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4)
            widget.grid(row=row, column=1, sticky="ew", padx=(10, 0), pady=4)
            row += 1

        self.var_min = tk.StringVar(value=settings.get("heartbeat_min", "5"))
        self.var_max = tk.StringVar(value=settings.get("heartbeat_max", "10"))
        self.var_enabled = tk.BooleanVar(value=settings.get("heartbeat_enabled", "true").lower() == "true")
        self.var_sleep_start = tk.StringVar(value=settings.get("sleep_start", "0"))
        self.var_sleep_end = tk.StringVar(value=settings.get("sleep_end", "8"))
        self.var_cleanup = tk.StringVar(value=settings.get("cleanup_rate", "5"))
        self.var_reaction_min = tk.StringVar(value=settings.get("reaction_min", "1"))
        self.var_reaction_max = tk.StringVar(value=settings.get("reaction_max", "5"))
        self.var_page_size = tk.StringVar(value=settings.get("page_size", "100"))
        # v0.4 新增
        self.var_preset_ratio = tk.StringVar(value=settings.get("heartbeat_preset_ratio", "30"))
        self.var_news_ratio = tk.StringVar(value=settings.get("heartbeat_news_ratio", "35"))
        self.var_personalized_ratio = tk.StringVar(value=settings.get("heartbeat_personalized_ratio", "35"))
        self.var_daily_share = tk.BooleanVar(value=settings.get("daily_share_enabled", "true").lower() == "true")
        self.var_daily_min = tk.StringVar(value=settings.get("daily_share_min", "1"))
        self.var_daily_max = tk.StringVar(value=settings.get("daily_share_max", "2"))
        # v0.6 新增
        self.var_drop_ratio = tk.StringVar(value=settings.get("interrupt_drop_ratio", "60"))
        self.var_bg_color = tk.StringVar(value=settings.get("bg_color", "#f5f5f5"))

        # 分隔：心跳
        ttk.Label(frame, text="── Heartbeat ──", font=("Microsoft YaHei", 9, "bold")).grid(
            row=row, column=0, columnspan=2, pady=(0, 4), sticky="w")
        row += 1

        _add("最小间隔(分钟)", ttk.Entry(frame, textvariable=self.var_min, width=10))
        _add("最大间隔(分钟)", ttk.Entry(frame, textvariable=self.var_max, width=10))
        _add("开关", ttk.Checkbutton(frame, variable=self.var_enabled))

        # v0.4: 话题比例
        _add("预设话题比例(%)", ttk.Entry(frame, textvariable=self.var_preset_ratio, width=10))
        _add("新闻热点比例(%)", ttk.Entry(frame, textvariable=self.var_news_ratio, width=10))
        _add("个性化话题比例(%)", ttk.Entry(frame, textvariable=self.var_personalized_ratio, width=10))

        # 分隔：每日分享
        ttk.Label(frame, text="── 每日内容分享 ──", font=("Microsoft YaHei", 9, "bold")).grid(
            row=row, column=0, columnspan=2, pady=(8, 4), sticky="w")
        row += 1

        _add("开关", ttk.Checkbutton(frame, variable=self.var_daily_share))
        _add("每日最少分享数", ttk.Entry(frame, textvariable=self.var_daily_min, width=10))
        _add("每日最多分享数", ttk.Entry(frame, textvariable=self.var_daily_max, width=10))

        # 分隔：v0.6 聊天设置
        ttk.Label(frame, text="── 聊天设置 (v0.6) ──", font=("Microsoft YaHei", 9, "bold")).grid(
            row=row, column=0, columnspan=2, pady=(8, 4), sticky="w")
        row += 1

        _add("被打断丢包概率(%)", ttk.Entry(frame, textvariable=self.var_drop_ratio, width=10))

        # 背景设置按钮
        bg_frame = ttk.Frame(frame)
        bg_frame.grid(row=row, column=0, columnspan=2, pady=4, sticky="ew")
        ttk.Button(bg_frame, text="选择背景颜色", command=self._choose_bg_color).pack(side="left", padx=2)
        ttk.Button(bg_frame, text="选择背景图片", command=self._choose_bg_image).pack(side="left", padx=2)
        row += 1

        # 分隔：睡眠
        ttk.Label(frame, text="── 睡眠模式 ──", font=("Microsoft YaHei", 9, "bold")).grid(
            row=row, column=0, columnspan=2, pady=(8, 4), sticky="w")
        row += 1

        _add("睡眠开始(小时)", ttk.Entry(frame, textvariable=self.var_sleep_start, width=10))
        _add("睡眠结束(小时)", ttk.Entry(frame, textvariable=self.var_sleep_end, width=10))
        _add("记忆清理率(%)", ttk.Entry(frame, textvariable=self.var_cleanup, width=10))

        # 分隔：其他
        ttk.Label(frame, text="── 其他 ──", font=("Microsoft YaHei", 9, "bold")).grid(
            row=row, column=0, columnspan=2, pady=(8, 4), sticky="w")
        row += 1

        _add("反应延迟 最小(秒)", ttk.Entry(frame, textvariable=self.var_reaction_min, width=10))
        _add("反应延迟 最大(秒)", ttk.Entry(frame, textvariable=self.var_reaction_max, width=10))
        _add("每次加载消息数", ttk.Entry(frame, textvariable=self.var_page_size, width=10))

        ttk.Button(frame, text="保存", command=self._save).grid(row=row, column=0, columnspan=2, pady=15)
        frame.columnconfigure(1, weight=1)

    def _choose_bg_color(self):
        """选择背景颜色"""
        from tkinter import colorchooser
        color = colorchooser.askcolor(title="选择背景颜色", initialcolor=self.var_bg_color.get())
        if color[1]:
            self.var_bg_color.set(color[1])
            self.settings["bg_color"] = color[1]
            self.settings["bg_image_path"] = ""

    def _choose_bg_image(self):
        """选择背景图片"""
        from tkinter import filedialog
        file_path = filedialog.askopenfilename(
            title="选择背景图片",
            filetypes=[
                ("图片文件", "*.jpg *.jpeg *.png *.gif *.webp"),
                ("所有文件", "*.*"),
            ],
        )
        if file_path:
            self.settings["bg_image_path"] = file_path

    def _save(self):
        try:
            self.settings["heartbeat_min"] = self.var_min.get()
            self.settings["heartbeat_max"] = self.var_max.get()
            self.settings["heartbeat_enabled"] = str(self.var_enabled.get()).lower()
            self.settings["sleep_start"] = self.var_sleep_start.get()
            self.settings["sleep_end"] = self.var_sleep_end.get()
            self.settings["cleanup_rate"] = self.var_cleanup.get()
            self.settings["reaction_min"] = self.var_reaction_min.get()
            self.settings["reaction_max"] = self.var_reaction_max.get()
            self.settings["page_size"] = self.var_page_size.get()
            # v0.4
            self.settings["heartbeat_preset_ratio"] = self.var_preset_ratio.get()
            self.settings["heartbeat_news_ratio"] = self.var_news_ratio.get()
            self.settings["heartbeat_personalized_ratio"] = self.var_personalized_ratio.get()
            self.settings["daily_share_enabled"] = str(self.var_daily_share.get()).lower()
            self.settings["daily_share_min"] = self.var_daily_min.get()
            self.settings["daily_share_max"] = self.var_daily_max.get()
            # v0.6
            self.settings["interrupt_drop_ratio"] = self.var_drop_ratio.get()
            save_settings(self.settings)
            self.on_save(self.settings)
        except Exception as e:
            messagebox.showerror("保存失败", str(e))
            return
        self.dlg.destroy()
