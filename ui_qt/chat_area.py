"""
ui_qt/chat_area.py - PyQt5 聊天区域组件
支持文本、图片、链接、引用四种气泡渲染 + 图片/纯色背景
背景图片基于可视区域缩放（contain 模式），滚动时固定不动。
"""
import os
import webbrowser

from PyQt5.QtCore import Qt, QTimer, QRect
from PyQt5.QtGui import QPixmap, QPainter, QColor, QFont, QCursor, QFontMetrics
from PyQt5.QtWidgets import (
    QWidget, QScrollArea, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame,
)

from config import APP_DIR, CHAT_FILE
from chat_history import load_chat_bubbles


class BackgroundWidget(QWidget):
    """内容 Widget，绘制固定背景（基于可视区域，滚动时不移动）。"""

    def __init__(self, scroll_area, parent=None):
        super().__init__(parent)
        self._scroll = scroll_area
        self._bg_pixmap = None
        self._bg_color = "#f5f5f5"
        self._bg_image_path = ""
        self.setAutoFillBackground(False)
        self.setAttribute(Qt.WA_StyledBackground, False)

    def set_background_color(self, color):
        self._bg_color = color
        self._bg_pixmap = None
        self._bg_image_path = ""
        self.update()

    def set_background_image(self, path):
        self._bg_image_path = path
        if path and os.path.exists(path):
            self._bg_pixmap = QPixmap(path)
        else:
            self._bg_pixmap = None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        vp = self._scroll.viewport()
        vw = max(vp.width(), 1)
        vh = max(vp.height(), 1)
        scroll_y = self._scroll.verticalScrollBar().value()

        if self._bg_pixmap and not self._bg_pixmap.isNull():
            pw, ph = self._bg_pixmap.width(), self._bg_pixmap.height()
            # contain 模式：完整显示图片
            scale = min(vw / pw, vh / ph)
            dw, dh = int(pw * scale), int(ph * scale)
            dx = (vw - dw) // 2
            # 滚动时背景固定：y 偏移补偿滚动位置
            dy = scroll_y + (vh - dh) // 2
            painter.drawPixmap(QRect(dx, dy, dw, dh), self._bg_pixmap)
            # 半透明遮罩提升可读性
            painter.fillRect(QRect(0, scroll_y, vw, vh), QColor(255, 255, 255, 30))
        else:
            painter.fillRect(QRect(0, scroll_y, vw, vh), QColor(self._bg_color))
        painter.end()


