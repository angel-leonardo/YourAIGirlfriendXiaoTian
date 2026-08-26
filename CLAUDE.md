# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**AI 女友聊天助手** ("小甜") — a PyQt5 desktop chat app (v0.7) that simulates a girlfriend powered by LLM APIs. Features: paginated chat history with date separators, automatic memory extraction, short-term memory with forgetting, news knowledge base for current events, async reply with quote mechanism, reaction delay, message splitting, customizable chat background (solid color/image/AI-generated), proactive heartbeat conversations, sleep mode with memory cleanup, image sending/receiving (vision + AI generation), and daily content sharing (B站/知乎 links + AI images). Supports any OpenAI-compatible API with DashScope-specific features (联网搜索, 视觉识别, 图片生成).

## Python Environment

**Conda env: `llm`**
- Path: `D:\ProgramData\Anaconda\envs\llm\python.exe`
- Python 3.13, key packages: `openai`, `Pillow`, `PyQt5`
- Use this env for running, testing, and installing dependencies:
  ```bash
  D:\ProgramData\Anaconda\envs\llm\python.exe main.py
  D:\ProgramData\Anaconda\envs\llm\python.exe -m pip install <package>
  ```

## Common Commands

| Task | Command |
|------|---------|
| Run from source | `D:\ProgramData\Anaconda\envs\llm\python.exe main.py` |
| Run via launcher | `run.bat` (uses conda `llm` env) |
| Install deps & setup | `install.bat` (auto-detects conda/system Python, creates venv) |
| Build exe | `pyinstaller Tian.exe.spec` → outputs `dist/Tian.exe` |

**No tests, linting, or type checking configured.** This is a single-developer GUI app.

## Configuration

| File | Format | Purpose |
|------|--------|---------|
| `data/config.txt` | `key=value` (no section headers) | API credentials + model names. **Must exist before running.** |
| `data/settings.ini` | `key=value` | Runtime settings (heartbeat, sleep, reaction delay, page size, daily share, window size, background). Auto-created with defaults. |

**config.txt example (in `data/`):**
```
api_key=YOUR_KEY
api_base=https://dashscope.aliyuncs.com/compatible-mode/v1
model=qwen3.6-flash
vision_model=qwen-vl-plus
image_gen_model=wanx2.1-t2i-turbo
```

## Architecture

### Project structure

```
├── main.py                 # Entry point + GirlfriendChatApp (QMainWindow orchestrator)
├── config.py               # Constants, paths (all data under data/), SYSTEM_PROMPT, HEARTBEAT_TOPICS
├── models.py               # ModelManager — chat / vision / image gen
├── memory.py               # Memory system + MemoryManager (forgetting & consolidation)
├── chat_history.py         # Chat I/O — text/image/link/quote bubbles, pagination
├── message_splitter.py     # split_message() — split long AI replies
├── heartbeat.py            # HeartbeatManager — script sharing + topic generation
├── sleep_mode.py           # SleepManager — sleep detection + memory cleanup
├── web_search.py           # DashScope enable_search wrapper
├── news_knowledge.py       # News knowledge base + opinion generation
├── image_handler.py        # ImageHandler — save/analyze/generate images
├── script_manager.py       # 7-day script system (generate/cache/share)
├── profile_manager.py      # Xiao Tian preference profile (binary storage)
├── settings.py             # load_settings() / save_settings() (business logic only)
├── girlfriend.py           # Compat shim → redirects to main.py
│
├── ui_qt/                  # PyQt5 frontend
│   ├── chat_area.py        # ChatArea — bubbles + BackgroundWidget (paintEvent bg)
│   ├── input_area.py       # InputArea — text + attach + send
│   ├── settings_dialog.py  # SettingsDialog (PyQt5)
│   ├── dialogs.py          # DateSearchDialog
│   ├── background_dialog.py # Background settings (color/image/AI gen)
│   └── tk_compat.py        # TkCompat — tkinter API adapter for sleep_mode.py
│
├── data/                   # ALL runtime data (auto-created, backward-compat migrated)
│   ├── config.txt          # API credentials + model config
│   ├── settings.ini        # Runtime settings
│   ├── chat_history.txt    # Persistent chat log
│   ├── memories.txt        # Long-term memory
│   ├── current_memory.txt  # Memory mirror for fast loading
│   ├── short_term_memory.txt # Recent conversation (short-term, 5k limit)
│   ├── news_knowledge.txt  # Cached news + Xiao Tian's opinions
│   ├── memory_meta.json    # Timestamps (last_open/exit/forget)
│   ├── script_7day.json    # 7-day script cache
│   ├── xiaotian_profile.dat # Preference profile (binary/pickle)
│   ├── images/             # User + AI generated images
│   └── backgrounds/        # AI-generated backgrounds
│
├── legacy/                 # Deprecated code (not used)
│   └── ui/                 # Old tkinter UI components
│
├── pyqt_libs/              # Local PyQt5 install (optional fallback)
├── run.bat                 # Launch via conda llm env
├── install.bat             # Auto-detect Python + setup
└── Tian.exe.spec           # PyInstaller spec (entry: main.py)
```

