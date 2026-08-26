"""
ui_qt/settings_dialog.py - PyQt5 设置对话框（v0.8 新增身份 & 剧本分享设置）
"""
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QLineEdit, QCheckBox, QPushButton, QSpinBox, QGroupBox,
    QScrollArea, QWidget, QFrame, QColorDialog, QMessageBox,
)

from settings import load_settings, save_settings
from config import DEFAULT_IDENTITY


class SettingsDialog(QDialog):
    """设置对话框（PyQt5 版本）"""

    def __init__(self, parent, settings, on_save):
        super().__init__(parent)
        self.settings = settings
        self.on_save = on_save
        self.setWindowTitle("设置")
        self.setMinimumWidth(420)
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(10)

        # ── v0.8: 小甜身份 ──
        identity_group = QGroupBox("小甜身份")
        id_form = QFormLayout(identity_group)
        id_form.setLabelAlignment(Qt.AlignRight)

        self.var_identity = QLineEdit(self.settings.get("identity", DEFAULT_IDENTITY))
        self.var_identity.setPlaceholderText("例如：大学生、高中生、上班族…")
        id_form.addRow("身份设定", self.var_identity)

        id_desc = QLabel("小甜会按这个身份生成7天剧本，主动分享自己的日常")
        id_desc.setStyleSheet("color: #888; font-size: 11px;")
        id_form.addRow("", id_desc)
        outer.addWidget(identity_group)

        # ── Heartbeat ──
        hb_group = QGroupBox("Heartbeat 心跳")
        hb_form = QFormLayout(hb_group)
        hb_form.setLabelAlignment(Qt.AlignRight)

        self.var_min = QLineEdit(self.settings.get("heartbeat_min", "5"))
        self.var_max = QLineEdit(self.settings.get("heartbeat_max", "10"))
        self.var_enabled = QCheckBox()
        self.var_enabled.setChecked(self.settings.get("heartbeat_enabled", "true").lower() == "true")
        self.var_preset = QLineEdit(self.settings.get("heartbeat_preset_ratio", "30"))
        self.var_news = QLineEdit(self.settings.get("heartbeat_news_ratio", "35"))
        self.var_personal = QLineEdit(self.settings.get("heartbeat_personalized_ratio", "35"))
        self.var_script_share = QLineEdit(self.settings.get("script_share_ratio", "40"))

        hb_form.addRow("最小间隔(分钟)", self.var_min)
        hb_form.addRow("最大间隔(分钟)", self.var_max)
        hb_form.addRow("开关", self.var_enabled)
        hb_form.addRow("预设话题比例(%)", self.var_preset)
        hb_form.addRow("新闻热点比例(%)", self.var_news)
        hb_form.addRow("个性化话题比例(%)", self.var_personal)
        hb_form.addRow("剧本分享概率(%)", self.var_script_share)
        outer.addWidget(hb_group)

        # ── 每日分享 ──
        ds_group = QGroupBox("每日内容分享")
        ds_form = QFormLayout(ds_group)
        ds_form.setLabelAlignment(Qt.AlignRight)

        self.var_daily = QCheckBox()
        self.var_daily.setChecked(self.settings.get("daily_share_enabled", "true").lower() == "true")
        self.var_daily_min = QLineEdit(self.settings.get("daily_share_min", "1"))
        self.var_daily_max = QLineEdit(self.settings.get("daily_share_max", "2"))

        ds_form.addRow("开关", self.var_daily)
        ds_form.addRow("每日最少分享数", self.var_daily_min)
        ds_form.addRow("每日最多分享数", self.var_daily_max)
        outer.addWidget(ds_group)

        # ── 聊天设置 ──
        chat_group = QGroupBox("聊天设置")
        chat_form = QFormLayout(chat_group)
        chat_form.setLabelAlignment(Qt.AlignRight)

        self.var_drop = QLineEdit(self.settings.get("interrupt_drop_ratio", "60"))
        chat_form.addRow("被打断丢包概率(%)", self.var_drop)
        outer.addWidget(chat_group)

        # ── 睡眠 ──
        sleep_group = QGroupBox("睡眠模式")
        sleep_form = QFormLayout(sleep_group)
        sleep_form.setLabelAlignment(Qt.AlignRight)

        self.var_sleep_start = QLineEdit(self.settings.get("sleep_start", "0"))
        self.var_sleep_end = QLineEdit(self.settings.get("sleep_end", "8"))
        self.var_cleanup = QLineEdit(self.settings.get("cleanup_rate", "5"))

        sleep_form.addRow("睡眠开始(小时)", self.var_sleep_start)
        sleep_form.addRow("睡眠结束(小时)", self.var_sleep_end)
        sleep_form.addRow("记忆清理率(%)", self.var_cleanup)
        outer.addWidget(sleep_group)

        # ── 界面 ──
        ui_group = QGroupBox("界面设置")
        ui_form = QFormLayout(ui_group)
        ui_form.setLabelAlignment(Qt.AlignRight)

        self.var_win_w = QLineEdit(self.settings.get("window_width", "800"))
        self.var_win_h = QLineEdit(self.settings.get("window_height", "1100"))

        ui_form.addRow("窗口宽度(px)", self.var_win_w)
        ui_form.addRow("窗口高度(px)", self.var_win_h)
        outer.addWidget(ui_group)

        # ── 其他 ──
        other_group = QGroupBox("其他")
        other_form = QFormLayout(other_group)
        other_form.setLabelAlignment(Qt.AlignRight)

        self.var_reaction_min = QLineEdit(self.settings.get("reaction_min", "1"))
        self.var_reaction_max = QLineEdit(self.settings.get("reaction_max", "5"))
        self.var_page_size = QLineEdit(self.settings.get("page_size", "100"))

        other_form.addRow("反应延迟 最小(秒)", self.var_reaction_min)
        other_form.addRow("反应延迟 最大(秒)", self.var_reaction_max)
        other_form.addRow("每次加载消息数", self.var_page_size)
        outer.addWidget(other_group)

        # ── 保存按钮 ──
        save_btn = QPushButton("保存")
        save_btn.setFixedHeight(36)
        save_btn.setStyleSheet(
            "QPushButton { background: #4caf50; color: white; border: none; border-radius: 8px;"
            "  font-size: 14px; font-weight: bold; }"
            "QPushButton:hover { background: #43a047; }"
        )
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.clicked.connect(self._save)
        outer.addWidget(save_btn)

        for w in self.findChildren(QLineEdit):
            w.setFixedHeight(28)
            w.setMaximumWidth(120)
            w.setStyleSheet(
                "QLineEdit { border: 1px solid #ccc; border-radius: 4px; padding: 2px 6px; }"
                "QLineEdit:focus { border: 1px solid #4caf50; }"
            )

    def _save(self):
        try:
            # v0.8: 身份 & 剧本分享
            self.settings["identity"] = self.var_identity.text().strip() or DEFAULT_IDENTITY
            self.settings["script_share_ratio"] = self.var_script_share.text()
            # Heartbeat
            self.settings["heartbeat_min"] = self.var_min.text()
            self.settings["heartbeat_max"] = self.var_max.text()
            self.settings["heartbeat_enabled"] = str(self.var_enabled.isChecked()).lower()
            self.settings["heartbeat_preset_ratio"] = self.var_preset.text()
            self.settings["heartbeat_news_ratio"] = self.var_news.text()
            self.settings["heartbeat_personalized_ratio"] = self.var_personal.text()
            # 每日分享
            self.settings["daily_share_enabled"] = str(self.var_daily.isChecked()).lower()
            self.settings["daily_share_min"] = self.var_daily_min.text()
            self.settings["daily_share_max"] = self.var_daily_max.text()
            # 聊天设置
            self.settings["interrupt_drop_ratio"] = self.var_drop.text()
            # 睡眠
            self.settings["sleep_start"] = self.var_sleep_start.text()
            self.settings["sleep_end"] = self.var_sleep_end.text()
            self.settings["cleanup_rate"] = self.var_cleanup.text()
            # 其他
            self.settings["reaction_min"] = self.var_reaction_min.text()
            self.settings["reaction_max"] = self.var_reaction_max.text()
            self.settings["page_size"] = self.var_page_size.text()
            self.settings["window_width"] = self.var_win_w.text()
            self.settings["window_height"] = self.var_win_h.text()
            save_settings(self.settings)
            self.on_save(self.settings)
        except Exception as e:
            QMessageBox.critical(self, "保存失败", str(e))
            return
        self.accept()
