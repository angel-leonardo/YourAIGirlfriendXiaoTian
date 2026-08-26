"""
ui/input_area.py - 输入区域组件
支持文本输入 + 图片附件
"""
import tkinter as tk
from tkinter import ttk, filedialog


class InputArea:
    """输入区域：文本框 + 发送按钮 + 图片附件按钮"""

    SUPPORTED_IMAGE_TYPES = [
        ("图片文件", "*.jpg *.jpeg *.png *.gif *.webp"),
        ("JPEG", "*.jpg *.jpeg"),
        ("PNG", "*.png"),
        ("GIF", "*.gif"),
        ("WebP", "*.webp"),
        ("所有文件", "*.*"),
    ]

    def __init__(self, parent, on_send_text, on_send_image):
        """
        on_send_text: 发送文本消息的回调
        on_send_image: 发送图片的回调，参数为文件路径
        """
        self.on_send_text = on_send_text
        self.on_send_image = on_send_image
        self._build(parent)

    def _build(self, parent):
        self.frame = ttk.Frame(parent)
        self.frame.pack(fill=tk.X, padx=5, pady=5)

        # 图片附件按钮
        self.attach_btn = tk.Button(
            self.frame,
            text="📎",
            font=("Microsoft YaHei", 12),
            command=self._choose_image,
            relief=tk.FLAT,
            bg="#f0f0f0",
            cursor="hand2",
            width=3,
        )
        self.attach_btn.pack(side="left", padx=(0, 3), pady=2)

        # 文本输入框
        self.input_box = tk.Text(
            self.frame, height=3,
            font=("Microsoft YaHei", 10),
            wrap=tk.WORD,
        )
        self.input_box.pack(side="left", fill="both", expand=True)
        self.input_box.bind("<Return>", self._on_enter)

        # 发送按钮
        self.send_btn = ttk.Button(
            self.frame, text="发送",
            command=self._send_text,
        )
        self.send_btn.pack(side="right", padx=5)

    def _on_enter(self, event):
        """Enter 发送，Shift+Enter 换行"""
        if not event.state & 0x4:
            event.widget.see("end")
            self._send_text()
            return "break"

    def _send_text(self):
        """发送文本消息"""
        text = self.input_box.get("1.0", tk.END).strip()
        if not text:
            return
        self.input_box.delete("1.0", tk.END)
        self.on_send_text(text)

    def _choose_image(self):
        """打开文件选择对话框，选择图片"""
        file_path = filedialog.askopenfilename(
            title="选择图片",
            filetypes=self.SUPPORTED_IMAGE_TYPES,
        )
        if file_path:
            self.on_send_image(file_path)

    def get_input_box(self):
        """返回输入框组件（用于外部绑定事件等）"""
        return self.input_box
