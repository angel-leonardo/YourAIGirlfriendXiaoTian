"""
memory.py - 记忆系统
记忆的加载、提取、清理和同步 + v0.8 遗忘机制 & 记忆整理
"""
import os
import re
import json
import random
import threading
from datetime import datetime

from config import (
    MEMORY_FILE, CURRENT_MEMORY_FILE, SHORT_TERM_MEMORY_FILE,
    MEMORY_PRIORITY_RE, MEMORY_DATE_RE,
    SHORT_TERM_MEMORY_MAX, SHORT_TERM_MEMORY_FORGET_RATIO,
    MEMORY_META_FILE,
    FORGET_CHECK_DAYS, FORGET_BASE_PROB, FORGET_MAX_PROB, FORGET_HALF_LIFE_DAYS,
)


# ─── 基础记忆操作（保留原有接口）────────────────────────────────────────────────

def load_memories():
    """从 current_memory.txt 和 memories.txt 加载记忆文本"""
    memories = ""
    for fpath in [CURRENT_MEMORY_FILE, MEMORY_FILE]:
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content:
                    memories += content + "\n"
    return memories.strip()


def sync_current_memory():
    """将 memories.txt 同步到 current_memory.txt（用于快速加载）"""
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r", encoding="utf-8") as src:
            content = src.read()
        with open(CURRENT_MEMORY_FILE, "w", encoding="utf-8") as dst:
            dst.write(content)


def extract_memory(user_msg, ai_msg, model_manager):
    """从对话中提取用户信息并写入记忆文件。
    在后台线程中调用。"""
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
        result = model_manager.chat(
            messages=[
                {"role": "system", "content": "你是一个信息提取助手。"},
                {"role": "user", "content": extract_prompt},
            ],
            max_tokens=200,
            temperature=0.1,
        )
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


def cleanup_memories(cleanup_rate=0.05):
    """清理旧的、低优先级记忆（睡眠时调用）。
    概率性地删除重要级<=2且超过7天的记忆。"""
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
            continue  # 丢弃这条记忆
        kept.append(line)

    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        f.writelines(kept)
    sync_current_memory()


# ─── 短期记忆 ────────────────────────────────────────────────────────────────

def load_short_term_memory():
    """加载短期记忆内容"""
    if not os.path.exists(SHORT_TERM_MEMORY_FILE):
        return ""
    with open(SHORT_TERM_MEMORY_FILE, "r", encoding="utf-8") as f:
        return f.read().strip()


def append_short_term_memory(user_msg, ai_msg):
    """追加一轮对话到短期记忆，超过上限时按时间权重遗忘。
    格式: [时间戳] 用户: xxx / 小甜: xxx"""
    if not user_msg and not ai_msg:
        return

    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = []
    if user_msg:
        lines.append(f"[{ts}] 用户: {user_msg}")
    if ai_msg:
        lines.append(f"[{ts}] 小甜: {ai_msg}")
    new_content = "\n".join(lines)

    # 读取现有内容
    existing = load_short_term_memory()
    if existing:
        combined = existing + "\n" + new_content
    else:
        combined = new_content

    # 检查是否超过上限
    if len(combined) > SHORT_TERM_MEMORY_MAX:
        combined = _forget_short_term_memory(combined)

    with open(SHORT_TERM_MEMORY_FILE, "w", encoding="utf-8") as f:
        f.write(combined)


def _forget_short_term_memory(content):
    """按时间久远为权重遗忘旧内容。
    每次遗忘20%（按字符数），从最早的开始删除。"""
    lines = content.split("\n")
    total_chars = len(content)
    target_forget = int(total_chars * SHORT_TERM_MEMORY_FORGET_RATIO)

    # 每两行一组（用户+小甜），按时间戳分组
    groups = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # 找同一时间戳的连续行
        group = [line]
        ts_match = re.match(r"^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\]", line)
        current_ts = ts_match.group(1) if ts_match else None
        j = i + 1
        while j < len(lines):
            next_ts_match = re.match(r"^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\]", lines[j])
            next_ts = next_ts_match.group(1) if next_ts_match else None
            if next_ts == current_ts:
                group.append(lines[j])
                j += 1
            else:
                break
        groups.append({
            "lines": group,
            "timestamp": current_ts,
            "chars": sum(len(l) for l in group) + len(group),  # +换行符
        })
        i = j

    # 从最早的开始删除，直到删除量达到目标
    deleted_chars = 0
    keep_from = 0
    for idx, g in enumerate(groups):
        if deleted_chars >= target_forget:
            break
        deleted_chars += g["chars"]
        keep_from = idx + 1

    # 保留剩余的内容
    remaining_lines = []
    for g in groups[keep_from:]:
        remaining_lines.extend(g["lines"])

    return "\n".join(remaining_lines)


# ─── v0.8 MemoryManager：遗忘机制 & 记忆整理 ──────────────────────────────────

