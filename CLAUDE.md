# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**AI 女友聊天助手** — a tkinter-based desktop chat application that simulates a girlfriend ("小甜") powered by LLM APIs. It features paginated chat history with date separators, automatic memory extraction, proactive heartbeat conversations, sleep mode, reaction delay for multi-message bursts, and AI response splitting into short sequential messages. Supports any OpenAI-compatible API (OpenAI, DeepSeek, SiliconFlow, DashScope, etc.).

## Setup & Dependencies

```bash
pip install openai
```

Only the `openai` package is required. No other dependencies.

## Common Commands

| Task | Command |
|------|---------|
| Run from source | `python girlfriend.py` |
| Run via launcher (uses conda env) | `run.bat` |
| Install dependencies & setup venv | `install.bat` |
| Build exe | `python build.py` (requires PyInstaller) |
| Package with PyInstaller directly | `pyinstaller AI_Girlfriend.spec` |

The built exe outputs to `dist/AI_Girlfriend.exe`.

## Configuration

| File | Purpose |
|------|---------|
| `config.txt` | API credentials (`api_key`, `api_base`, `model`). Must exist before running. |
| `settings.ini` | Runtime settings (heartbeat, sleep, cleanup, reaction delay, page size). Auto-created, editable via UI settings dialog. |

Example `config.txt`:
```
api_key=YOUR_KEY
api_base=https://dashscope.aliyuncs.com/compatible-mode/v1
model=qwen3.6-flash
```

## Architecture

### Single-file structure

The entire application lives in **`girlfriend.py`** (~800 lines). Key components:

- **Constants**: File paths (`CONFIG_FILE`, `CHAT_FILE`, `MEMORY_FILE`, `CURRENT_MEMORY_FILE`), `SYSTEM_PROMPT`, `HEARTBEAT_TOPICS` (preset topic pool), `MAX_SPLIT_MSGS` (5), `MAX_SPLIT_LEN` (20), `BUBBLE_TAG` ("@split").
- **Config/Memory I/O**: `load_config()`, `load_memories()`, `load_chat_bubbles()`, `append_bubble()` — all use plain text files, no database.
- **Chat history format**: Each message bubble is one line: `[YYYY-MM-DD HH:MM] 角色[@split]: 内容`. Empty user messages are NOT written (fixes heartbeat bug). Old paired format is auto-converted on first load.
- **Pagination**: `load_chat_bubbles(limit, start_date)` loads recent N messages (default 100) or messages from a specific date. "Load more" button loads older messages.
- **Date separators**: `_add_date_separator()` inserts centered date headers between different dates in the chat UI.
- **Message splitting**: `split_message()` splits long text into ≤20-char chunks (max 5), respecting punctuation boundaries. `_convert_old_format()` migrates v0.1 paired format to v2 bubble format.
- **Memory extraction**: `extract_memory()` makes a separate LLM call after each exchange to extract user facts (preferences, habits, personal info) into `memories.txt` with priority levels `[重要级:1-5]`. Runs in a background thread.
- **Memory cleanup**: `cleanup_memories()` removes old low-priority memories during sleep mode. Probabilistic based on `cleanup_rate` setting.
- **Settings persistence**: `load_settings()` / `save_settings()` read/write `settings.ini`. `SettingsDialog` class provides a tkinter modal dialog for user configuration.
- **`DateSearchDialog`**: Modal dialog for searching chat history by date (YYYY-MM-DD format).
- **`GirlfriendChatApp`**: The main tkinter class. Manages the UI, OpenAI client, chat flow, reaction timer, heartbeat scheduler, sleep mode, and pagination.

### Chat flow (v0.3)

1. User types message → displayed immediately via `_add_bubble()`, saved via `append_bubble("用户", msg)`, accumulated in `pending_user_msg`.
2. **Reaction timer** starts (random 1-5s). If user sends another message before it fires, the timer resets and the new message is appended.
3. When the timer fires, all accumulated messages are combined and sent to `_call_api()` in a **background thread** — builds context from last 40 individual bubbles (merged consecutive assistant bubbles) + loaded memories + system prompt, calls the LLM.
4. Response is split by `split_message()` into short sequential bubbles (500ms gaps) via `_add_split_bubbles()`. Each bubble is saved individually via `append_bubble("小甜", part, is_split=True)`.
5. After all bubbles are displayed, `extract_memory()` is spawned in another **background thread** to analyze the exchange and append new facts to memory files.

### Chat History Format

Each line in `chat_history.txt` is one bubble:
```
[2026-07-28 14:30] 用户: 你好啊

[2026-07-28 14:30] 小甜: 你好！
[2026-07-28 14:30] 小甜 @split: 今天过得怎么样？

[2026-07-28 15:00] 小甜: 今天吃了什么好吃的呀？
```

