import tkinter as tk
from tkinter import ttk, messagebox
import openai
import os
import sys
import threading
import random
import re
from datetime import datetime, timedelta

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(APP_DIR, "config.txt")
CHAT_FILE = os.path.join(APP_DIR, "chat_history.txt")
MEMORY_FILE = os.path.join(APP_DIR, "memories.txt")
CURRENT_MEMORY_FILE = os.path.join(APP_DIR, "current_memory.txt")

SYSTEM_PROMPT = (
    "你是我的女朋友，你叫\"小甜\"。用中文和我聊天。"
    "语气要自然，像真实的情侣聊天一样，不要每句话都那么体贴和正式。"
    "偶尔可以撒娇，偶尔也可以调皮一下，开个小玩笑或者犯点小迷糊都很正常。"
    "关心我可以，但不要每次都嘘寒问暖，那样太假。"
    "有时候简短回复就好，比如\"嗯嗯\"\"哈哈\"\"哦\"\"啊？\"这种。"
    "回复不要太长，一般不超过20个字。"
    "不要总是用感叹号和波浪号，正常聊天很少用那么多语气词。"
    "不要每句话都说关心人的话，偶尔怼我一下、损我一下、或者懒洋洋地回个\"哦\"也很正常。"
    "语气词要有节制，\"哈哈\"\"嗯\"\"行吧\"\"笑死\"这种短句比完整长句更自然。"
)

HEARTBEAT_TOPICS = [
    "今天吃了什么好吃的呀？有没有好好吃饭？",
    "最近有没有看什么好看的剧或者电影？给我推荐一下嘛～",
    "周末有什么计划呀？要不要一起云约会？",
    "实习工作还顺利吗？有没有遇到什么有趣的事情？",
    "今天天气怎么样？出门的时候记得带伞或者防晒哦～",
    "最近有没有在听什么好听的歌？分享一首给我嘛！",
    "你毕业论文现在进度怎么样啦？需不需要我给你加加油？",
    "今天心情怎么样呀？有没有什么想跟我吐槽的？",
    "你最喜欢的食物是什么来着？突然好想知道～",
    "最近有没有学到什么新技能？快给我展示一下！",
    "你平时除了写论文都在干嘛呀？不会一直盯着屏幕吧？",
    "有没有什么想去旅行的地方？等我攒够钱一起去！",
    "你今天有没有遇到什么开心的小事？跟我说说嘛～",
    "你平时几点睡觉呀？不会又熬夜了吧？要注意身体哦！",
    "有没有什么一直想做但还没做的事情？说不定可以帮你实现～",
    "你觉得最幸福的一瞬间是什么时候呀？",
    "最近有没有健身或者运动？动一动对身体好哦～",
    "你小时候有什么特别搞笑的经历吗？好想听！",
    "如果现在可以瞬间移动，你最想去哪里？",
    "你今天有没有喝够水呀？别等到渴了才想起来哦～",
]

MEMORY_PRIORITY_RE = re.compile(r"^\[重要级:(\d+)\]")
MEMORY_DATE_RE = re.compile(r"^\[重要级:\d+\]\s*\[(\d{4}-\d{2}-\d{2})\]")
MAX_SPLIT_MSGS = 5        # max number of split messages
MAX_SPLIT_LEN = 20        # max chars per split message


def split_message(text):
    """Split a long AI response into multiple short messages (1-20 chars each, max 5).
    Respects punctuation/sentence boundaries when possible."""
    if len(text) <= MAX_SPLIT_LEN:
        return [text]

    parts = []
    remaining = text

    while remaining and len(parts) < MAX_SPLIT_MSGS:
        # If remaining fits in one chunk, take it all
        if len(remaining) <= MAX_SPLIT_LEN:
            parts.append(remaining)
            remaining = ""
            continue

        # If we've hit the max message count, grab the rest
        if len(parts) >= MAX_SPLIT_MSGS - 1:
            parts.append(remaining)
            remaining = ""
            continue

        # Try to split at natural punctuation within the first MAX_SPLIT_LEN chars
        chunk = remaining[:MAX_SPLIT_LEN]
        cut = MAX_SPLIT_LEN
        # Find last sentence-ending punctuation in the chunk
        for p in ["。", "！", "？", "；", "…", "\n"]:
            idx = chunk.rfind(p)
            if idx > 0:
                cut = idx + 1
                break
        else:
            # Fallback: split at last space or comma
            for p in [",", "，", " "]:
                idx = chunk.rfind(p)
                if idx > 0:
                    cut = idx + 1
                    break

        parts.append(remaining[:cut])
        remaining = remaining[cut:]

    # If there's still leftover, append it (exceeding max count slightly)
    if remaining:
        parts.append(remaining)

    return [p.strip() for p in parts if p.strip()]


