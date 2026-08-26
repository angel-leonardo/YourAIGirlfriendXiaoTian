"""
main.py - AI 女友聊天助手 v0.8 入口 (PyQt5 前端)
v0.8: 遗忘机制 + 记忆整理 + 7天剧本 + 新闻观点 + 自然心跳
"""
import os
import sys
import threading
import random
from datetime import datetime

# 支持本地安装的 PyQt5（pyqt_libs 目录）
_pyqt_libs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pyqt_libs")
if os.path.isdir(_pyqt_libs):
    sys.path.insert(0, _pyqt_libs)

from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QFont, QIcon, QColor
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QMenu, QAction, QMessageBox, QStatusBar,
)

from config import (
    APP_DIR, CONFIG_FILE, CHAT_FILE, IMAGES_DIR,
    SYSTEM_PROMPT, BUBBLE_TAG, IMAGE_TAG, LINK_TAG,
)
from models import ModelManager
from memory import (
    load_memories, extract_memory, load_short_term_memory, append_short_term_memory,
    MemoryManager,
)
from news_knowledge import get_news_context
from chat_history import (
    load_chat_bubbles, append_bubble, append_image_bubble, append_link_bubble,
    append_quote_bubble,
)
from message_splitter import split_message
from settings import load_settings, save_settings
from heartbeat import HeartbeatManager
from sleep_mode import SleepManager
from image_handler import ImageHandler
from script_manager import get_or_generate_script
from profile_manager import ensure_profile, get_profile_text, invalidate_profile

from ui_qt.chat_area import ChatArea
from ui_qt.input_area import InputArea
from ui_qt.dialogs import DateSearchDialog
from ui_qt.settings_dialog import SettingsDialog
from ui_qt.background_dialog import BackgroundDialog
from ui_qt.tk_compat import TkCompat


class _SignalRelay(QObject):
    """跨线程信号中继，用于从后台线程安全调用 UI 方法。"""
    call_ui = pyqtSignal(object, tuple)
    call_delayed = pyqtSignal(int, object, tuple)