class ChatArea:
    """聊天显示区域，管理 QScrollArea + 气泡渲染"""

    def __init__(self, parent, settings):
        self.parent = parent
        self.settings = settings
        self._last_date = None
        self._load_offset = 0
        self._more_btn = None
        self._bg_color = settings.get("bg_color", "#f5f5f5")
        self._bg_image_path = settings.get("bg_image_path", "")
        self._build()

    def _build(self):
        self.scroll = QScrollArea(parent=self.parent)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }"
            "QScrollBar:vertical { width: 8px; background: rgba(0,0,0,0); }"
            "QScrollBar::handle:vertical {"
            "  background: rgba(150,150,150,0.6); border-radius: 4px; min-height: 30px;"
            "}"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
        )
        self.scroll.setFrameShape(QFrame.NoFrame)

        self.content = BackgroundWidget(self.scroll)
        self.content.setStyleSheet("background: transparent;")
        self.layout = QVBoxLayout(self.content)
        self.layout.setSpacing(2)
        self.layout.setContentsMargins(8, 8, 8, 8)
        self.layout.addStretch()

        self.scroll.setWidget(self.content)

        # 滚动时重绘背景（保持固定）
        self.scroll.verticalScrollBar().valueChanged.connect(lambda _: self.content.update())
        self.scroll.verticalScrollBar().rangeChanged.connect(lambda *_: self.content.update())

        self._apply_background()

    def _viewport_width(self):
        vp = self.scroll.viewport().width()
        if vp < 100:
            try:
                vp = self.scroll.window().width() - 30
            except Exception:
                vp = 600
        return max(vp, 200)

    def _bubble_max_width(self):
        return int(self._viewport_width() * 0.8)

    def update_bubble_widths(self):
        """窗口缩放后调用，更新所有气泡的最大宽度和最小宽度。"""
        max_w = self._bubble_max_width()
        for label in self.content.findChildren(QLabel):
            label.setMaximumWidth(max_w - 20)
            text = label.text()
            if text:
                fm = QFontMetrics(label.font())
                text_w = fm.horizontalAdvance(text)
                label.setMinimumWidth(min(text_w, max_w - 20))
        for frame in self.content.findChildren(QFrame):
            if frame is not self.content:
                frame.setMaximumWidth(max_w)

    def _apply_background(self):
        if self._bg_image_path and os.path.exists(self._bg_image_path):
            self.content.set_background_image(self._bg_image_path)
        else:
            self.content.set_background_color(self._bg_color)

    def set_background_color(self, color):
        self._bg_color = color
        self._bg_image_path = ""
        self.settings["bg_color"] = color
        self.settings["bg_image_path"] = ""
        self._apply_background()
        from settings import save_settings
        save_settings(self.settings)

    def set_background_image(self, image_path):
        self._bg_image_path = image_path
        self.settings["bg_image_path"] = image_path
        self._apply_background()
        from settings import save_settings
        save_settings(self.settings)

    # ─── 气泡渲染 ────────────────────────────────────────────────

    def add_text_bubble(self, text, is_user, scroll=True, is_heartbeat=False, ts=None, date=None):
        if date and date != self._last_date:
            self._add_date_separator(date)
            self._last_date = date

        if is_heartbeat:
            bg = "#fff8e1"
            display = "💛 " + text
        elif is_user:
            bg = "#dcf8c6"
            display = text
        else:
            bg = "#ffffff"
            display = text

        bubble = self._make_bubble(display, bg, is_user)
        self._insert_bubble(bubble, is_user)

        if scroll:
            self._scroll_to_bottom()

    def add_image_bubble(self, image_path, is_user, scroll=True, ts=None, date=None):
        if date and date != self._last_date:
            self._add_date_separator(date)
            self._last_date = date

        abs_path = image_path if os.path.isabs(image_path) else os.path.join(APP_DIR, image_path)
        # 兼容旧路径：images/xxx → data/images/xxx
        if not os.path.exists(abs_path):
            from config import DATA_DIR
            fallback = os.path.join(DATA_DIR, image_path)
            if os.path.exists(fallback):
                abs_path = fallback

        bubble = QFrame()
        bubble.setStyleSheet(self._bubble_style("#dcf8c6" if is_user else "#ffffff"))
        bl = QVBoxLayout(bubble)
        bl.setContentsMargins(4, 4, 4, 4)

        if os.path.exists(abs_path):
            pixmap = QPixmap(abs_path)
            if not pixmap.isNull():
                max_img = min(self._bubble_max_width() - 8, 300)
                scaled = pixmap.scaled(
                    max_img, max_img, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
                img_label = QLabel()
                img_label.setPixmap(scaled)
                img_label.setFixedSize(scaled.size())
                img_label.setCursor(QCursor(Qt.PointingHandCursor))
                img_label.mousePressEvent = lambda e, p=abs_path: self._open_image(p)
                bl.addWidget(img_label)
            else:
                lbl = QLabel(f"[图片加载失败: {image_path}]")
                lbl.setStyleSheet("color: #999;")
                bl.addWidget(lbl)
        else:
            lbl = QLabel(f"[图片: {image_path}]")
            lbl.setStyleSheet("color: #999;")
            bl.addWidget(lbl)

        self._insert_bubble(bubble, is_user)
        if scroll:
            self._scroll_to_bottom()

    def add_link_bubble(self, url, description, is_user=False, scroll=True, ts=None, date=None):
        if date and date != self._last_date:
            self._add_date_separator(date)
            self._last_date = date

        max_w = self._bubble_max_width()
        bubble = QFrame()
        bubble.setMaximumWidth(max_w)
        bubble.setStyleSheet(self._bubble_style("#ffffff"))
        bl = QVBoxLayout(bubble)
        bl.setContentsMargins(10, 6, 10, 6)
        bl.setSpacing(2)

        if description:
            desc_label = QLabel(description)
            desc_label.setWordWrap(True)
            desc_label.setMaximumWidth(max_w - 20)
            desc_label.setStyleSheet("color: #333; background: transparent; border: none;")
            dfont = QFont("Microsoft YaHei", 10)
            desc_label.setFont(dfont)
            dfm = QFontMetrics(dfont)
            desc_label.setMinimumWidth(min(dfm.horizontalAdvance(description), max_w - 20))
            bl.addWidget(desc_label)

        short = url[:60] + "..." if len(url) > 60 else url
        link_label = QLabel(f'<a href="{url}" style="color:#1a73e8;">{short}</a>')
        link_label.setOpenExternalLinks(True)
        link_label.setStyleSheet("background: transparent; border: none;")
        link_label.setFont(QFont("Microsoft YaHei", 9))
        bl.addWidget(link_label)

        self._insert_bubble(bubble, False)
        if scroll:
            self._scroll_to_bottom()

    def add_quote_bubble(self, text, quoted_text, quoted_role, is_user, scroll=True, ts=None, date=None):
        if date and date != self._last_date:
            self._add_date_separator(date)
            self._last_date = date

        max_w = self._bubble_max_width()
        bg = "#dcf8c6" if is_user else "#ffffff"
        bubble = QFrame()
        bubble.setMaximumWidth(max_w)
        bubble.setStyleSheet(self._bubble_style(bg))
        bl = QVBoxLayout(bubble)
        bl.setContentsMargins(10, 6, 10, 6)
        bl.setSpacing(4)

        quote_max = max(int(max_w * 0.85), 150)

        # 引用框
        quote_box = QFrame()
        quote_box.setStyleSheet(
            "QFrame { background: #e8e8e8; border-left: 3px solid #bbb; border-radius: 4px; }"
        )
        ql = QVBoxLayout(quote_box)
        ql.setContentsMargins(8, 4, 8, 4)
        ql.setSpacing(2)

        role_text = "你" if quoted_role == "user" else "小甜"
        role_label = QLabel(role_text)
        role_label.setStyleSheet("color: #666; background: transparent; border: none; font-weight: bold;")
        role_label.setFont(QFont("Microsoft YaHei", 8, QFont.Bold))
        ql.addWidget(role_label)

        quote_content = quoted_text[:80] + "..." if len(quoted_text) > 80 else quoted_text
        q_label = QLabel(quote_content)
        q_label.setWordWrap(True)
        q_label.setMaximumWidth(quote_max)
        q_label.setStyleSheet("color: #888; background: transparent; border: none;")
        q_label.setFont(QFont("Microsoft YaHei", 9))
        ql.addWidget(q_label)
        bl.addWidget(quote_box)

        # 主内容
        main_label = QLabel(text)
        main_label.setWordWrap(True)
        main_label.setMaximumWidth(max_w - 20)
        mfont = QFont("Microsoft YaHei", 10)
        main_label.setFont(mfont)
        mfm = QFontMetrics(mfont)
        main_label.setMinimumWidth(min(mfm.horizontalAdvance(text), max_w - 20))
        main_label.setStyleSheet("background: transparent; border: none;")
        bl.addWidget(main_label)

        self._insert_bubble(bubble, is_user)
        if scroll:
            self._scroll_to_bottom()

    def add_split_bubbles(self, msgs, is_user=False, root=None):
        """依次显示分条消息（500ms 间隔），使用 QTimer。"""
        if not msgs:
            return
        for i, text in enumerate(msgs):
            QTimer.singleShot(i * 500, lambda t=text: self.add_text_bubble(t, is_user, scroll=False, is_heartbeat=False))
        QTimer.singleShot(len(msgs) * 500, self._scroll_to_bottom)

    def add_bubble_from_data(self, bubble, scroll=True, is_heartbeat=False):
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
                bubble["content"], bubble.get("description", ""), quoted_role, is_user, scroll, ts, date
            )
        else:
            self.add_text_bubble(bubble["content"], is_user, scroll, is_heartbeat, ts, date)

    # ─── 内部辅助 ────────────────────────────────────────────────

    def _bubble_style(self, bg_color):
        return (
            f"QFrame {{ background: {bg_color}; border-radius: 12px; }}"
        )

    def _make_bubble(self, text, bg_color, is_user):
        max_w = self._bubble_max_width()
        bubble = QFrame()
        bubble.setMaximumWidth(max_w)
        bubble.setStyleSheet(self._bubble_style(bg_color))
        bl = QVBoxLayout(bubble)
        bl.setContentsMargins(10, 6, 10, 6)
        bl.setSpacing(0)

        label = QLabel(text)
        label.setWordWrap(True)
        label.setMaximumWidth(max_w - 20)
        font = QFont("Microsoft YaHei", 10)
        label.setFont(font)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(text)
        label.setMinimumWidth(min(text_w, max_w - 20))
        label.setStyleSheet("background: transparent; border: none;")
        label.setTextInteractionFlags(Qt.NoTextInteraction)
        bl.addWidget(label)
        return bubble

    def _insert_bubble(self, bubble, is_user):
        max_w = self._bubble_max_width()
        bubble.setMaximumWidth(max_w)
        row = QWidget()
        row.setStyleSheet("background: transparent;")
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        if is_user:
            rl.addStretch()
            rl.addWidget(bubble)
        else:
            rl.addWidget(bubble)
            rl.addStretch()

        count = self.layout.count()
        self.layout.insertWidget(count - 1, row)

    def _add_date_separator(self, date_str):
        parts = date_str.split("-")
        if len(parts) == 3:
            formatted = f"{parts[0]}年{int(parts[1])}月{int(parts[2])}日"
        else:
            formatted = date_str
        sep = QLabel(f"—— {formatted} ——")
        sep.setAlignment(Qt.AlignCenter)
        sep.setStyleSheet("color: #999; background: transparent;")
        sep.setFont(QFont("Microsoft YaHei", 9))
        count = self.layout.count()
        self.layout.insertWidget(count - 1, sep)

    def _open_image(self, path):
        try:
            os.startfile(path)
        except Exception:
            pass

    def _scroll_to_bottom(self):
        QTimer.singleShot(0, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()
        ))

    # ─── 分页加载 ────────────────────────────────────────────────

    def load_chat_page(self, start_date=None):
        self._last_date = None
        page_size = int(self.settings.get("page_size", 100))
        bubbles = load_chat_bubbles(limit=page_size, start_date=start_date)

        for b in bubbles:
            self.add_bubble_from_data(b, scroll=False)

        self._load_offset = len(bubbles)
        self._update_load_more_button()
        self._scroll_to_bottom()

    def load_more_history(self):
        self._hide_load_more_button()
        all_bubbles = load_chat_bubbles()
        if len(all_bubbles) <= self._load_offset:
            self._hide_load_more_button()
            return

        start_idx = max(0, len(all_bubbles) - self._load_offset)
        older = all_bubbles[:start_idx]
        self.clear()
        self._last_date = None

        for b in older:
            self.add_bubble_from_data(b, scroll=False)
        for b in all_bubbles[start_idx:]:
            self.add_bubble_from_data(b, scroll=False)
        self._load_offset = len(all_bubbles)
        self._update_load_more_button()
        self._scroll_to_bottom()

    def _update_load_more_button(self):
        if not os.path.exists(CHAT_FILE):
            self._hide_load_more_button()
            return
        with open(CHAT_FILE, "r", encoding="utf-8") as f:
            total = sum(1 for l in f if l.strip())
        if self._load_offset >= total:
            self._hide_load_more_button()
        else:
            self._show_load_more_button()

    def _show_load_more_button(self):
        if self._more_btn:
            self._more_btn.deleteLater()
        self._more_btn = QPushButton("加载更多历史记录")
        self._more_btn.setStyleSheet(
            "QPushButton { background: #fff; border: 1px solid #ddd; border-radius: 16px;"
            "  padding: 6px 20px; color: #666; }"
            "QPushButton:hover { background: #f5f5f5; }"
        )
        self._more_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self._more_btn.clicked.connect(self.load_more_history)
        self.layout.insertWidget(0, self._more_btn)

    def _hide_load_more_button(self):
        if self._more_btn:
            self._more_btn.deleteLater()
            self._more_btn = None

    # ─── 公共方法 ────────────────────────────────────────────────

    def clear(self):
        while self.layout.count() > 1:
            item = self.layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._last_date = None

    def search_by_date(self, date_str):
        self.clear()
        self._load_offset = 0
        self.load_chat_page(start_date=date_str)