# ─── Config / Memory I/O ───────────────────────────────────────────────

def load_config():
    config = {}
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    key, val = line.split("=", 1)
                    config[key.strip()] = val.strip()
    except FileNotFoundError:
        messagebox.showerror("错误", f"找不到配置文件: {CONFIG_FILE}")
        return None
    return config


def load_memories():
    memories = ""
    for fpath in [CURRENT_MEMORY_FILE, MEMORY_FILE]:
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content:
                    memories += content + "\n"
    return memories.strip()


def load_chat_bubbles(limit=None, start_date=None):
    """Load individual bubble lines from chat_history.txt.

    Args:
        limit: max bubbles to load (None = all, used for pagination)
        start_date: only load from this date (YYYY-MM-DD), or None for most recent

    Returns: list of {"role": "user"/"assistant", "content": "...", "ts": "...", "date": "YYYY-MM-DD"}
    """
    if not os.path.exists(CHAT_FILE):
        return []

    # Try backward compat conversion first
    _convert_old_format()

    # Read all non-empty lines
    with open(CHAT_FILE, "r", encoding="utf-8") as f:
        lines = [l.rstrip("\n") for l in f if l.strip()]

    if start_date:
        # Load from start_date onward
        result = []
        found_date = False
        for line in lines:
            ts = _parse_line_ts(line)
            if ts and ts[:10] >= start_date:
                found_date = True
            if found_date:
                bubble = _parse_bubble_line(line)
                if bubble:
                    result.append(bubble)
        return result

    # Pagination: load most recent `limit` bubbles
    if limit:
        lines = lines[-limit:]

    return [b for line in lines for b in [_parse_bubble_line(line)] if b]


def _parse_line_ts(line):
    """Extract timestamp string from a bubble line."""
    m = re.match(r"^\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})\]", line)
    return m.group(1) if m else None


def _parse_bubble_line(line):
    """Parse one bubble line into a dict. Returns None for invalid/old-format lines."""
    m = re.match(
        r"^\[(\d{4}-\d{2}-\d{2})\s+\d{2}:\d{2}\]\s+(\S+?)(\s+" + re.escape(BUBBLE_TAG) + r")?:\s*(.+)$",
        line
    )
    if not m:
        return None
    date, role, _, content = m.groups()
    # Map roles
    if role == "用户":
        return {"role": "user", "content": content, "ts": _parse_line_ts(line), "date": date}
    elif role in ("小甜", "女友"):
        return {"role": "assistant", "content": content, "ts": _parse_line_ts(line), "date": date}
    return None


