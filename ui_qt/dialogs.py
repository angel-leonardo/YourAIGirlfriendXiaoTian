"""
ui_qt/dialogs.py - PyQt5 对话框组件
"""
from datetime import datetime

from PyQt5.QtCore import Qt, QDate
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QLabel,
    QPushButton, QDateEdit,
)
from PyQt5.QtGui import QFont


class DateSearchDialog(QDialog):
    """按日期查找聊天记录"""

    def __init__(self, parent, on_search):
        super().__init__(parent)
        self.on_search = on_search
        self.setWindowTitle("查找聊天记录")
        self.setMinimumWidth(320)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        label = QLabel("选择日期：")
        label.setFont(QFont("Microsoft YaHei", 10))
        layout.addWidget(label)

        self.date_edit = QDateEdit()
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setCalendarPopup(True)
        now = datetime.now()
        self.date_edit.setDate(QDate(now.year, now.month, now.day))
        self.date_edit.setStyleSheet(
            "QDateEdit { border: 1px solid #ccc; border-radius: 4px; padding: 4px 8px; }"
        )
        layout.addWidget(self.date_edit)

        search_btn = QPushButton("查找")
        search_btn.setFixedHeight(34)
        search_btn.setStyleSheet(
            "QPushButton { background: #4caf50; color: white; border: none; border-radius: 8px;"
            "  font-weight: bold; }"
            "QPushButton:hover { background: #43a047; }"
        )
        search_btn.setCursor(Qt.PointingHandCursor)
        search_btn.clicked.connect(self._search)
        layout.addWidget(search_btn)

    def _search(self):
        qd = self.date_edit.date()
        date_str = f"{qd.year():04d}-{qd.month():02d}-{qd.day():02d}"
        self.accept()
        self.on_search(date_str)