### Two-layer design: business logic ↔ PyQt5 frontend

```
Business logic (UI-agnostic)         PyQt5 frontend
─────────────────────────────        ──────────────────
main.py          ← orchestrator →    ui_qt/
config.py                            ui_qt/chat_area.py      (bubbles + background)
models.py                            ui_qt/input_area.py     (text + attach + send)
memory.py                            ui_qt/settings_dialog.py
chat_history.py                      ui_qt/dialogs.py        (date search)
message_splitter.py                  ui_qt/background_dialog.py (color/image/AI gen)
heartbeat.py                         ui_qt/tk_compat.py      (adapter, see below)
sleep_mode.py     ← needs TkCompat →
web_search.py
news_knowledge.py
image_handler.py
script_manager.py
profile_manager.py
```

### Critical: data/ directory

**All runtime data lives in `data/`**, not the project root. `config.py` defines all paths relative to `DATA_DIR = APP_DIR/data/`. A backward-compat migration in `config.py` automatically moves old root-level files into `data/` on first run after upgrade.

When adding new runtime files (caches, metadata, user content), always place them under `data/` — add the path constant to `config.py` and update `_migrate_old_files()` if users might have the file at root from an older version.

### Critical: Cross-thread UI rule

**All background threads MUST use `self._post(func, *args)` or `self._post_delayed(ms, func, *args)` to call any UI method.** These use Qt `pyqtSignal` internally (`_SignalRelay`). Never call UI methods directly from threads — it will crash or silently fail.

```python
# ✓ Correct — from background thread
self._post(self.chat_area.add_text_bubble, "hello", False)
self._post_delayed(500, self._set_status, "done")

# ✗ Wrong — from background thread
self.chat_area.add_text_bubble("hello", False)  # CRASH
```

### Critical: TkCompat adapter pattern

`sleep_mode.py` was written for tkinter and uses `self.root.after()`, `self.root.iconify()`, etc. Since v0.7 uses PyQt5, `ui_qt/tk_compat.py` provides a `TkCompat` wrapper that translates tkinter API calls into Qt equivalents (`QTimer`, `showMinimized()`, etc.).

**If you modify `sleep_mode.py`**, keep its API tkinter-compatible (after/after_cancel/iconify/deiconify/lift). The `TkCompat` adapter handles the translation.

### Critical: Legacy code warnings

- **`settings.py`** contains `load_settings()`/`save_settings()` (used everywhere) BUT ALSO an orphaned tkinter `SettingsDialog` class. **The active settings dialog is `ui_qt/settings_dialog.py`** (PyQt5). Don't confuse them.
- **`legacy/ui/`** — old tkinter UI code. **Not used.** The active UI is in `ui_qt/`.
- **`girlfriend.py`** — compat shim that redirects to `main.py`.
- **All runtime data files** are in `data/`, not at the project root. Never create new runtime files at root — use `DATA_DIR` from `config.py`.

### Chat flow

1. User sends text/image → displayed immediately, accumulated in `pending_user_msgs` / `pending_images`. User can send more while AI is responding (async mode).
2. **Reaction timer** starts (random 1-5s). Resets on new messages.
3. Timer fires → background thread: if images present, `ImageHandler.analyze_image()` via `ModelManager.vision_analyze()`, then image descriptions injected into chat context.
4. **Short-term memory** loaded and injected into system prompt.
5. **News knowledge base** checks if user is discussing news → searches cache or web → injects context.
6. AI response split by `split_message()` into short sequential bubbles (500ms display gaps).
7. **Quote reply**: 60% probability (configurable) to show quote bubble referencing user's message.
8. Background thread: `extract_memory()` analyzes exchange → appends to long-term memory files.
9. Exchange appended to `short_term_memory.txt` (triggers forgetting if over 5k chars).
10. If interrupted during step 3-6, original reply may be discarded (60% probability) or kept with quote.

### Chat History Format

Each bubble is one line in `chat_history.txt`, separated by blank lines:
```
[2026-08-17 14:30] 用户: 看看这张图
[2026-08-17 14:30] 用户 @image: images/20260817_143000.png
[2026-08-17 14:30] 小甜: 好可爱的小猫！
[2026-08-17 14:31] 小甜 @image: images/20260817_143100.jpg
[2026-08-17 14:31] 小甜 @split: 给你画了一只小猫！
[2026-08-17 14:32] 小甜 @link: https://www.bilibili.com/video/BV123 | 这个视频超好笑
[2026-08-17 14:33] 小甜 @quote 用户>你好|你好呀～
```

