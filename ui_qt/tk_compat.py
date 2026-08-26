"""
ui_qt/tk_compat.py - tkinter 兼容适配器
让 sleep_mode.py 等业务逻辑模块无需修改即可在 PyQt 环境运行。
提供 after / after_cancel / iconify / deiconify / lift 方法。
"""
from PyQt5.QtCore import QTimer, Qt


class TkCompat:
    """包装 QWidget，提供 tkinter 兼容的定时器和窗口方法。"""

    def __init__(self, widget):
        self._widget = widget
        self._timers = {}
        self._next_id = 0

    def after(self, ms, callback, *args):
        tid = self._next_id
        self._next_id += 1
        timer = QTimer(self._widget)
        timer.setSingleShot(True)

        def _fire():
            self._timers.pop(tid, None)
            if args:
                callback(*args)
            else:
                callback()

        timer.timeout.connect(_fire)
        timer.start(ms)
        self._timers[tid] = timer
        return tid

    def after_cancel(self, timer_id):
        t = self._timers.pop(timer_id, None)
        if t is not None:
            t.stop()
            t.deleteLater()

    def iconify(self):
        self._widget.showMinimized()

    def deiconify(self):
        self._widget.showNormal()

    def lift(self):
        self._widget.raise_()
        self._widget.activateWindow()
