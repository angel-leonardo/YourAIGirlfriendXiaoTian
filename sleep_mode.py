"""
sleep_mode.py - 睡眠模式管理
检测睡眠时间，自动发送晚安/早安消息，触发记忆清理
"""
import threading
from datetime import datetime

from memory import cleanup_memories


class SleepManager:
    """睡眠模式管理器"""

    def __init__(self, root, settings, callbacks):
        """
        root: tkinter root window
        settings: 设置字典
        callbacks: dict 包含:
            on_enter_sleep: 进入睡眠时回调
            on_exit_sleep: 退出睡眠时回调
        """
        self.root = root
        self.settings = settings
        self.callbacks = callbacks
        self.sleep_mode = False
        self.sleep_checker_id = None
        self.goodnight_sent = False

    def start(self):
        """启动睡眠检测"""
        self._check_sleep_mode()

    def stop(self):
        """停止睡眠检测"""
        if self.sleep_checker_id is not None:
            self.root.after_cancel(self.sleep_checker_id)
            self.sleep_checker_id = None

    def _check_sleep_mode(self):
        """每分钟检查一次是否应该进入/退出睡眠模式"""
        try:
            sleep_start = int(self.settings.get("sleep_start", 0))
            sleep_end = int(self.settings.get("sleep_end", 8))
        except ValueError:
            sleep_start, sleep_end = 0, 8

        current_hour = datetime.now().hour
        should_sleep = self._is_in_sleep_range(current_hour, sleep_start, sleep_end)

        if should_sleep and not self.sleep_mode:
            self._enter_sleep()
        elif not should_sleep and self.sleep_mode:
            self._exit_sleep()

        self.sleep_checker_id = self.root.after(60000, self._check_sleep_mode)

    def _is_in_sleep_range(self, hour, start, end):
        """判断当前小时是否在睡眠范围内（支持跨午夜）"""
        if start < end:
            return start <= hour < end
        elif start > end:  # 跨午夜，如 23-7
            return hour >= start or hour < end
        else:
            return False

    def _enter_sleep(self):
        """进入睡眠模式"""
        self.sleep_mode = True
        if self.callbacks.get("on_enter_sleep"):
            self.callbacks["on_enter_sleep"]()

        # 后台清理记忆
        cleanup_rate = int(self.settings.get("cleanup_rate", 5)) / 100.0
        threading.Thread(target=cleanup_memories, args=(cleanup_rate,), daemon=True).start()

        # 2秒后最小化窗口
        self.root.after(2000, lambda: self.root.iconify())

    def _exit_sleep(self):
        """退出睡眠模式"""
        self.sleep_mode = False
        self.root.deiconify()
        self.root.lift()
        if self.callbacks.get("on_exit_sleep"):
            self.callbacks["on_exit_sleep"]()
