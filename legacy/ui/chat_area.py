"""
ui/chat_area.py - 聊天区域组件
支持文本、图片、链接、引用四种气泡渲染 + 自定义背景
"""
import os
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, colorchooser

from config import APP_DIR, CHAT_FILE, BACKGROUND_DIR
from chat_history import load_chat_bubbles


class ChatArea:
    """聊天显示区域，管理 Canvas + 气泡渲染"""

    def __init__(self, parent, settings):
        self.parent = parent
        self.settings = settings
        self._last_date = None
        self._load_offset = 0
        self._more_messages_btn = None
        # 保存 PhotoImage 引用防止被 GC
        self._photo_refs = {}
        self._photo_counter = 0
        # 背景相关
        self._bg_photo = None
        self._bg_image_path = settings.get("bg_image_path", "")
        self._bg_color = settings.get("bg_color", "#f5f5f5")
        # 引用回调
        self.on_quote_reply = None

        self._build()

    def _build(self):
        """构建聊天区域 UI"""
        self.chat_frame = ttk.Frame(self.parent)
        self.chat_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.canvas = tk.Canvas(self.chat_frame, bg=self._bg_color, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.chat_frame, orient="vertical", command=self.canvas.yview)
        self.inner_frame = tk.Frame(self.canvas, bg=self._bg_color)

        self.inner_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )

        self._canvas_window = self.canvas.create_window((0, 0), window=self.inner_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # 绑定Canvas大小变化以调整背景
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        # 加载背景
        self._apply_background()

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _get_container_bg(self):
        """获取容器背景色（有图片背景时返回黑色，否则返回设定颜色）"""
        if self._bg_image_path and os.path.exists(self._bg_image_path):
            return "black"
        return self._bg_color

    # ─── 气泡渲染 ────────────────────────────────────────────────────

    def add_text_bubble(self, text, is_user, scroll=True, is_heartbeat=False, ts=None, date=None):
        """添加文本气泡"""
        if date and date != self._last_date:
            self._add_date_separator(date)
            self._last_date = date

        frame = tk.Frame(self.inner_frame, bg=self._get_container_bg())
        frame.pack(fill=tk.X, pady=2, padx=5)

        if is_heartbeat:
            bg_color = "#fff8e1"
            display_text = "💛 " + text
        elif is_user:
            bg_color = "#dcf8c6"
            display_text = text
        else:
            bg_color = "#ffffff"
            display_text = text

        align = "right" if is_user else "left"
        label = tk.Label(
            frame,
            text=display_text,
            bg=bg_color,
            relief=tk.RAISED,
            borderwidth=1,
            wraplength=380,
            justify="left",
            font=("Microsoft YaHei", 10),
            padx=8,
            pady=4,
            anchor="e" if is_user else "w",
        )
        label.pack(side=align, anchor="e" if is_user else "w")

        if scroll:
            self._scroll_to_bottom()

    def add_image_bubble(self, image_path, is_user, scroll=True, ts=None, date=None):
        """添加图片气泡"""
        if date and date != self._last_date:
            self._add_date_separator(date)
            self._last_date = date

        frame = tk.Frame(self.inner_frame, bg=self._get_container_bg())
        frame.pack(fill=tk.X, pady=2, padx=5)

        align = "right" if is_user else "left"
        bg_color = "#dcf8c6" if is_user else "#ffffff"

        # 尝试加载图片缩略图
        abs_path = os.path.join(APP_DIR, image_path) if not os.path.isabs(image_path) else image_path
        img_label = None

        if os.path.exists(abs_path):
            try:
                from PIL import Image, ImageTk
                img = Image.open(abs_path)
                # 缩放至合适大小
                max_w, max_h = 200, 200
                img.thumbnail((max_w, max_h))
                photo = ImageTk.PhotoImage(img)

                # 保存引用防止 GC
                self._photo_counter += 1
                self._photo_refs[self._photo_counter] = photo

                img_label = tk.Label(
                    frame,
                    image=photo,
                    bg=bg_color,
                    relief=tk.RAISED,
                    borderwidth=1,
                    padx=4,
                    pady=4,
                    cursor="hand2",
                )
                # 点击打开大图
                img_label.bind("<Button-1>", lambda e, p=abs_path: self._open_image(p))
                img_label.pack(side=align, anchor="e" if is_user else "w")
            except Exception:
                pass

        if img_label is None:
            # 图片加载失败，显示路径文本
            label = tk.Label(
                frame,
                text=f"[图片: {image_path}]",
                bg=bg_color,
                relief=tk.RAISED,
                borderwidth=1,
                font=("Microsoft YaHei", 9),
                padx=8,
                pady=4,
                fg="#999",
            )
            label.pack(side=align, anchor="e" if is_user else "w")

        if scroll:
            self._scroll_to_bottom()

    def _open_image(self, path):
        """用系统默认程序打开图片"""
        try:
            os.startfile(path)
        except Exception:
            pass

    def add_link_bubble(self, url, description, is_user=False, scroll=True, ts=None, date=None):
        """添加链接气泡"""
        if date and date != self._last_date:
            self._add_date_separator(date)
            self._last_date = date

        frame = tk.Frame(self.inner_frame, bg=self._get_container_bg())
        frame.pack(fill=tk.X, pady=2, padx=5)

        bg_color = "#ffffff"
        align = "left"

        # 创建链接气泡容器
        bubble_frame = tk.Frame(frame, bg=bg_color, relief=tk.RAISED, borderwidth=1, padx=8, pady=4)
        bubble_frame.pack(side=align, anchor="w")

        # 描述文字
        if description:
            desc_label = tk.Label(
                bubble_frame,
                text=description,
                bg=bg_color,
                font=("Microsoft YaHei", 10),
                wraplength=350,
                justify="left",
                anchor="w",
            )
            desc_label.pack(anchor="w")

        # 可点击的链接
        link_label = tk.Label(
            bubble_frame,
            text=url[:60] + "..." if len(url) > 60 else url,
            bg=bg_color,
            fg="#1a73e8",
            font=("Microsoft YaHei", 9, "underline"),
            cursor="hand2",
            anchor="w",
        )
        link_label.pack(anchor="w")
        link_label.bind("<Button-1>", lambda e, u=url: webbrowser.open(u))

        if scroll:
            self._scroll_to_bottom()

    def add_bubble_from_data(self, bubble, scroll=True, is_heartbeat=False):
        """从数据字典渲染气泡（用于加载历史记录）"""
        b_type = bubble.get("type", "text")
        is_user = bubble["role"] == "user"
        ts = bubble.get("ts")
        date = bubble.get("date")

        if b_type == "image":
            self.add_image_bubble(bubble["content"], is_user, scroll, ts, date)
        elif b_type == "link":
            self.add_link_bubble(bubble["content"], bubble.get("description", ""), is_user, scroll, ts, date)
        else:
            self.add_text_bubble(bubble["content"], is_user, scroll, is_heartbeat, ts, date)

    # ─── 日期分隔 ────────────────────────────────────────────────────

    def _add_date_separator(self, date_str):
        """添加日期分隔线"""
        parts = date_str.split("-")
        formatted = f"{parts[0]}年{int(parts[1])}月{int(parts[2])}日"
        sep = tk.Label(
            self.inner_frame, text=f"—— {formatted} ——",
            bg=self._get_container_bg(), fg="#999", font=("Microsoft YaHei", 9)
        )
        sep.pack(fill=tk.X, pady=(8, 4))

    # ─── 分条消息 ────────────────────────────────────────────────────

    def add_split_bubbles(self, msgs, is_user=False, root=None):
        """依次显示分条消息（500ms 间隔）"""
        if not msgs:
            return
        for i, text in enumerate(msgs):
            delay_ms = i * 500
            if root:
                root.after(delay_ms, self.add_text_bubble, text, is_user, True, False)
            else:
                self.add_text_bubble(text, is_user, scroll=(i == len(msgs) - 1))
        if root:
            root.after(len(msgs) * 500, self._scroll_to_bottom)

    # ─── 分页加载 ────────────────────────────────────────────────────

    def load_chat_page(self, start_date=None):
        """加载一页聊天记录"""
        self._last_date = None
        page_size = int(self.settings.get("page_size", 100))

        bubbles = load_chat_bubbles(limit=page_size, start_date=start_date)

        for b in bubbles:
            self.add_bubble_from_data(b, scroll=False)

        self._load_offset = len(bubbles)
        self._update_load_more_button()
        self._scroll_to_bottom()

    def load_more_history(self):
        """加载更多历史记录"""
        self._hide_load_more_button()

        all_bubbles = load_chat_bubbles()
        if len(all_bubbles) <= self._load_offset:
            self._hide_load_more_button()
            return

        start_idx = max(0, len(all_bubbles) - self._load_offset)
        older_bubbles = all_bubbles[:start_idx]

        # 清空并重新加载
        self.clear()
        self._last_date = None

        for b in older_bubbles:
            self.add_bubble_from_data(b, scroll=False)
        for b in all_bubbles[start_idx:]:
            self.add_bubble_from_data(b, scroll=False)
        self._load_offset = len(all_bubbles)

        self._update_load_more_button()
        self._scroll_to_bottom()

    def _update_load_more_button(self):
        """更新'加载更多'按钮的显示"""
        if not os.path.exists(CHAT_FILE):
            self._hide_load_more_button()
            return

        with open(CHAT_FILE, "r", encoding="utf-8") as f:
            total_lines = sum(1 for l in f if l.strip())

        if self._load_offset >= total_lines:
            self._hide_load_more_button()
        else:
            self._show_load_more_button()

    def _show_load_more_button(self):
        if self._more_messages_btn:
            self._more_messages_btn.pack_forget()
        self._more_messages_btn = ttk.Button(
            self.inner_frame, text="加载更多历史记录",
            command=self.load_more_history
        )
        slaves = self.inner_frame.slaves()
        self._more_messages_btn.pack(pady=4, before=slaves[0] if slaves else None)

    def _hide_load_more_button(self):
        if self._more_messages_btn:
            self._more_messages_btn.pack_forget()
            self._more_messages_btn = None

    # ─── 辅助 ────────────────────────────────────────────────────────

    def _scroll_to_bottom(self):
        self.inner_frame.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def clear(self):
        """清空聊天区域"""
        for widget in self.inner_frame.winfo_children():
            widget.destroy()
        self._last_date = None
        self._photo_refs.clear()

    def search_by_date(self, date_str):
        """跳转到指定日期的聊天记录"""
        self.clear()
        self._load_offset = 0
        self.load_chat_page(start_date=date_str)

    # ─── 背景设置 ────────────────────────────────────────────────────

    def _on_canvas_configure(self, event):
        """Canvas大小变化时调整背景"""
        self._apply_background()

    def _apply_background(self):
        """应用背景设置（仅支持纯色，tkinter不支持frame透明背景）"""
        # tkinter 限制：Frame 不支持透明背景，canvas 的图片会被 inner_frame 遮挡
        # 所以只使用纯色背景
        self.canvas.config(bg=self._bg_color)
        self.inner_frame.config(bg=self._bg_color)
        self._update_frames_bg()

    def _update_frames_bg(self):
        """更新所有消息frame的背景色"""
        # 当有背景图片时，外层frame使用黑色；否则使用背景色
        bg = "black" if (self._bg_image_path and os.path.exists(self._bg_image_path)) else self._bg_color
        for widget in self.inner_frame.winfo_children():
            if isinstance(widget, tk.Frame):
                try:
                    widget.config(bg=bg)
                except Exception:
                    pass

    def set_background_color(self, color):
        """设置纯色背景"""
        self._bg_color = color
        self._bg_image_path = ""
        self.settings["bg_color"] = color
        self.settings["bg_image_path"] = ""
        self._bg_photo = None
        self._apply_background()
        from settings import save_settings
        save_settings(self.settings)

    def set_background_image(self, image_path):
        """设置图片背景"""
        self._bg_image_path = image_path
        self.settings["bg_image_path"] = image_path
        self._apply_background()
        from settings import save_settings
        save_settings(self.settings)

    def choose_background_color(self):
        """打开颜色选择器"""
        color = colorchooser.askcolor(title="选择背景颜色", initialcolor=self._bg_color)
        if color[1]:
            self.set_background_color(color[1])
            return color[1]
        return None

    def choose_background_image(self):
        """打开文件选择器选择背景图片"""
        file_path = filedialog.askopenfilename(
            title="选择背景图片",
            filetypes=[
                ("图片文件", "*.jpg *.jpeg *.png *.gif *.webp"),
                ("所有文件", "*.*"),
            ],
        )
        if file_path:
            self.set_background_image(file_path)
            return file_path
        return None

    # ─── 引用消息 ────────────────────────────────────────────────────

    def add_quote_bubble(self, text, quoted_text, quoted_role, is_user, scroll=True, ts=None, date=None):
        """添加引用气泡"""
        if date and date != self._last_date:
            self._add_date_separator(date)
            self._last_date = date

        # 外层容器不占满整行
        frame = tk.Frame(self.inner_frame, bg=self._get_container_bg())
        frame.pack(pady=2, padx=5)

        if is_user:
            bg_color = "#dcf8c6"
            align = "right"
        else:
            bg_color = "#ffffff"
            align = "left"

        # 创建气泡容器，限制最大宽度
        bubble_frame = tk.Frame(frame, bg=bg_color, relief=tk.RAISED, borderwidth=1, padx=8, pady=4)
        bubble_frame.pack(side=align, anchor="e" if is_user else "w")

        # 引用框 - 限制宽度
        quote_frame = tk.Frame(bubble_frame, bg="#e8e8e8", padx=6, pady=4)
        quote_frame.pack(pady=(0, 4))

        # 引用角色标签
        role_text = "你" if quoted_role == "user" else "小甜"
        role_label = tk.Label(
            quote_frame,
            text=role_text,
            bg="#e8e8e8",
            fg="#666",
            font=("Microsoft YaHei", 8, "bold"),
            anchor="w",
        )
        role_label.pack(anchor="w")

        # 引用内容（截断显示）
        quote_content = quoted_text[:50] + "..." if len(quoted_text) > 50 else quoted_text
        content_label = tk.Label(
            quote_frame,
            text=quote_content,
            bg="#e8e8e8",
            fg="#888",
            font=("Microsoft YaHei", 9),
            wraplength=300,
            justify="left",
            anchor="w",
        )
        content_label.pack(anchor="w")

        # 主内容
        main_label = tk.Label(
            bubble_frame,
            text=text,
            bg=bg_color,
            font=("Microsoft YaHei", 10),
            wraplength=300,
            justify="left",
            anchor="e" if is_user else "w",
        )
        main_label.pack(anchor="e" if is_user else "w")

        if scroll:
            self._scroll_to_bottom()

    def add_bubble_from_data(self, bubble, scroll=True, is_heartbeat=False):
        """从数据字典渲染气泡（用于加载历史记录）"""
        b_type = bubble.get("type", "text")
        is_user = bubble["role"] == "user"
        ts = bubble.get("ts")
        date = bubble.get("date")

        if b_type == "image":
            self.add_image_bubble(bubble["content"], is_user, scroll, ts, date)
        elif b_type == "link":
            self.add_link_bubble(bubble["content"], bubble.get("description", ""), is_user, scroll, ts, date)
        elif b_type == "quote":
            quoted_role = bubble.get("quoted_role", "user")
            self.add_quote_bubble(
                bubble["content"],
                bubble.get("description", ""),
                quoted_role,
                is_user,
                scroll, ts, date
            )
        else:
            self.add_text_bubble(bubble["content"], is_user, scroll, is_heartbeat, ts, date)