class GirlfriendChatApp(QMainWindow):
    """主应用窗口（PyQt5）"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("小甜")

        # ── 跨线程信号 ─────────────────────────────────────────────
        self._relay = _SignalRelay()
        self._relay.call_ui.connect(self._exec_on_ui)
        self._relay.call_delayed.connect(self._exec_delayed_on_ui)

        # ── 加载配置 ─────────────────────────────────────────────
        self.config = self._load_config()
        if not self.config or not self.config.get("api_key"):
            QMessageBox.critical(self, "错误", "请在 config.txt 中填写你的 API Key")
            self.close()
            return

        self.settings = load_settings()
        try:
            win_w = int(self.settings.get("window_width", "800"))
            win_h = int(self.settings.get("window_height", "1100"))
        except ValueError:
            win_w, win_h = 800, 1100
        self.setGeometry(100, 100, win_w, win_h)
        self.setMinimumSize(500, 600)

        # ── 初始化模型管理器 ─────────────────────────────────────
        self.model_manager = ModelManager(self.config)
        self.image_handler = ImageHandler(self.model_manager)
        self.heartbeat_manager = HeartbeatManager(self.model_manager, self.settings)
        # v0.8: 记忆管理器
        self.memory_manager = MemoryManager()
        self.xiaotian_profile = None  # 小甜喜好画像缓存

        # ── 状态变量 ─────────────────────────────────────────────
        self.is_responding = False
        self.chat_history = []
        self.last_user_activity = datetime.now()
        self.reaction_timer = QTimer(self)
        self.reaction_timer.setSingleShot(True)
        self.reaction_timer.timeout.connect(self._fire_reaction)
        self.heartbeat_timer = QTimer(self)
        self.heartbeat_timer.setSingleShot(True)
        self.heartbeat_timer.timeout.connect(self._fire_heartbeat)
        self.pending_user_msgs = []
        self.pending_images = []
        self.current_ai_response = None
        self.recent_messages = []

        # ── 构建 UI ──────────────────────────────────────────────
        self._build_menu()
        self._build_ui()

        # ── 初始化睡眠管理器（使用 TkCompat 兼容适配器）─────────
        self._tk_compat = TkCompat(self)
        self.sleep_manager = SleepManager(self._tk_compat, self.settings, {
            "on_enter_sleep": self._on_enter_sleep,
            "on_exit_sleep": self._on_exit_sleep,
        })

        # ── 加载历史 & 启动后台任务 ──────────────────────────────
        self.chat_area.load_chat_page()
        self._schedule_heartbeat()
        self.sleep_manager.start()
        self._schedule_daily_share_check()
        # 窗口显示后更新气泡宽度（viewport 此时才有真实尺寸）
        QTimer.singleShot(200, self.chat_area.update_bubble_widths)

        # ── v0.8: 启动时记录打开 + 自动遗忘检查 + 剧本预热 + 画像预热 ─────
        self.memory_manager.record_open()
        if self.memory_manager.should_auto_forget():
            self._set_status("小甜在整理记忆…")
            threading.Thread(target=self._do_auto_forget, daemon=True).start()
        # 预热7天剧本（后台）
        threading.Thread(target=self._warmup_script, daemon=True).start()
        # 预热小甜喜好画像（后台）
        threading.Thread(target=self._warmup_profile, daemon=True).start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'chat_area'):
            QTimer.singleShot(150, self.chat_area.update_bubble_widths)

    # ─── 跨线程辅助 ───────────────────────────────────────────────

    def _post(self, func, *args):
        """从任意线程安全调用 UI 方法（等价于 tkinter root.after(0, ...)）。"""
        self._relay.call_ui.emit(func, args)

    def _post_delayed(self, ms, func, *args):
        """延迟 ms 毫秒后在主线程执行（线程安全）。"""
        self._relay.call_delayed.emit(ms, func, args)

    def _exec_on_ui(self, func, args):
        func(*args)

    def _exec_delayed_on_ui(self, ms, func, args):
        QTimer.singleShot(ms, lambda: func(*args))

    # ─── 配置加载 ─────────────────────────────────────────────────

    def _load_config(self):
        config = {}
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if "=" in line and not line.startswith("#"):
                        key, val = line.split("=", 1)
                        config[key.strip()] = val.strip()
        except FileNotFoundError:
            QMessageBox.critical(self, "错误", f"找不到配置文件: {CONFIG_FILE}")
            return None
        return config

    # ─── 菜单 ─────────────────────────────────────────────────────

    def _build_menu(self):
        menubar = self.menuBar()
        menu = menubar.addMenu("菜单")

        act_settings = QAction("设置", self)
        act_settings.triggered.connect(self._open_settings)
        menu.addAction(act_settings)

        act_search = QAction("查找聊天记录", self)
        act_search.triggered.connect(self._open_date_search)
        menu.addAction(act_search)

        menu.addSeparator()

        act_bg = QAction("聊天背景…", self)
        act_bg.triggered.connect(self._open_background)
        menu.addAction(act_bg)

    def _open_settings(self):
        dlg = SettingsDialog(self, self.settings, self._apply_settings)
        dlg.exec_()

    def _open_date_search(self):
        dlg = DateSearchDialog(self, self._search_by_date)
        dlg.exec_()

    def _open_background(self):
        dlg = BackgroundDialog(self, self.settings, self.chat_area, self.model_manager)
        dlg.exec_()

    def _search_by_date(self, date_str):
        self.chat_area.search_by_date(date_str)
        self.status_bar.setText(f"已跳转到 {date_str}")
        self._post_delayed(3000, lambda: self.status_bar.setText("就绪"))

    def _apply_settings(self, new_settings):
        old_identity = self.settings.get("identity", "")
        self.settings = new_settings
        self.heartbeat_manager.settings = new_settings

        # v0.8: 身份变更时清除旧剧本和画像
        new_identity = new_settings.get("identity", "")
        if new_identity != old_identity:
            self.heartbeat_manager.invalidate_script()
            invalidate_profile()
            self.xiaotian_profile = None
            threading.Thread(target=self._warmup_script, daemon=True).start()
            threading.Thread(target=self._warmup_profile, daemon=True).start()

        try:
            win_w = int(new_settings.get("window_width", "800"))
            win_h = int(new_settings.get("window_height", "1100"))
        except ValueError:
            win_w, win_h = 800, 1100
        self.resize(win_w, win_h)
        self._cancel_heartbeat()
        if not self.sleep_manager.sleep_mode:
            self._schedule_heartbeat()

    # ─── UI 构建 ──────────────────────────────────────────────────

    def _build_ui(self):
        self.setStyleSheet(
            "QMainWindow { background: #f5f5f5; }"
            "QMenuBar { background: #fff; border-bottom: 1px solid #e0e0e0; }"
            "QMenuBar::item:selected { background: #e8f5e9; }"
            "QMenu { background: #fff; border: 1px solid #ddd; }"
            "QMenu::item:selected { background: #e8f5e9; }"
        )

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 聊天区域
        self.chat_area = ChatArea(central, self.settings)
        layout.addWidget(self.chat_area.scroll, 1)

        # 输入区域
        self.input_area = InputArea(self._on_send_text, self._on_send_image, central)
        layout.addWidget(self.input_area)

        # 状态栏
        self.status_bar = QStatusBar()
        self.status_bar.setFont(QFont("Microsoft YaHei", 9))
        self.status_bar.setStyleSheet(
            "QStatusBar { background: #fff; border-top: 1px solid #e0e0e0; color: #666; }"
            "QStatusBar::item { border: none; }"
        )
        self.status_bar.setSizeGripEnabled(False)
        self.status_bar.showMessage("就绪")
        layout.addWidget(self.status_bar)

    def _set_status(self, text):
        self.status_bar.showMessage(text)

    # ─── 发送消息 ─────────────────────────────────────────────────

    def _on_send_text(self, text, quoted_msg=None):
        if not text:
            return
        self.chat_area.add_text_bubble(text, is_user=True)
        append_bubble("用户", text)
        self.last_user_activity = datetime.now()
        self._cancel_heartbeat()

        msg_info = {
            "text": text,
            "role": "user",
            "ts": datetime.now().strftime("%H:%M"),
            "quoted": quoted_msg,
        }
        self.pending_user_msgs.append(msg_info)
        self._cancel_reaction()
        self._schedule_reaction()

    def _on_send_image(self, file_path):
        rel_path = self.image_handler.save_user_image(file_path)
        if not rel_path:
            QMessageBox.critical(self, "错误", "图片保存失败")
            return
        self.chat_area.add_image_bubble(rel_path, is_user=True)
        append_image_bubble("用户", rel_path)
        self.last_user_activity = datetime.now()
        self._cancel_heartbeat()
        self.pending_images.append(rel_path)
        self._cancel_reaction()
        self._schedule_reaction()

    # ─── Reaction Timer ───────────────────────────────────────────

    def _cancel_reaction(self):
        self.reaction_timer.stop()

    def _schedule_reaction(self):
        try:
            min_s = int(self.settings.get("reaction_min", 1))
            max_s = int(self.settings.get("reaction_max", 5))
        except ValueError:
            min_s, max_s = 1, 5
        delay_ms = int(random.uniform(min_s, max_s) * 1000)
        self.reaction_timer.start(delay_ms)

    def _fire_reaction(self):
        msgs = list(self.pending_user_msgs)
        images = list(self.pending_images)
        self.pending_user_msgs = []
        self.pending_images = []
        if not msgs and not images:
            return

        last_msg = msgs[-1] if msgs else None
        user_msg = last_msg["text"] if last_msg else ""
        quoted_msg = last_msg.get("quoted") if last_msg else None

        self.is_responding = True
        self._set_status("小甜正在输入…")

        threading.Thread(
            target=self._call_api, args=(user_msg, images, msgs, quoted_msg), daemon=True
        ).start()

    # ─── API 调用 ─────────────────────────────────────────────────

    def _call_api(self, user_msg, user_images=None, all_user_msgs=None, quoted_msg=None):
        user_images = user_images or []
        all_user_msgs = all_user_msgs or []

        memories = load_memories()
        system_full = SYSTEM_PROMPT
        if memories:
            system_full += f"\n\n你记住的关于用户的信息：\n{memories}"

        short_term = load_short_term_memory()
        if short_term:
            system_full += f"\n\n最近的对话记录：\n{short_term}"

        has_news, news_context = get_news_context(user_msg, self.model_manager)
        if has_news and news_context:
            system_full += f"\n\n{news_context}"

        # v0.8: 注入小甜的喜好画像（作为她的真实身份信息）
        profile_text = get_profile_text(self.xiaotian_profile)
        if profile_text:
            system_full += f"\n\n{profile_text}"

        if quoted_msg:
            system_full += f"\n\n用户引用了你之前的话：「{quoted_msg.get('text', '')}」\n请考虑这个引用来回复。"

        if len(all_user_msgs) > 1:
            extra_msgs = all_user_msgs[:-1]
            extra_text = "\n".join([m["text"] for m in extra_msgs])
            system_full += f"\n\n用户在等待你回复时又发送了以下消息，请一并考虑：\n{extra_text}"

        messages = [{"role": "system", "content": system_full}]

        recent = self.chat_history[-40:]
        merged = []
        for msg in recent:
            if msg["role"] == "assistant" and merged and merged[-1]["role"] == "assistant":
                merged[-1]["content"] += "\n" + msg["content"]
            else:
                merged.append(dict(msg))
        messages.extend(merged)

        if user_images:
            image_descriptions = []
            for img_path in user_images:
                desc = self.image_handler.analyze_image(img_path, user_msg)
                image_descriptions.append(desc)

            if user_msg and image_descriptions:
                combined = user_msg + "\n\n[用户发送了图片，图片内容：" + "；".join(image_descriptions) + "]"
            elif image_descriptions:
                combined = "[用户发送了图片，图片内容：" + "；".join(image_descriptions) + "]"
            else:
                combined = user_msg
            messages.append({"role": "user", "content": combined})
        else:
            messages.append({"role": "user", "content": user_msg})

        try:
            ai_msg = self.model_manager.chat(
                messages=messages,
                temperature=0.8,
                max_tokens=500,
            )
        except Exception as e:
            ai_msg = f"抱歉，出了点问题：{str(e)[:100]}"

        self._post(self._handle_response, user_msg, ai_msg, user_images, all_user_msgs, quoted_msg)

    def _handle_response(self, user_msg, ai_msg, user_images=None, all_user_msgs=None, quoted_msg=None):
        all_user_msgs = all_user_msgs or []
        has_interruption = len(self.pending_user_msgs) > 0

        try:
            drop_ratio = int(self.settings.get("interrupt_drop_ratio", 60)) / 100
        except ValueError:
            drop_ratio = 0.6

        if has_interruption:
            if random.random() < drop_ratio:
                self.is_responding = False
                return
            else:
                use_quote_reply = True
        else:
            use_quote_reply = False

        if user_msg:
            self.chat_history.append({"role": "user", "content": user_msg})
        self.chat_history.append({"role": "assistant", "content": ai_msg})

        split_msgs = split_message(ai_msg)
        is_multi = len(split_msgs) > 1

        if use_quote_reply and user_msg:
            self.chat_area.add_quote_bubble(
                split_msgs[0] if split_msgs else ai_msg,
                user_msg, "user", is_user=False, scroll=True
            )
            append_quote_bubble("小甜", split_msgs[0] if split_msgs else ai_msg, user_msg, "用户", is_split=is_multi)
            for part in split_msgs[1:]:
                self.chat_area.add_text_bubble(part, is_user=False, scroll=True)
                append_bubble("小甜", part, is_split=is_multi)
        else:
            self.chat_area.add_split_bubbles(split_msgs, is_user=False)
            for part in split_msgs:
                append_bubble("小甜", part, is_split=is_multi)

        self.is_responding = False
        self._set_status("就绪")
        self.last_user_activity = datetime.now()

        self.recent_messages.append({"text": user_msg, "role": "user", "ts": datetime.now().strftime("%H:%M")})
        self.recent_messages.append({"text": ai_msg, "role": "assistant", "ts": datetime.now().strftime("%H:%M")})
        if len(self.recent_messages) > 20:
            self.recent_messages = self.recent_messages[-20:]

        full_msg = user_msg
        threading.Thread(
            target=extract_memory, args=(full_msg, ai_msg, self.model_manager), daemon=True,
        ).start()
        append_short_term_memory(full_msg, ai_msg)

        if not self.sleep_manager.sleep_mode:
            self._schedule_heartbeat()

    # ─── Heartbeat ────────────────────────────────────────────────

    def _cancel_heartbeat(self):
        self.heartbeat_timer.stop()

    def _schedule_heartbeat(self):
        enabled = self.settings.get("heartbeat_enabled", "true").lower() == "true"
        if not enabled or self.sleep_manager.sleep_mode:
            return
        try:
            min_min = int(self.settings.get("heartbeat_min", 5))
            max_min = int(self.settings.get("heartbeat_max", 10))
        except ValueError:
            min_min, max_min = 5, 10
        delay_ms = int(random.uniform(min_min, max_min) * 60 * 1000)
        self.heartbeat_timer.start(delay_ms)

    def _fire_heartbeat(self):
        now = datetime.now()
        if (now - self.last_user_activity).total_seconds() < 120:
            self._schedule_heartbeat()
            return
        if self.is_responding or self.sleep_manager.sleep_mode:
            self._schedule_heartbeat()
            return

        if self.heartbeat_manager.should_share_today():
            threading.Thread(target=self._do_daily_share, daemon=True).start()
            return

        threading.Thread(target=self._do_heartbeat_topic, daemon=True).start()

    def _do_heartbeat_topic(self):
        result = self.heartbeat_manager.generate_topic()
        content = result.get("content", "")
        link = result.get("link")

        if not content:
            self._post(self._schedule_heartbeat)
            return

        self.chat_history.append({"role": "assistant", "content": content})
        append_bubble("小甜", content, is_split=False)
        self._post(self.chat_area.add_text_bubble, content, False, True, True)

        if link:
            desc = "我看到一个相关的链接，你看看～"
            self._post_delayed(500, self._show_heartbeat_link, link, desc)

        self._post(self._set_status, "小甜主动发起了话题")
        self._post_delayed(3000, lambda: self._set_status("就绪"))
        self._post_delayed(1000, self._schedule_heartbeat)

    def _show_heartbeat_link(self, url, desc):
        append_link_bubble("小甜", url, desc)
        self.chat_area.add_link_bubble(url, desc, is_user=False)

    # ─── 每日分享 ─────────────────────────────────────────────────

    def _schedule_daily_share_check(self):
        if not self.sleep_manager.sleep_mode and self.heartbeat_manager.should_share_today():
            pass
        self._post_delayed(30 * 60 * 1000, self._schedule_daily_share_check)

    def _do_daily_share(self):
        result = self.heartbeat_manager.generate_share_content()
        if not result:
            self._post(self._schedule_heartbeat)
            return

        share_type = result.get("type")

        if share_type == "image":
            prompt = result.get("prompt", "可爱的图片")
            self._post(self._set_status, "小甜正在画画…")

            img_path = self.image_handler.generate_and_save(prompt)
            if img_path:
                result["image_path"] = img_path
                self._post(self._show_share_image, img_path, prompt)
                self.heartbeat_manager.record_share()
            else:
                self._post(self._fallback_share_link)
        elif share_type == "link":
            url = result.get("url", "")
            desc = result.get("description", "看看这个！")
            if url:
                self._post(self._show_share_link, url, desc)
                self.heartbeat_manager.record_share()
            else:
                self._post(self._schedule_heartbeat)

    def _show_share_image(self, img_path, description):
        self.chat_history.append({"role": "assistant", "content": description})
        append_bubble("小甜", description, is_split=False)
        self.chat_area.add_text_bubble(description, is_user=False, is_heartbeat=True)
        append_image_bubble("小甜", img_path)
        self.chat_area.add_image_bubble(img_path, is_user=False)
        self._set_status("小甜分享了一张图片")
        self._post_delayed(3000, lambda: self._set_status("就绪"))
        self._schedule_heartbeat()

    def _show_share_link(self, url, description):
        self.chat_history.append({"role": "assistant", "content": description})
        append_link_bubble("小甜", url, description)
        self.chat_area.add_link_bubble(url, description, is_user=False)
        self.chat_area.add_text_bubble(description, is_user=False, is_heartbeat=True)
        self._set_status("小甜分享了一个链接")
        self._post_delayed(3000, lambda: self._set_status("就绪"))
        self._schedule_heartbeat()

    def _fallback_share_link(self):
        result = self.heartbeat_manager._generate_link_share(load_memories())
        if result and result.get("url"):
            self._show_share_link(result["url"], result.get("description", "看看这个！"))
            self.heartbeat_manager.record_share()
        else:
            self._schedule_heartbeat()

    # ─── v0.8: 遗忘 & 剧本 ───────────────────────────────────────

    def _do_auto_forget(self):
        """后台执行自动遗忘 + 记忆整理。"""
        try:
            forget_count, consolidate_count = self.memory_manager.auto_forget(
                self.model_manager
            )
            if forget_count > 0 or consolidate_count > 0:
                msg_parts = []
                if forget_count > 0:
                    msg_parts.append(f"遗忘了{forget_count}条旧记忆")
                if consolidate_count > 0:
                    msg_parts.append(f"整理了{consolidate_count}条记忆")
                summary = "，".join(msg_parts)
                self._post(self._set_status, f"小甜{summary}")
                self._post_delayed(3000, lambda: self._set_status("就绪"))
            else:
                self._post(self._set_status, "就绪")
        except Exception:
            self._post(self._set_status, "就绪")

    def _warmup_script(self):
        """后台预热7天剧本。"""
        try:
            script_data = get_or_generate_script(self.model_manager, self.settings)
            if script_data:
                self.heartbeat_manager.script_data = script_data
        except Exception:
            pass

    def _warmup_profile(self):
        """后台预热小甜喜好画像。"""
        try:
            identity = self.settings.get("identity", "大学生")
            profile = ensure_profile(self.model_manager, identity)
            if profile:
                self.xiaotian_profile = profile
        except Exception:
            pass

    def closeEvent(self, event):
        """窗口关闭时记录退出时间戳。"""
        try:
            self.memory_manager.record_exit()
        except Exception:
            pass
        event.accept()

    # ─── Sleep Callbacks ──────────────────────────────────────────

    def _on_enter_sleep(self):
        self._cancel_heartbeat()
        goodnight = "我睡啦，晚安～明天再找你聊天哦，早点休息！"
        self.chat_history.append({"role": "assistant", "content": goodnight})
        append_bubble("小甜", goodnight, is_split=False)
        self.chat_area.add_text_bubble(goodnight, is_user=False, is_heartbeat=True, scroll=False)
        self._set_status("小甜去睡觉了 💤")

    def _on_exit_sleep(self):
        morning = "早上好呀！睡得好吗？新的一天开始啦～"
        self.chat_history.append({"role": "assistant", "content": morning})
        append_bubble("小甜", morning, is_split=False)
        self.chat_area.add_text_bubble(morning, is_user=False, is_heartbeat=True, scroll=False)
        self._set_status("小甜醒来了！早上好～")
        self.heartbeat_manager.last_share_date = None
        self.heartbeat_manager.today_share_count = 0
        self._schedule_heartbeat()


def main():
    import sys
    app = QApplication(sys.argv)
    app.setApplicationName("小甜")
    window = GirlfriendChatApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
