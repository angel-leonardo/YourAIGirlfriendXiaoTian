"""
ui_qt/background_dialog.py - PyQt5 聊天背景设置对话框
支持：纯色背景 / 导入自定义图片 / AI一键生成背景（ins风、iPhone真人美女风）
"""
import os
import shutil
import threading
from datetime import datetime

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QPixmap
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFileDialog, QColorDialog, QMessageBox,
    QFrame, QSizePolicy,
)

from config import APP_DIR, BACKGROUND_DIR
from image_handler import ImageHandler


# 预设提示词（内嵌，用户无需填写）
BG_PROMPT_INS = (
    "cute ins style aesthetic wallpaper background, soft pastel colors, "
    "dreamy atmosphere, minimalist design, cozy vibes, warm lighting, "
    "pink and lavender tones, kawaii aesthetic, high quality, "
    "4k wallpaper, no text, no watermark, clean composition, "
    "soft bokeh, sparkles, flower petals"
)

BG_PROMPT_GIRL_IPHONE = (
    "beautiful young asian girl, iPhone selfie photo style, natural indoor lighting, "
    "casual daily life scene, light natural makeup, gentle sweet smile, "
    "looking at camera, wearing casual cute outfit, realistic iPhone camera quality, "
    "warm tones, cozy atmosphere, shallow depth of field, "
    "realistic skin texture, perfect hands and face proportions, "
    "no distortion, no extra fingers, no deformed features, "
    "4k, ultra detailed, photorealistic, shot on iPhone, vertical portrait"
)


