"""
ui_qt/input_area.py - PyQt5 输入区域组件
支持文本输入 + 图片附件 + 发送
"""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QTextEdit, QFileDialog, QSizePolicy,
)


class InputArea(QWidget):
    """输入区域：文本框 + 图片附件按钮 + 发送按钮"""

    text_sent = pyqtSignal(str)
    image_sent = pyqtSignal(str)

    SUPPORTED_IMAGE_TYPES = "图片文件 (*.jpg *.jpeg *.png *.gif *.webp);;所有文件 (*.*)"

    def __init__(self, on_send_text, on_send_image, parent=None):
        super().__init__(parent)
        self.on_send_text = on_send_text
        self.on_send_image = on_send_image
        self._build()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)

        # 图片附件按钮
        self.attach_btn = QPushButton("📎")
        self.attach_btn.setFixedSize(40, 40)
        self.attach_btn.setFont(QFont("Microsoft YaHei", 14))
        self.attach_btn.setStyleSheet(
            "QPushButton { background: #f0f0f0; border: none; border-radius: 20px; }"
            "QPushButton:hover { background: #e0e0e0; }"
        )
        self.attach_btn.setCursor(Qt.PointingHandCursor)
        self.attach_btn.clicked.connect(self._choose_image)
        layout.addWidget(self.attach_btn)

        # 文本输入框
        self.input_box = QTextEdit()
        self.input_box.setFixedHeight(60)
        self.input_box.setFont(QFont("Microsoft YaHei", 10))
        self.input_box.setStyleSheet(
            "QTextEdit { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 6px; }"
            "QTextEdit:focus { border: 1px solid #4caf50; }"
        )
        self.input_box.setPlaceholderText("输入消息，Enter 发送，Shift+Enter 换行…")
        layout.addWidget(self.input_box)

        # 发送按钮
        self.send_btn = QPushButton("发送")
        self.send_btn.setFixedSize(60, 40)
        self.send_btn.setStyleSheet(
            "QPushButton { background: #4caf50; color: white; border: none; border-radius: 8px;"
            "  font-weight: bold; }"
            "QPushButton:hover { background: #43a047; }"
            "QPushButton:pressed { background: #388e3c; }"
        )
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.clicked.connect(self._send_text)
        layout.addWidget(self.send_btn)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
            if event.modifiers() & Qt.ShiftModifier:
                super().keyPressEvent(event)
            else:
                self._send_text()
                return
        super().keyPressEvent(event)

    def _send_text(self):
        text = self.input_box.toPlainText().strip()
        if not text:
            return
        self.input_box.clear()
        self.on_send_text(text)

    def _choose_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择图片", "", self.SUPPORTED_IMAGE_TYPES
        )
        if file_path:
            self.on_send_image(file_path)
