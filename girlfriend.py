import tkinter as tk
from tkinter import ttk, messagebox
import openai
import os
import sys
import threading
from datetime import datetime

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(APP_DIR, "config.txt")
CHAT_FILE = os.path.join(APP_DIR, "chat_history.txt")
MEMORY_FILE = os.path.join(APP_DIR, "memories.txt")
CURRENT_MEMORY_FILE = os.path.join(APP_DIR, "current_memory.txt")

SYSTEM_PROMPT = (
    "你是我的女朋友，你叫\"小甜\"。用中文和我聊天，语气要温柔、体贴、偶尔撒娇。"
    "关心我的生活和情绪，会主动问候我，偶尔表达爱意。"
    "不要用太正式或机械的语气，要像真实的女朋友一样自然。"
    "回复不要太长，一般2-5句话。"
)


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


def load_chat_history():
    history = []
    if os.path.exists(CHAT_FILE):
        with open(CHAT_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                if "] 用户:" in line:
                    content = line.split("] 用户:", 1)[1].strip()
                    history.append({"role": "user", "content": content})
                elif "] 小甜:" in line or "] 女友:" in line:
                    sep = "] 小甜:" if "] 小甜:" in line else "] 女友:"
                    content = line.split(sep, 1)[1].strip()
                    history.append({"role": "assistant", "content": content})
    return history


def append_chat_history(user_msg, ai_msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(CHAT_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] 用户: {user_msg}\n")
        f.write(f"[{ts}] 小甜: {ai_msg}\n\n")


def extract_memory(user_msg, ai_msg, config):
    if not user_msg or not ai_msg:
        return
    extract_prompt = (
        "请从以下对话中提取关于用户的个人信息（名字、喜好、习惯、性格、生日、"
        "经历等）。如果没有新信息则只回复NONE。\n"
        "格式：[日期] 类别: 内容\n"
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
            with open(MEMORY_FILE, "a", encoding="utf-8") as f:
                for line in result.split("\n"):
                    line = line.strip()
                    if line and line != "NONE":
                        if not line.startswith("["):
                            line = f"[{ts}] {line}"
                        f.write(line + "\n")
            with open(CURRENT_MEMORY_FILE, "a", encoding="utf-8") as f:
                for line in result.split("\n"):
                    line = line.strip()
                    if line and line != "NONE":
                        if not line.startswith("["):
                            line = f"[{ts}] {line}"
                        f.write(line + "\n")
    except Exception:
        pass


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

        self.chat_history = load_chat_history()
        self.client = openai.OpenAI(
            api_key=self.config["api_key"],
            base_url=self.config.get("api_base", "https://api.openai.com/v1"),
        )
        self.is_responding = False

        self._build_ui()
        self._load_existing_chat()

    def _build_ui(self):
        # Chat display area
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

        # Mouse wheel scroll
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # Input area
        input_frame = ttk.Frame(self.root)
        input_frame.pack(fill=tk.X, padx=5, pady=5)

        self.input_box = tk.Text(input_frame, height=3, font=("Microsoft YaHei", 10), wrap=tk.WORD)
        self.input_box.pack(side="left", fill="both", expand=True)
        self.input_box.bind("<Return>", self._on_enter)

        send_btn = ttk.Button(input_frame, text="发送", command=self.send_message)
        send_btn.pack(side="right", padx=5)

        # Status bar
        self.status_var = tk.StringVar(value="就绪")
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side="bottom", fill=tk.X)

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_enter(self, event):
        if not event.state & 0x4:  # Shift+Enter for newline
            event.widget.see("end")
            self.send_message()
            return "break"

    def _load_existing_chat(self):
        for msg in self.chat_history:
            self._add_bubble(msg["content"], msg["role"] == "user", False)

    def _add_bubble(self, text, is_user, scroll=True):
        frame = tk.Frame(self.inner_frame, bg="#f5f5f5")
        frame.pack(fill=tk.X, pady=2, padx=5)

        align = "right" if is_user else "left"
        label = tk.Label(
            frame,
            text=text,
            bg="#dcf8c6" if is_user else "#ffffff",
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

    def send_message(self):
        if self.is_responding:
            return
        user_msg = self.input_box.get("1.0", tk.END).strip()
        if not user_msg:
            return
        self.input_box.delete("1.0", tk.END)
        self.is_responding = True
        self.status_var.set("小甜正在输入...")

        self._add_bubble(user_msg, is_user=True)

        threading.Thread(target=self._call_api, args=(user_msg,), daemon=True).start()

    def _call_api(self, user_msg):
        memories = load_memories()
        system_full = SYSTEM_PROMPT
        if memories:
            system_full += f"\n\n你记住的关于用户的信息：\n{memories}"

        messages = [{"role": "system", "content": system_full}]
        recent = self.chat_history[-20:]
        messages.extend(recent)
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

        self._add_bubble(ai_msg, is_user=False)
        append_chat_history(user_msg, ai_msg)
        self.is_responding = False
        self.status_var.set("就绪")

        threading.Thread(target=extract_memory, args=(user_msg, ai_msg, self.config), daemon=True).start()


def main():
    root = tk.Tk()
    GirlfriendChatApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