class MemoryManager:
    """v0.8 记忆管理器
    - 记录打开/退出/遗忘时间戳
    - 启动时检测是否>5天未遗忘，自动触发
    - 按「时间越久远 + 重要性越低 = 遗忘概率越大」原则遗忘
    - 遗忘同时触发记忆整理（新状态覆盖旧状态）
    """

    def __init__(self):
        self.meta = self._load_meta()

    # ─── 元数据读写 ──────────────────────────────────────────────

    def _load_meta(self):
        """加载 memory_meta.json"""
        if os.path.exists(MEMORY_META_FILE):
            try:
                with open(MEMORY_META_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"last_open": None, "last_exit": None, "last_forget": None}

    def _save_meta(self):
        """保存 memory_meta.json"""
        with open(MEMORY_META_FILE, "w", encoding="utf-8") as f:
            json.dump(self.meta, f, ensure_ascii=False, indent=2)

    def record_open(self):
        """记录本次打开时间戳"""
        self.meta["last_open"] = datetime.now().isoformat()
        self._save_meta()

    def record_exit(self):
        """记录退出时间戳"""
        self.meta["last_exit"] = datetime.now().isoformat()
        self._save_meta()

    def record_forget(self):
        """记录遗忘时间戳"""
        self.meta["last_forget"] = datetime.now().isoformat()
        self._save_meta()

    # ─── 启动时自动遗忘检查 ──────────────────────────────────────

    def should_auto_forget(self):
        """检查距离上次遗忘是否超过5天"""
        last_forget_str = self.meta.get("last_forget")
        if not last_forget_str:
            # 从未遗忘过，如果有记忆文件就触发
            return os.path.exists(MEMORY_FILE)

        try:
            last_forget = datetime.fromisoformat(last_forget_str)
            days_since = (datetime.now() - last_forget).days
            return days_since >= FORGET_CHECK_DAYS
        except (ValueError, TypeError):
            return False

    # ─── 基于时间+重要性的遗忘 ───────────────────────────────────

    @staticmethod
    def _forget_probability(age_days, priority):
        """计算单条记忆的遗忘概率。
        - 时间越久远 → 概率越大（sigmoid 曲线，半衰期 30 天）
        - 重要性越低 → 概率越大（线性缩放）
        最终概率 = 时间概率 × (1 - 重要性/10)
        """
        # 时间维度：sigmoid，age=0 时 ≈ FORGET_BASE_PROB，age→∞ 时 ≈ FORGET_MAX_PROB
        midpoint = FORGET_HALF_LIFE_DAYS
        sigmoid = 1.0 / (1.0 + 2.718281828 ** (-(age_days - midpoint) / 15.0))
        time_prob = FORGET_BASE_PROB + (FORGET_MAX_PROB - FORGET_BASE_PROB) * sigmoid

        # 重要性维度：priority=1 → 保留系数 0.9（几乎全忘），priority=5 → 保留系数 0.5
        retention = 1.0 - (priority / 10.0)

        return min(time_prob * retention, FORGET_MAX_PROB)

    def auto_forget(self, model_manager):
        """执行自动遗忘 + 记忆整理。
        在后台线程中调用。返回 (forget_count, consolidate_count)。"""
        if not os.path.exists(MEMORY_FILE):
            return 0, 0

        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]

        if not lines:
            return 0, 0

        # Step 1: 按概率遗忘
        kept = []
        forget_count = 0
        for line in lines:
            pri_m = MEMORY_PRIORITY_RE.match(line)
            date_m = MEMORY_DATE_RE.search(line)
            priority = int(pri_m.group(1)) if pri_m else 3

            if date_m:
                try:
                    mem_date = datetime.strptime(date_m.group(1), "%Y-%m-%d")
                    age_days = (datetime.now() - mem_date).days
                except ValueError:
                    age_days = 0
            else:
                age_days = 0

            prob = self._forget_probability(age_days, priority)
            if random.random() < prob:
                forget_count += 1
            else:
                kept.append(line)

        # Step 2: 记忆整理（新状态覆盖旧状态）
        consolidate_count = 0
        if kept and len(kept) >= 2:
            kept, consolidate_count = self._consolidate_memories(kept, model_manager)

        # Step 3: 写入结果
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(kept) + "\n" if kept else "")

        sync_current_memory()
        self.record_forget()

        return forget_count, consolidate_count

    # ─── 记忆整理：新状态覆盖旧状态 ──────────────────────────────

    def _consolidate_memories(self, lines, model_manager):
        """使用 LLM 整理记忆：新状态覆盖旧状态。
        例如：'用户在写论文' + '用户论文写完了' → '用户完成了论文'
        返回 (new_lines, consolidate_count)。
        """
        original_count = len(lines)
        memories_text = "\n".join(lines)

        consolidate_prompt = (
            "你是一个记忆整理助手。以下是关于某个用户的所有记忆条目，每行一条。\n"
            "请整理这些记忆：\n"
            "1. 如果多条记忆描述的是同一件事的不同阶段（比如用户在写论文，后来写完了），"
            "合并为一条最新状态的记录，格式：[重要级:X] [最新日期] 类别: 最新状态\n"
            "2. 如果某条记忆已被后续记忆完全覆盖（过时了），直接删除\n"
            "3. 不相关的记忆保持不变\n"
            "4. 保持 [重要级:X] [日期] 的格式，合并时用最新的日期和重要级\n"
            "5. 每行一条，不要多余解释\n"
            "6. 如果不需要整理，原样输出所有条目\n\n"
            f"记忆列表：\n{memories_text}"
        )

        try:
            result = model_manager.chat(
                messages=[
                    {"role": "system", "content": "你是一个记忆整理助手。"},
                    {"role": "user", "content": consolidate_prompt},
                ],
                max_tokens=max(300, original_count * 30),
                temperature=0.1,
            )

            new_lines = []
            for line in result.strip().split("\n"):
                line = line.strip()
                if not line or line == "NONE":
                    continue
                if not MEMORY_PRIORITY_RE.match(line):
                    line = f"[重要级:3] {line}"
                date_m = re.search(r"\[(\d{4}-\d{2}-\d{2})\]", line)
                if not date_m:
                    ts = datetime.now().strftime("%Y-%m-%d")
                    line = line.replace("]", f"] [{ts}]", 1) if "]" in line else f"[{ts}] {line}"
                new_lines.append(line)

            if new_lines:
                consolidate_count = max(0, original_count - len(new_lines))
                return new_lines, consolidate_count
        except Exception:
            pass

        return lines, 0