def _convert_old_format():
    """One-time conversion: old paired format → v2 bubble format.

    Old format:
        [2026-07-28 14:30] 用户: hello
        [2026-07-28 14:30] 小甜: world

    New format:
        [2026-07-28 14:30] 用户: hello
        [2026-07-28 14:30] 小甜: world
        [2026-07-28 14:30] 小甜 @split: split part

    Detection: if the file contains lines WITHOUT the @split tag and WITHOUT blank-line
    separators between pairs, it might be old format. We check if there's a @split tag
    anywhere — if yes, already v2. If no, check if format looks paired.
    """
    if not os.path.exists(CHAT_FILE):
        return

    with open(CHAT_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    # Already converted if @split tag exists
    if BUBBLE_TAG in content:
        return

    # Also check: if lines contain blank-line separators, it's likely already v2
    # (v2 format has \n\n between each bubble)
    if "\n\n" in content and not BUBBLE_TAG in content:
        # Might be v2 without splits yet, or old format
        # Check if we have user/assistant alternating pattern
        lines = [l for l in content.split("\n") if l.strip()]
        if len(lines) < 2:
            return
        # If lines come in user/assistant pairs with no @split, it's old format
        # Old format has user line immediately followed by assistant line
        is_old = False
        for i in range(len(lines) - 1):
            if "] 用户:" in lines[i] and "] 小甜:" in lines[i + 1]:
                is_old = True
                break
        if not is_old:
            return

        # Convert: rewrite file with @split tags where AI text should be split
        new_lines = []
        i = 0
        while i < len(lines):
            user_m = re.match(r"^\[([^\]]+)\]\s*用户:\s*(.+)$", lines[i])
            if user_m and i + 1 < len(lines):
                ai_m = re.match(r"^\[([^\]]+)\]\s*(小甜|女友):\s*(.+)$", lines[i + 1])
                if ai_m:
                    # Old paired format: split the AI response
                    ts_user = user_m.group(1)
                    user_content = user_m.group(2).strip()
                    ai_content = ai_m.group(3).strip()

                    if user_content:
                        new_lines.append(f"[{ts_user}] 用户: {user_content}\n")

                    # Split AI response into individual bubbles
                    parts = split_message(ai_content)
                    ai_ts = ai_m.group(1)
                    is_multi = len(parts) > 1
                    for j, part in enumerate(parts):
                        tag = f" {BUBBLE_TAG}" if is_multi else ""
                        new_lines.append(f"[{ai_ts}] 小甜{tag}: {part}\n")
                    new_lines.append("\n")
                    i += 2
                    continue
            # Not a paired line, pass through
            new_lines.append(lines[i] + "\n")
            i += 1

        with open(CHAT_FILE, "w", encoding="utf-8") as f:
            f.writelines(new_lines)


BUBBLE_TAG = "@split"      # marker for split AI messages


def append_bubble(role, text, is_split=False):
    """Append a single bubble line to chat_history.txt. Each bubble = one line."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    tag = f" {BUBBLE_TAG}" if is_split else ""
    with open(CHAT_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {role}{tag}: {text}\n\n")


# ─── Memory extraction (with priority levels) ──────────────────────────

def extract_memory(user_msg, ai_msg, config):
    if not user_msg or not ai_msg:
        return
    extract_prompt = (
        "请从以下对话中提取关于用户的个人信息（名字、喜好、习惯、性格、生日、"
        "经历等）。如果没有新信息则只回复NONE。\n"
        "格式：[重要级:X] [日期] 类别: 内容\n"
        "重要级1-5，1为最不重要（如随口提到的小事），5为最重要（如生日、重大经历）。\n"
        "每行一条，不要多余解释。\n\n"
        f"用户: {user_msg}\n小甜: {ai_msg}"
    )
    try:
        client = openai.OpenAI(
            api_key=config["api_key"],
            base_url=config.get("api_base", "https://api.openai.com/v1"),
        )
        resp = client.chat.completions.create(
            model=config.get("model", "gpt-3.5-turbo"),
            messages=[{"role": "system", "content": "你是一个信息提取助手。"}, {"role": "user", "content": extract_prompt}],
            max_tokens=200,
            temperature=0.1,
        )
        result = resp.choices[0].message.content.strip()
        if result and result != "NONE":
            ts = datetime.now().strftime("%Y-%m-%d")
            lines_to_write = []
            for line in result.split("\n"):
                line = line.strip()
                if not line or line == "NONE":
                    continue
                if not MEMORY_PRIORITY_RE.match(line):
                    line = f"[重要级:3] {line}"
                if not line.startswith("[重要级:"):
                    pass
                date_m = re.search(r"\[(\d{4}-\d{2}-\d{2})\]", line)
                if not date_m:
                    line = line.replace("]", f"] [{ts}]", 1) if "]" in line else f"[{ts}] {line}"
                lines_to_write.append(line)
            if lines_to_write:
                with open(MEMORY_FILE, "a", encoding="utf-8") as f:
                    f.write("\n".join(lines_to_write) + "\n")
                sync_current_memory()
    except Exception:
        pass


def sync_current_memory():
    """Copy memories.txt to current_memory.txt for fast loading."""
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r", encoding="utf-8") as src:
            content = src.read()
        with open(CURRENT_MEMORY_FILE, "w", encoding="utf-8") as dst:
            dst.write(content)


# ─── Memory cleanup (Sleep feature) ────────────────────────────────────

def cleanup_memories(cleanup_rate=0.05):
    """Remove old, low-priority memories with given probability."""
    if not os.path.exists(MEMORY_FILE):
        return
    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()

    kept = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        pri_m = MEMORY_PRIORITY_RE.match(stripped)
        date_m = MEMORY_DATE_RE.search(stripped)
        priority = int(pri_m.group(1)) if pri_m else 3
        if date_m:
            try:
                mem_date = datetime.strptime(date_m.group(1), "%Y-%m-%d")
                age_days = (datetime.now() - mem_date).days
            except ValueError:
                age_days = 0
        else:
            age_days = 0

        if priority <= 2 and age_days > 7 and random.random() < cleanup_rate:
            continue  # drop this memory
        kept.append(line)

    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        f.writelines(kept)
    sync_current_memory()


# ─── Settings persistence ──────────────────────────────────────────────

SETTINGS_FILE = os.path.join(APP_DIR, "settings.ini")


def load_settings():
    defaults = {
        "heartbeat_min": "5",
        "heartbeat_max": "10",
        "heartbeat_enabled": "true",
        "sleep_start": "0",
        "sleep_end": "8",
        "cleanup_rate": "5",
        "reaction_min": "1",
        "reaction_max": "5",
        "page_size": "100",
    }
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    key, val = line.split("=", 1)
                    defaults[key.strip()] = val.strip()
    return defaults


def save_settings(settings):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        for k, v in settings.items():
            f.write(f"{k}={v}\n")


# ─── Settings Dialog ───────────────────────────────────────────────────

class SettingsDialog:
    def __init__(self, parent, settings, on_save):
        self.settings = settings
        self.on_save = on_save
        self.dlg = tk.Toplevel(parent)
        self.dlg.title("设置")
        self.dlg.geometry("350x520")
        self.dlg.transient(parent)
        self.dlg.grab_set()

        frame = ttk.Frame(self.dlg, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        row = 0
        def _add(label, widget):
            nonlocal row
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4)
            widget.grid(row=row, column=1, sticky="ew", padx=(10, 0), pady=4)
            row += 1

        self.var_min = tk.StringVar(value=settings.get("heartbeat_min", "5"))
        self.var_max = tk.StringVar(value=settings.get("heartbeat_max", "10"))
        self.var_enabled = tk.BooleanVar(value=settings.get("heartbeat_enabled", "true").lower() == "true")
        self.var_sleep_start = tk.StringVar(value=settings.get("sleep_start", "0"))
        self.var_sleep_end = tk.StringVar(value=settings.get("sleep_end", "8"))
        self.var_cleanup = tk.StringVar(value=settings.get("cleanup_rate", "5"))
        self.var_reaction_min = tk.StringVar(value=settings.get("reaction_min", "1"))
        self.var_reaction_max = tk.StringVar(value=settings.get("reaction_max", "5"))
        self.var_page_size = tk.StringVar(value=settings.get("page_size", "100"))

        _add("Heartbeat 最小间隔(分钟)", ttk.Entry(frame, textvariable=self.var_min, width=10))
        _add("Heartbeat 最大间隔(分钟)", ttk.Entry(frame, textvariable=self.var_max, width=10))
        _add("Heartbeat 开关", ttk.Checkbutton(frame, variable=self.var_enabled))
        _add("睡眠开始时间(小时)", ttk.Entry(frame, textvariable=self.var_sleep_start, width=10))
        _add("睡眠结束时间(小时)", ttk.Entry(frame, textvariable=self.var_sleep_end, width=10))
        _add("记忆清理率(%)", ttk.Entry(frame, textvariable=self.var_cleanup, width=10))
        _add("反应延迟 最小(秒)", ttk.Entry(frame, textvariable=self.var_reaction_min, width=10))
        _add("反应延迟 最大(秒)", ttk.Entry(frame, textvariable=self.var_reaction_max, width=10))
        _add("每次加载消息数", ttk.Entry(frame, textvariable=self.var_page_size, width=10))

        ttk.Button(frame, text="保存", command=self._save).grid(row=row, column=0, columnspan=2, pady=15)
        frame.columnconfigure(1, weight=1)

    def _save(self):
        try:
            self.settings["heartbeat_min"] = self.var_min.get()
            self.settings["heartbeat_max"] = self.var_max.get()
            self.settings["heartbeat_enabled"] = str(self.var_enabled.get()).lower()
            self.settings["sleep_start"] = self.var_sleep_start.get()
            self.settings["sleep_end"] = self.var_sleep_end.get()
            self.settings["cleanup_rate"] = self.var_cleanup.get()
            self.settings["reaction_min"] = self.var_reaction_min.get()
            self.settings["reaction_max"] = self.var_reaction_max.get()
            self.settings["page_size"] = self.var_page_size.get()
            save_settings(self.settings)
            self.on_save(self.settings)
        except Exception as e:
            messagebox.showerror("保存失败", str(e))
            return
        self.dlg.destroy()


class DateSearchDialog:
    """Dialog to search chat history by date."""
    def __init__(self, parent, on_search):
        self.on_search = on_search
        self.dlg = tk.Toplevel(parent)
        self.dlg.title("查找聊天记录")
        self.dlg.geometry("300x150")
        self.dlg.transient(parent)
        self.dlg.grab_set()

        frame = ttk.Frame(self.dlg, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="选择日期：").grid(row=0, column=0, sticky="w", pady=8)
        self.var_date = tk.StringVar()
        self.var_date.set(datetime.now().strftime("%Y-%m-%d"))
        date_entry = ttk.Entry(frame, textvariable=self.var_date, width=15)
        date_entry.grid(row=0, column=1, sticky="w", padx=(10, 0), pady=8)

        ttk.Button(frame, text="查找", command=self._search).grid(row=1, column=0, columnspan=2, pady=10)

    def _search(self):
        date_str = self.var_date.get().strip()
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
            messagebox.showwarning("格式错误", "请输入正确的日期格式，如 2026-07-28")
            return
        self.dlg.destroy()
        self.on_search(date_str)


# ─── Main App ──────────────────────────────────────────────────────────

class GirlfriendChatApp:
    def __init__(self, root):
        self.root = root
        self.root.title("小甜")
        self.root.geometry("500x650")
        self.root.minsize(400, 500)
        self.config = load_config()
        if not self.config or not self.config.get("api_key"):
            messagebox.showerror("错误", "请在 config.txt 中填写你的 API Key")
            self.root.destroy()
            return

        self.settings = load_settings()
        self.chat_history = load_chat_bubbles()
        self.client = openai.OpenAI(
            api_key=self.config["api_key"],
            base_url=self.config.get("api_base", "https://api.openai.com/v1"),
        )
        self.is_responding = False

        # Heartbeat state
        self.heartbeat_timer_id = None
        self.last_user_activity = datetime.now()

        # Sleep state
        self.sleep_mode = False
        self.sleep_checker_id = None
        self.goodnight_sent = False

        # Reaction timer state
        self.reaction_timer_id = None
        self.pending_user_msg = ""   # accumulated messages during reaction delay

        # Chat loading state
        self._last_date = None       # tracks date separators
        self._load_offset = 0        # how many messages loaded (for pagination)
        self._more_messages_btn = None  # "Load more" button widget

        self._build_ui()
        self._build_menu()
        self._load_existing_chat()
        self._schedule_heartbeat()
        self._start_sleep_checker()

    # ── UI ──────────────────────────────────────────────────────

    def _build_ui(self):
        self.chat_frame = ttk.Frame(self.root)
        self.chat_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.canvas = tk.Canvas(self.chat_frame, bg="#f5f5f5", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.chat_frame, orient="vertical", command=self.canvas.yview)
        self.inner_frame = ttk.Frame(self.canvas)

        self.inner_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )

        self.canvas.create_window((0, 0), window=self.inner_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        input_frame = ttk.Frame(self.root)
        input_frame.pack(fill=tk.X, padx=5, pady=5)

        self.input_box = tk.Text(input_frame, height=3, font=("Microsoft YaHei", 10), wrap=tk.WORD)
        self.input_box.pack(side="left", fill="both", expand=True)
        self.input_box.bind("<Return>", self._on_enter)

        send_btn = ttk.Button(input_frame, text="发送", command=self.send_message)
        send_btn.pack(side="right", padx=5)

        self.status_var = tk.StringVar(value="就绪")
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side="bottom", fill=tk.X)

    def _build_menu(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="菜单", menu=tools_menu)
        tools_menu.add_command(label="设置", command=self._open_settings)
        tools_menu.add_command(label="查找聊天记录", command=self._open_date_search)

    def _open_settings(self):
        SettingsDialog(self.root, self.settings, self._apply_settings)

    def _open_date_search(self):
        DateSearchDialog(self.root, self._search_by_date)

    def _search_by_date(self, date_str):
        """Clear chat and load from the given date."""
        for widget in self.inner_frame.winfo_children():
            widget.destroy()
        self._last_date = None
        self._load_offset = 0
        self._load_chat_page(start_date=date_str)
        self.status_var.set(f"已跳转到 {date_str}")
        self.root.after(3000, lambda: self.status_var.set("就绪"))

    def _apply_settings(self, new_settings):
        self.settings = new_settings
        # Re-schedule heartbeat with new params
        self._cancel_heartbeat()
        if not self.sleep_mode:
            self._schedule_heartbeat()

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_enter(self, event):
        if not event.state & 0x4:
            event.widget.see("end")
            self.send_message()
            return "break"

    def _load_existing_chat(self):
        self._load_chat_page()

    def _load_chat_page(self, start_date=None):
        """Load a page of chat bubbles with date separators."""
        self._last_date = None
        page_size = int(self.settings.get("page_size", 100))

        bubbles = load_chat_bubbles(limit=page_size, start_date=start_date)

        for b in bubbles:
            is_user = b["role"] == "user"
            self._add_bubble(
                b["content"], is_user=is_user, scroll=False,
                is_heartbeat=False, ts=b.get("ts"), date=b.get("date")
            )

        self._load_offset = len(bubbles)

        # Show/hide "load more" button
        self._update_load_more_button()

        # Scroll to bottom
        self.inner_frame.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def _update_load_more_button(self):
        """Show or hide the 'Load more' button based on pagination state."""
        # Check if there are more messages to load
        if not os.path.exists(CHAT_FILE):
            self._hide_load_more_button()
            return

        with open(CHAT_FILE, "r", encoding="utf-8") as f:
            total_lines = sum(1 for l in f if l.strip())

        if self._load_offset >= total_lines:
            self._hide_load_more_button()
            return

        self._show_load_more_button()

    def _show_load_more_button(self):
        if self._more_messages_btn:
            self._more_messages_btn.pack_forget()
        self._more_messages_btn = ttk.Button(
            self.inner_frame, text="加载更多历史记录",
            command=self._load_more_history
        )
        self._more_messages_btn.pack(pady=4, before=self.inner_frame.slaves()[0] if self.inner_frame.slaves() else None)

    def _hide_load_more_button(self):
        if self._more_messages_btn:
            self._more_messages_btn.pack_forget()
            self._more_messages_btn = None

    def _load_more_history(self):
        """Load the next page of older messages."""
        self._hide_load_more_button()

        page_size = int(self.settings.get("page_size", 100))
        # Get all bubbles, then find where we are and load older ones
        all_bubbles = load_chat_bubbles()
        if len(all_bubbles) <= self._load_offset:
            self._hide_load_more_button()
            return

        # Find the first bubble date of the current view to determine cutoff
        start_idx = max(0, len(all_bubbles) - self._load_offset)
        older_bubbles = all_bubbles[:start_idx]

        # Clear and reload with larger limit
        for widget in self.inner_frame.winfo_children():
            widget.destroy()

        self._load_offset = len(all_bubbles)
        self._last_date = None

        for b in older_bubbles:
            is_user = b["role"] == "user"
            self._add_bubble(
                b["content"], is_user=is_user, scroll=False,
                is_heartbeat=False, ts=b.get("ts"), date=b.get("date")
            )
        for b in all_bubbles[self._load_offset - len(older_bubbles):]:
            is_user = b["role"] == "user"
            self._add_bubble(
                b["content"], is_user=is_user, scroll=False,
                is_heartbeat=False, ts=b.get("ts"), date=b.get("date")
            )
        self._load_offset = len(all_bubbles)

        self._update_load_more_button()
        self.inner_frame.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def _add_bubble(self, text, is_user, scroll=True, is_heartbeat=False, ts=None, date=None):
        # Add date separator if date changed
        if date and date != self._last_date:
            self._add_date_separator(date)
            self._last_date = date

        frame = tk.Frame(self.inner_frame, bg="#f5f5f5")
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
            self.inner_frame.update_idletasks()
            self.canvas.yview_moveto(1.0)

    def _add_date_separator(self, date_str):
        """Add a centered date separator like '—— 2026年7月28日 ——'."""
        # Format date nicely
        parts = date_str.split("-")
        formatted = f"{parts[0]}年{int(parts[1])}月{int(parts[2])}日"
        sep = tk.Label(
            self.inner_frame, text=f"—— {formatted} ——",
            bg="#f5f5f5", fg="#999", font=("Microsoft YaHei", 9)
        )
        sep.pack(fill=tk.X, pady=(8, 4))

    def _add_split_bubbles(self, msgs, is_user=False, is_multi=False):
        """Display split messages sequentially with small delays (500ms between)."""
        if not msgs:
            return
        for i, text in enumerate(msgs):
            delay_ms = i * 500
            self.root.after(delay_ms, self._add_bubble, text, is_user, True, False)
        # Scroll after last bubble
        self.root.after(len(msgs) * 500, lambda: (
            self.inner_frame.update_idletasks(),
            self.canvas.yview_moveto(1.0)
        ))

    # ── Messaging ───────────────────────────────────────────────

    def send_message(self):
        if self.is_responding:
            return
        user_msg = self.input_box.get("1.0", tk.END).strip()
        if not user_msg:
            return
        self.input_box.delete("1.0", tk.END)
        self.status_var.set("小甜正在输入...")

        self._add_bubble(user_msg, is_user=True)
        append_bubble("用户", user_msg)
        self.last_user_activity = datetime.now()
        self._cancel_heartbeat()

        # Accumulate message and (re)schedule reaction delay
        self.pending_user_msg += user_msg
        self._cancel_reaction()
        self._schedule_reaction()

    def _call_api(self, user_msg):
        memories = load_memories()
        system_full = SYSTEM_PROMPT
        if memories:
            system_full += f"\n\n你记住的关于用户的信息：\n{memories}"

        messages = [{"role": "system", "content": system_full}]
        # Merge consecutive assistant bubbles for API context
        recent = self.chat_history[-40:]
        merged = []
        for msg in recent:
            if msg["role"] == "assistant" and merged and merged[-1]["role"] == "assistant":
                merged[-1]["content"] += "\n" + msg["content"]
            else:
                merged.append(dict(msg))
        messages.extend(merged)
        messages.append({"role": "user", "content": user_msg})

        try:
            resp = self.client.chat.completions.create(
                model=self.config.get("model", "gpt-3.5-turbo"),
                messages=messages,
                temperature=0.8,
                max_tokens=500,
            )
            ai_msg = resp.choices[0].message.content.strip()
        except Exception as e:
            ai_msg = f"抱歉，出了点问题：{str(e)}"

        self.root.after(0, self._handle_response, user_msg, ai_msg)

    def _handle_response(self, user_msg, ai_msg):
        self.chat_history.append({"role": "user", "content": user_msg})
        self.chat_history.append({"role": "assistant", "content": ai_msg})

        # Split long responses into short sequential messages
        split_msgs = split_message(ai_msg)
        is_multi = len(split_msgs) > 1

        self._add_split_bubbles(split_msgs, is_user=False, is_multi=is_multi)

        # Save each split bubble individually
        for part in split_msgs:
            append_bubble("小甜", part, is_split=is_multi)

        self.is_responding = False
        self.status_var.set("就绪")
        self.last_user_activity = datetime.now()

        threading.Thread(target=extract_memory, args=(user_msg, ai_msg, self.config), daemon=True).start()

        if not self.sleep_mode:
            self._schedule_heartbeat()

    # ── Reaction timer ────────────────────────────────────────────

    def _cancel_reaction(self):
        if self.reaction_timer_id is not None:
            self.root.after_cancel(self.reaction_timer_id)
            self.reaction_timer_id = None

    def _schedule_reaction(self):
        try:
            min_s = int(self.settings.get("reaction_min", 1))
            max_s = int(self.settings.get("reaction_max", 5))
        except ValueError:
            min_s, max_s = 1, 5
        delay_ms = int(random.uniform(min_s, max_s) * 1000)
        self.reaction_timer_id = self.root.after(delay_ms, self._fire_reaction)

    def _fire_reaction(self):
        self.reaction_timer_id = None
        msg = self.pending_user_msg.strip()
        self.pending_user_msg = ""
        if not msg:
            return
        self.is_responding = True
        threading.Thread(target=self._call_api, args=(msg,), daemon=True).start()

    # ── Heartbeat ───────────────────────────────────────────────

    def _cancel_heartbeat(self):
        if self.heartbeat_timer_id is not None:
            self.root.after_cancel(self.heartbeat_timer_id)
            self.heartbeat_timer_id = None

    def _schedule_heartbeat(self):
        enabled = self.settings.get("heartbeat_enabled", "true").lower() == "true"
        if not enabled or self.sleep_mode:
            return
        try:
            min_min = int(self.settings.get("heartbeat_min", 5))
            max_min = int(self.settings.get("heartbeat_max", 10))
        except ValueError:
            min_min, max_min = 5, 10
        delay_seconds = random.uniform(min_min, max_min) * 60
        delay_ms = int(delay_seconds * 1000)
        self.heartbeat_timer_id = self.root.after(delay_ms, self._fire_heartbeat)

    def _fire_heartbeat(self):
        self.heartbeat_timer_id = None
        now = datetime.now()
        # If user was active in last 2 minutes, reschedule
        if (now - self.last_user_activity).total_seconds() < 120:
            self._schedule_heartbeat()
            return
        if self.is_responding or self.sleep_mode:
            self._schedule_heartbeat()
            return

        # Hybrid: 70% preset, 30% LLM-generated
        if random.random() < 0.7:
            topic = random.choice(HEARTBEAT_TOPICS)
            self._process_heartbeat_topic(topic)
        else:
            threading.Thread(target=self._generate_heartbeat_topic, daemon=True).start()

    def _process_heartbeat_topic(self, topic):
        self.chat_history.append({"role": "assistant", "content": topic})
        append_bubble("小甜", topic, is_split=False)
        self.root.after(0, self._add_bubble, topic, False, True, True)
        self.status_var.set("小甜主动发起了话题")
        self.root.after(3000, lambda: self.status_var.set("就绪"))
        self._schedule_heartbeat()

    def _generate_heartbeat_topic(self):
        memories = load_memories()
        prompt = (
            "你是小甜，现在用户很久没跟你说话了。请基于你记住的关于用户的信息，"
            "想一个自然、有趣的话题来主动开启对话。回复只有一句话，20字以内。\n\n"
            f"你记住的信息：\n{memories}"
        )
        try:
            client = openai.OpenAI(
                api_key=self.config["api_key"],
                base_url=self.config.get("api_base", "https://api.openai.com/v1"),
            )
            resp = client.chat.completions.create(
                model=self.config.get("model", "gpt-3.5-turbo"),
                messages=[{"role": "system", "content": "你是小甜，一个活泼可爱的女朋友。"}, {"role": "user", "content": prompt}],
                max_tokens=80,
                temperature=0.9,
            )
            topic = resp.choices[0].message.content.strip()
            if topic:
                self.root.after(0, self._process_heartbeat_topic, topic)
            else:
                self.root.after(0, self._process_heartbeat_topic, random.choice(HEARTBEAT_TOPICS))
        except Exception:
            fallback = random.choice(HEARTBEAT_TOPICS)
            self.root.after(0, self._process_heartbeat_topic, fallback)

    # ── Sleep ───────────────────────────────────────────────────

    def _start_sleep_checker(self):
        self._check_sleep_mode()

    def _check_sleep_mode(self):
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

        self.sleep_checker_id = self.root.after(60000, self._check_sleep_mode)  # check every minute

    def _is_in_sleep_range(self, hour, start, end):
        if start < end:
            return start <= hour < end
        elif start > end:  # wraps around midnight, e.g. 23-7
            return hour >= start or hour < end
        else:
            return False

    def _enter_sleep(self):
        self.sleep_mode = True
        self._cancel_heartbeat()

        goodnight = "我睡啦，晚安～明天再找你聊天哦，早点休息！"
        self.chat_history.append({"role": "assistant", "content": goodnight})
        append_bubble("小甜", goodnight, is_split=False)
        self.root.after(0, self._add_bubble, goodnight, False, True, False)

        cleanup_rate = int(self.settings.get("cleanup_rate", 5)) / 100.0
        threading.Thread(target=cleanup_memories, args=(cleanup_rate,), daemon=True).start()

        self.root.after(2000, lambda: self.root.iconify())
        self.status_var.set("小甜去睡觉了 💤")

    def _exit_sleep(self):
        self.sleep_mode = False
        self.root.deiconify()
        self.root.lift()
        self.status_var.set("小甜醒来了！早上好～")
        morning = "早上好呀！睡得好吗？新的一天开始啦～"
        self.chat_history.append({"role": "assistant", "content": morning})
        append_bubble("小甜", morning, is_split=False)
        self.root.after(0, self._add_bubble, morning, False, True, False)
        self._schedule_heartbeat()


def main():
    root = tk.Tk()
    GirlfriendChatApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