class BackgroundDialog(QDialog):
    """聊天背景设置对话框"""

    _bg_generated = pyqtSignal(str, str)  # (image_path, error_msg)

    def __init__(self, parent, settings, chat_area, model_manager):
        super().__init__(parent)
        self.settings = settings
        self.chat_area = chat_area
        self.model_manager = model_manager
        self._generating = False
        self._bg_generated.connect(self._on_bg_generated)
        self._build()

    def _build(self):
        self.setWindowTitle("聊天背景设置")
        self.setMinimumWidth(380)
        self.setStyleSheet("QDialog { background: #fafafa; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("聊天背景设置")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #333; background: transparent; border: none;")
        layout.addWidget(title)

        # ── 纯色背景 ──
        color_btn = QPushButton("🎨  选择纯色背景")
        color_btn.setFixedHeight(44)
        color_btn.setStyleSheet(self._btn_style("#6c5ce7"))
        color_btn.setCursor(Qt.PointingHandCursor)
        color_btn.clicked.connect(self._choose_color)
        layout.addWidget(color_btn)

        # ── 导入图片 ──
        import_btn = QPushButton("📷  导入自定义背景图片")
        import_btn.setFixedHeight(44)
        import_btn.setStyleSheet(self._btn_style("#0984e3"))
        import_btn.setCursor(Qt.PointingHandCursor)
        import_btn.clicked.connect(self._choose_image)
        layout.addWidget(import_btn)

        # ── AI 生成 ──
        ai_label = QLabel("── AI 一键生成背景 ──")
        ai_label.setAlignment(Qt.AlignCenter)
        ai_label.setFont(QFont("Microsoft YaHei", 9))
        ai_label.setStyleSheet("color: #999; background: transparent; border: none;")
        layout.addWidget(ai_label)

        ins_btn = QPushButton("🌸  可爱 INS 风格")
        ins_btn.setFixedHeight(44)
        ins_btn.setStyleSheet(self._btn_style("#e84393"))
        ins_btn.setCursor(Qt.PointingHandCursor)
        ins_btn.clicked.connect(lambda: self._generate("ins"))
        layout.addWidget(ins_btn)

        ins_desc = QLabel("柔和色调 · 梦幻氛围 · 极简设计")
        ins_desc.setAlignment(Qt.AlignCenter)
        ins_desc.setFont(QFont("Microsoft YaHei", 8))
        ins_desc.setStyleSheet("color: #aaa; background: transparent; border: none;")
        layout.addWidget(ins_desc)

        girl_btn = QPushButton("📸  iPhone 真人美女风格")
        girl_btn.setFixedHeight(44)
        girl_btn.setStyleSheet(self._btn_style("#e17055"))
        girl_btn.setCursor(Qt.PointingHandCursor)
        girl_btn.clicked.connect(lambda: self._generate("girl"))
        layout.addWidget(girl_btn)

        girl_desc = QLabel("自然光影 · 真实摄影质感 · 日常自拍风")
        girl_desc.setAlignment(Qt.AlignCenter)
        girl_desc.setFont(QFont("Microsoft YaHei", 8))
        girl_desc.setStyleSheet("color: #aaa; background: transparent; border: none;")
        layout.addWidget(girl_desc)

        # ── 状态标签 ──
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setFont(QFont("Microsoft YaHei", 9))
        self.status_label.setStyleSheet("color: #e17055; background: transparent; border: none;")
        self.status_label.hide()
        layout.addWidget(self.status_label)

        # ── 关闭按钮 ──
        close_btn = QPushButton("关闭")
        close_btn.setFixedHeight(36)
        close_btn.setStyleSheet(
            "QPushButton { background: #ddd; color: #333; border: none; border-radius: 8px; }"
            "QPushButton:hover { background: #ccc; }"
        )
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _btn_style(self, color):
        return (
            f"QPushButton {{ background: {color}; color: white; border: none;"
            f"  border-radius: 10px; font-size: 14px; font-weight: bold; }}"
            f"QPushButton:hover {{ background: {color}; opacity: 0.85; }}"
            f"QPushButton:pressed {{ background: {color}; }}"
            f"QPushButton:disabled {{ background: #ccc; }}"
        )

    def _choose_color(self):
        color = QColorDialog.getColor()
        if color.isValid():
            hex_color = color.name()
            self.chat_area.set_background_color(hex_color)
            QMessageBox.information(self, "已应用", f"背景颜色已设置为 {hex_color}")

    def _choose_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择背景图片", "",
            "图片文件 (*.jpg *.jpeg *.png *.gif *.webp);;所有文件 (*.*)"
        )
        if file_path:
            self.chat_area.set_background_image(file_path)
            QMessageBox.information(self, "已应用", "背景图片已设置！")

    def _generate(self, style):
        if self._generating:
            return
        self._generating = True
        self._set_generating(True)

        prompt = BG_PROMPT_INS if style == "ins" else BG_PROMPT_GIRL_IPHONE
        mm = self.model_manager

        def _work():
            try:
                result = mm.generate_image(prompt)
                if result:
                    src = result if os.path.isabs(result) else os.path.join(APP_DIR, result)
                    if not os.path.exists(src):
                        self._bg_generated.emit("", "生成的图片文件未找到")
                        return
                    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                    ext = os.path.splitext(src)[1] or ".png"
                    dest = os.path.join(BACKGROUND_DIR, f"bg_{style}_{ts}{ext}")
                    shutil.copy2(src, dest)
                    self._bg_generated.emit(dest, "")
                else:
                    self._bg_generated.emit("", "图片生成失败，请检查网络和 API 配置")
            except Exception as e:
                self._bg_generated.emit("", f"生成出错：{str(e)[:100]}")

        threading.Thread(target=_work, daemon=True).start()

    def _set_generating(self, on):
        for btn in self.findChildren(QPushButton):
            btn.setEnabled(not on)
        if on:
            self.status_label.setText("正在生成背景图片，请耐心等待（约 30-90 秒）…")
            self.status_label.show()
        else:
            self.status_label.hide()

    def _on_bg_generated(self, image_path, error):
        self._generating = False
        self._set_generating(False)
        if error:
            QMessageBox.warning(self, "生成失败", error)
        else:
            self.chat_area.set_background_image(image_path)
            QMessageBox.information(self, "成功", "AI 背景已生成并应用！")