Tags: `@split` (split message part), `@image` (image, content=relative path), `@link` (url | description), `@quote` (quoted_role>quoted_text|reply_text). Old v0.1 paired format auto-converted on first load.

### ModelManager (`models.py`)

Unified API client managing three model types via OpenAI-compatible protocol:
- `chat()` — normal chat completion
- `chat_with_search()` — chat with DashScope `enable_search` for web news
- `vision_analyze()` — image recognition via `qwen-vl-plus` (base64 data URI)
- `generate_image()` — image generation via DashScope async task API (submit → poll → download to `images/`)

### Heartbeat system (`heartbeat.py`)

Three-tier topic generation with configurable ratios:
- **30% preset**: from `HEARTBEAT_TOPICS` list in config.py
- **35% news**: `chat_with_search()` searches real-time trending topics + user memories
- **35% personalized**: LLM generates topic from user memories

**Daily content sharing**: 1-2 times/day, shares B站视频/知乎问题 (via `web_search.py`) or AI-generated images (via `image_handler.py`).

### Memory system

**Long-term** (`memories.txt` + `current_memory.txt`):
- Format: `[重要级:X] [YYYY-MM-DD] 类别: 内容`
- Priority 1-5 (1=trivial, 5=critical). Untagged → 3.
- `current_memory.txt` is a mirror for fast loading, synced after every write.
- `cleanup_memories()` runs during sleep: probabilistically deletes priority ≤2, age >7 days.

**Short-term** (`short_term_memory.txt`):
- Records recent user+AI messages with timestamps.
- Max 5000 chars; when exceeded, forgets oldest 20% by time weight.
- Injected into system prompt for conversation continuity.

**News knowledge base** (`news_knowledge.txt`):
- Format: `=== topic ===\n[date] source\ncontent\n`
- Auto-detects news topics in user messages → searches cache first, then web → caches results.

### Key files

| File | Purpose |
|------|---------|
| `main.py` | Entry point + `GirlfriendChatApp` (QMainWindow) — orchestrator |
| `config.py` | Constants, all data paths (under `data/`), `SYSTEM_PROMPT`, `HEARTBEAT_TOPICS`, bubble tags |
| `models.py` | `ModelManager` — unified API client (chat/vision/image gen) |
| `memory.py` | Memory system: load/extract/cleanup + `MemoryManager` (forgetting & consolidation) |
| `chat_history.py` | Chat I/O — text/image/link/quote bubbles, pagination, format conversion |
| `message_splitter.py` | `split_message()` — split long AI replies into short sequential bubbles |
| `heartbeat.py` | `HeartbeatManager` — script sharing + preset/news/personalized topics + daily share |
| `sleep_mode.py` | `SleepManager` — sleep detection + memory cleanup (uses TkCompat adapter) |
| `web_search.py` | DashScope `enable_search` wrapper — trending topics + content discovery |
| `news_knowledge.py` | News knowledge base — detect/search/cache + **opinion generation** |
| `image_handler.py` | `ImageHandler` — save user images, vision analysis, image generation |
| `script_manager.py` | 7-day script system — generate/cache/share daily life events |
| `profile_manager.py` | Xiao Tian's preference profile — generate/binary store/inject into system prompt |
| `settings.py` | `load_settings()` / `save_settings()` only. **Ignore the tkinter `SettingsDialog` in this file.** |
| `ui_qt/chat_area.py` | `ChatArea` — QScrollArea + bubble rendering + `BackgroundWidget` (paintEvent background) |
| `ui_qt/input_area.py` | `InputArea` — QTextEdit + 📎 attach + send button |
| `ui_qt/settings_dialog.py` | **Active** `SettingsDialog` (PyQt5) — includes identity & script settings |
| `ui_qt/background_dialog.py` | Background settings — solid color / import image / AI generate (INS & iPhone beauty) |
| `ui_qt/dialogs.py` | `DateSearchDialog` — jump to chat history by date |
| `ui_qt/tk_compat.py` | `TkCompat` — tkinter API adapter so `sleep_mode.py` works in PyQt5 |
| `data/` | **All runtime data** — config, memories, chat history, images, scripts, profile |

### UI details

- PyQt5 with QScrollArea + custom `BackgroundWidget` for scrollable chat area
- Message bubbles: green (`#dcf8c6`) user, white (`#ffffff`) AI, yellow (`#fff8e1`) heartbeat
- Rounded corners (border-radius: 12px) via Qt StyleSheets
- Image bubbles: thumbnail (max 300px) with click-to-open in system viewer
- Date separators: "—— 2026年7月28日 ——"
- 📎 button for image attachment; Enter to send; Shift+Enter for newline
- Status bar: "小甜正在输入…" / "小甜正在画画…" / "正在生成背景图片…"
- Chat background: solid color / custom image / AI-generated (INS & iPhone beauty styles)
- Window: default 800x1100, min 500x600