- `@split` tag marks split AI messages (part of a multi-bubble response)
- Empty user messages are NOT written (heartbeats, sleep greetings are assistant-only)
- Lines separated by blank lines for readability
- Old v0.1 paired format is auto-converted on first load via `_convert_old_format()`

### Pagination

- `page_size` (default 100) controls how many messages load initially
- `_load_chat_page()` loads the most recent N bubbles
- `_load_more_history()` clears the view and loads all messages up to the current offset
- "加载更多历史记录" button appears at the top when older messages exist
- Date search loads all messages from the specified date onward

### Reaction Delay (反应延迟)

When the user sends a message, a random timer (configurable `reaction_min`/`reaction_max`, default 1-5s) starts instead of immediately calling the API:

- If the user sends another message before the timer fires, the timer resets and the new message is appended to `pending_user_msg`.
- When the timer fires, all accumulated messages are combined and sent as one API request.
- This prevents the AI from "interrupting" when the user sends multiple short messages in quick succession.
- State: `reaction_timer_id` (timer handle), `pending_user_msg` (buffer).

### Message Splitting (短句模式)

AI responses are automatically split into short sequential messages via `split_message()`:

- Max 20 characters per message, max 5 messages total.
- Splits at natural punctuation boundaries (。！？；…), falls back to commas.
- Messages are displayed with 500ms gaps via `_add_split_bubbles()` using `root.after()`, simulating a real person typing.
- Very short responses (≤20 chars) are not split.

### Heartbeat (心跳话题)

When the user is inactive for a configurable interval (default 5-10 min), the AI proactively starts a conversation:

- **70% preset**: randomly picks from `HEARTBEAT_TOPICS` (hardcoded list of ~20 questions).
- **30% LLM-generated**: calls the LLM with current memories to generate a personalized topic.
- Timer resets on every user message. Configurable via settings dialog or `settings.ini`.
- Heartbeat messages display with a yellow background and 💛 icon.

### Sleep Mode (睡眠模式)

A background checker runs every 60 seconds to detect sleep hours (default 0:00-8:00):

- **Entering sleep**: sends "goodnight" message, triggers memory cleanup (low-priority memories >7 days old), minimizes window after 2s.
- **Exiting sleep**: restores window, sends "good morning" greeting, resumes heartbeat.
- Sleep range supports wrap-around midnight (e.g., 23-7).
- During sleep: heartbeat paused, user messages still handled (but sleep check continues).

### Memory system

- **`memories.txt`**: main long-term memory store. Each line: `[重要级:X] [YYYY-MM-DD] 类别: 内容`.
- **`current_memory.txt`**: mirror of `memories.txt` for fast loading (synced via `sync_current_memory()` after every write).
- **Priority levels**: 1 (least important, e.g., casual mentions) to 5 (most important, e.g., birthday, major events). Assigned by LLM during extraction. Un-tagged memories default to 3.
- **Context loading**: `load_memories()` reads both `current_memory.txt` and `memories.txt`, concatenated.

### Key files

| File | Purpose |
|------|---------|
| `girlfriend.py` | Main application source (~800 lines) |
| `config.txt` | API credentials (must be created before first run) |
| `settings.ini` | Runtime settings (heartbeat, sleep, cleanup, reaction delay, page size) |
| `chat_history.txt` | Persistent chat log (auto-generated, bubble-per-line format) |
| `memories.txt` | Extracted user memories with priority levels (auto-generated) |
| `current_memory.txt` | Mirrored active memories for context loading (auto-generated) |
| `build.py` | PyInstaller build wrapper with heavy conda package exclusions |
| `AI_Girlfriend.spec` | PyInstaller spec file |
| `run.bat` | Launcher using conda env (`D:\ProgramData\Anaconda\envs\galgame\python.exe`) |
| `install.bat` | Setup script: finds/creates conda env or uses system Python, creates venv, installs deps |

### UI details

- tkinter with Canvas + Frame for scrollable chat area (not a simple Text widget)
- Message bubbles: green (`#dcf8c6`) for user, white (`#ffffff`) for AI, yellow (`#fff8e1`) for heartbeat
- Date separators: centered, gray text like "—— 2026年7月28日 ——"
- Mouse wheel scrolling supported
- Enter to send, Shift+Enter for newline
- Status bar at bottom shows "小甜正在输入..." during API calls (including reaction delay wait)
- Menu bar with "菜单" → "设置" / "查找聊天记录"
- Window: 500x650, resizable down to 400x500
