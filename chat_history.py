"""
chat_history.py - 聊天记录 I/O
支持文本、图片、链接三种 bubble 类型
"""
import os
import re
from datetime import datetime

from config import (
    APP_DIR, CHAT_FILE, IMAGES_DIR,
    BUBBLE_TAG, IMAGE_TAG, LINK_TAG, QUOTE_TAG,
)
from message_splitter import split_message


# ─── 写入 ────────────────────────────────────────────────────────────────────

def append_bubble(role, text, is_split=False):
    """写入一条文本 bubble"""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    tag = f" {BUBBLE_TAG}" if is_split else ""
    with open(CHAT_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {role}{tag}: {text}\n\n")


def append_image_bubble(role, image_path):
    """写入一条图片 bubble。image_path 为相对路径"""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(CHAT_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {role} {IMAGE_TAG}: {image_path}\n\n")


def append_link_bubble(role, url, description=""):
    """写入一条链接 bubble。格式：url | description"""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    content = f"{url} | {description}" if description else url
    with open(CHAT_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {role} {LINK_TAG}: {content}\n\n")


def append_quote_bubble(role, text, quoted_text, quoted_role, is_split=False):
    """写入一条引用 bubble。格式：@quote quoted_role>quoted_text|text"""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    tag = f" {BUBBLE_TAG}" if is_split else ""
    # 引用内容中的 | 需要转义
    quoted_text_escaped = quoted_text.replace("|", "\\|")
    with open(CHAT_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {role}{tag} {QUOTE_TAG} {quoted_role}>{quoted_text_escaped}|{text}\n\n")


# ─── 读取 ────────────────────────────────────────────────────────────────────

def load_chat_bubbles(limit=None, start_date=None):
    """从 chat_history.txt 加载 bubble 列表。

    Args:
        limit: 最多加载条数（None = 全部，用于分页）
        start_date: 只加载此日期之后（YYYY-MM-DD），或 None 表示最近

    Returns: list of dict:
        {
            "role": "user" / "assistant",
            "type": "text" / "image" / "link",
            "content": str (文本内容或图片路径或链接URL),
            "description": str (链接描述，仅 type=link),
            "ts": "YYYY-MM-DD HH:MM",
            "date": "YYYY-MM-DD",
        }
    """
    if not os.path.exists(CHAT_FILE):
        return []

    # 兼容旧格式转换
    _convert_old_format()

    # 读取所有非空行
    with open(CHAT_FILE, "r", encoding="utf-8") as f:
        lines = [l.rstrip("\n") for l in f if l.strip()]

    if start_date:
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

    # 分页：加载最近 limit 条
    if limit:
        lines = lines[-limit:]

    return [b for line in lines for b in [_parse_bubble_line(line)] if b]


def _parse_line_ts(line):
    """从 bubble 行中提取时间戳字符串"""
    m = re.match(r"^\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})\]", line)
    return m.group(1) if m else None


def _parse_bubble_line(line):
    """解析一行 bubble 数据。返回 dict 或 None"""
    # 尝试匹配图片 bubble: [ts] 角色 @image: path
    m_img = re.match(
        r"^\[(\d{4}-\d{2}-\d{2})\s+\d{2}:\d{2}\]\s+(\S+?)\s+" + re.escape(IMAGE_TAG) + r":\s*(.+)$",
        line,
    )
    if m_img:
        date, role, img_path = m_img.groups()
        role_mapped = _map_role(role)
        if role_mapped:
            return {
                "role": role_mapped,
                "type": "image",
                "content": img_path.strip(),
                "description": "",
                "ts": _parse_line_ts(line),
                "date": date,
            }

    # 尝试匹配引用 bubble: [ts] 角色 @quote quoted_role>quoted_text|text
    m_quote = re.match(
        r"^\[(\d{4}-\d{2}-\d{2})\s+\d{2}:\d{2}\]\s+(\S+?)(\s+" + re.escape(BUBBLE_TAG) + r")?\s+" + re.escape(QUOTE_TAG) + r"\s+(\S+?)>(.+?)\|(.+)$",
        line,
    )
    if m_quote:
        date, role, _, quoted_role, quoted_text, text = m_quote.groups()
        role_mapped = _map_role(role)
        if role_mapped:
            # 还原转义的 |
            quoted_text = quoted_text.replace("\\|", "|")
            return {
                "role": role_mapped,
                "type": "quote",
                "content": text,
                "description": quoted_text,
                "quoted_role": _map_role(quoted_role) or quoted_role,
                "ts": _parse_line_ts(line),
                "date": date,
            }

    # 尝试匹配链接 bubble: [ts] 角色 @link: url | description
    m_link = re.match(
        r"^\[(\d{4}-\d{2}-\d{2})\s+\d{2}:\d{2}\]\s+(\S+?)\s+" + re.escape(LINK_TAG) + r":\s*(.+)$",
        line,
    )
    if m_link:
        date, role, content = m_link.groups()
        role_mapped = _map_role(role)
        if role_mapped:
            # 解析 url | description
            parts = content.split(" | ", 1)
            url = parts[0].strip()
            desc = parts[1].strip() if len(parts) > 1 else ""
            return {
                "role": role_mapped,
                "type": "link",
                "content": url,
                "description": desc,
                "ts": _parse_line_ts(line),
                "date": date,
            }

    # 匹配文本 bubble: [ts] 角色: text 或 [ts] 角色 @split: text
    m_text = re.match(
        r"^\[(\d{4}-\d{2}-\d{2})\s+\d{2}:\d{2}\]\s+(\S+?)(\s+" + re.escape(BUBBLE_TAG) + r")?:\s*(.+)$",
        line,
    )
    if m_text:
        date, role, _, content = m_text.groups()
        role_mapped = _map_role(role)
        if role_mapped:
            return {
                "role": role_mapped,
                "type": "text",
                "content": content,
                "description": "",
                "ts": _parse_line_ts(line),
                "date": date,
            }

    return None


def _map_role(role):
    """将角色名映射为 user/assistant"""
    if role == "用户":
        return "user"
    elif role in ("小甜", "女友"):
        return "assistant"
    return None


# ─── 旧格式转换 ──────────────────────────────────────────────────────────────

def _convert_old_format():
    """一次性转换：旧配对格式 → v2 bubble 格式。
    同时处理 v0.3 → v0.4 的图片/链接兼容。"""
    if not os.path.exists(CHAT_FILE):
        return

    with open(CHAT_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    # 已有 @split 标签说明是 v2+ 格式
    if BUBBLE_TAG in content or IMAGE_TAG in content or LINK_TAG in content:
        return

    # 检查是否有空行分隔（v2 特征）
    if "\n\n" not in content:
        return

    # 检查是否像旧配对格式
    lines = [l for l in content.split("\n") if l.strip()]
    if len(lines) < 2:
        return

    is_old = False
    for i in range(len(lines) - 1):
        if "] 用户:" in lines[i] and "] 小甜:" in lines[i + 1]:
            is_old = True
            break
    if not is_old:
        return

    # 转换：将 AI 回复拆分为独立 bubble
    new_lines = []
    i = 0
    while i < len(lines):
        user_m = re.match(r"^\[([^\]]+)\]\s*用户:\s*(.+)$", lines[i])
        if user_m and i + 1 < len(lines):
            ai_m = re.match(r"^\[([^\]]+)\]\s*(小甜|女友):\s*(.+)$", lines[i + 1])
            if ai_m:
                ts_user = user_m.group(1)
                user_content = user_m.group(2).strip()
                ai_content = ai_m.group(3).strip()

                if user_content:
                    new_lines.append(f"[{ts_user}] 用户: {user_content}\n")

                parts = split_message(ai_content)
                ai_ts = ai_m.group(1)
                is_multi = len(parts) > 1
                for j, part in enumerate(parts):
                    tag = f" {BUBBLE_TAG}" if is_multi else ""
                    new_lines.append(f"[{ai_ts}] 小甜{tag}: {part}\n")
                new_lines.append("\n")
                i += 2
                continue
        new_lines.append(lines[i] + "\n")
        i += 1

    with open(CHAT_FILE, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
