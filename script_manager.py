"""
script_manager.py - 7天剧本系统（v0.8）
小甜有自己的身份和生活剧本，heartbeat时分享自己的日常。
剧本基于身份生成，联网获取当季/节日/工作日信息，生成一次用7天。
"""
import os
import json
import random
from datetime import datetime, timedelta

from config import SCRIPT_FILE, SCRIPT_VALID_DAYS, DEFAULT_IDENTITY


def load_script():
    """加载剧本缓存。返回 dict 或 None。"""
    if not os.path.exists(SCRIPT_FILE):
        return None
    try:
        with open(SCRIPT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def save_script(script_data):
    """保存剧本到 JSON 文件。"""
    with open(SCRIPT_FILE, "w", encoding="utf-8") as f:
        json.dump(script_data, f, ensure_ascii=False, indent=2)


def is_script_valid(script_data):
    """检查剧本是否在有效期内。"""
    if not script_data:
        return False

    try:
        gen_date_str = script_data.get("generated_date", "")
        gen_date = datetime.strptime(gen_date_str, "%Y-%m-%d").date()
        current_date = datetime.now().date()
        days_diff = (current_date - gen_date).days
        identity = script_data.get("identity", "")

        # 超过有效期 或 身份变了 → 失效
        return days_diff < SCRIPT_VALID_DAYS and identity != ""
    except (ValueError, TypeError):
        return False


def get_or_generate_script(model_manager, settings, force=False):
    """获取当前剧本，如果不存在或失效则重新生成。
    返回: script_data dict。
    在后台线程中调用。"""
    script_data = load_script() if not force else None

    # 检查是否有效
    if script_data and is_script_valid(script_data):
        return script_data

    # 需要生成新剧本
    identity = settings.get("identity", DEFAULT_IDENTITY)
    return generate_script(model_manager, identity)


def generate_script(model_manager, identity):
    """生成7天剧本。使用联网搜索获取季节/节日/工作日信息。
    返回: script_data dict。
    在后台线程中调用。"""
    today = datetime.now().date()
    date_range = f"{today.strftime('%Y年%m月%d日')} 到 {(today + timedelta(days=6)).strftime('%Y年%m月%d日')}"

    # 判断季节
    month = today.month
    if month in [3, 4, 5]:
        season = "春天"
        season_hint = "春暖花开，万物复苏"
    elif month in [6, 7, 8]:
        season = "夏天"
        season_hint = "天气炎热，暑假将至或正在进行"
    elif month in [9, 10, 11]:
        season = "秋天"
        season_hint = "秋高气爽，开学季/收获季"
    else:
        season = "冬天"
        season_hint = "天气寒冷，年末年初，寒假将至或正在进行"

    # 用联网搜索获取近7天的节日/热点/工作日信息
    try:
        calendar_info = model_manager.chat_with_search(
            messages=[
                {"role": "system", "content": "你是日历助手。"},
                {"role": "user", "content": (
                    f"请搜索{date_range}期间中国的：\n"
                    "1. 法定节假日、传统节日、西方节日\n"
                    "2. 工作日和周末分布\n"
                    "3. 这个季节常见的校园/社交活动\n"
                    "简要列出即可，每条一行。"
                )},
            ],
            max_tokens=200,
            temperature=0.3,
        )
    except Exception:
        calendar_info = "无特殊节日"

    # 生成剧本
    try:
        script_text = model_manager.chat_with_search(
            messages=[
                {"role": "system", "content": (
                    "你是一个创意编剧。你需要为一个虚拟角色规划7天的日常生活剧本。"
                    "回复要有生活气息、具体细节，像一个真实的人的生活。"
                )},
                {"role": "user", "content": (
                    f"请为以下角色生成{date_range}（{season}，{season_hint}）的7天日常生活剧本。\n\n"
                    f"角色身份：{identity}\n"
                    f"这段时间的日历信息：\n{calendar_info}\n\n"
                    "要求：\n"
                    "1. 每天要有具体的活动、遇到的事、心情\n"
                    "2. 要与当前季节、节日、工作日/休息日相关（周末休息，工作日上课/上班）\n"
                    "3. 要有趣、有生活气息、有细节（不要泛泛而谈）\n"
                    "4. 可以是：上课/上班、和朋友互动、看到有趣的东西、遇到小麻烦、"
                    "追剧、吃美食、逛街、运动、学习、发呆等各种日常\n"
                    "5. 每天提供 2-3 条可以跟男朋友分享的有趣日常/见闻/感受\n"
                    "6. 不要每天都是开心的，也可以有烦躁、无聊、小确丧等真实情绪\n"
                    "7. 每条控制在 25 字以内，口语化，像真人发的消息\n\n"
                    "严格按以下 JSON 格式输出（不要 markdown 代码块包裹，直接输出 JSON）：\n"
                    "{\n"
                    '  "days": [\n'
                    "    {\n"
                    '      "date": "YYYY-MM-DD",\n'
                    '      "is_weekend": true/false,\n'
                    '      "activities": ["口语化的活动1", "口语化的活动2"]\n'
                    "    }\n"
                    "  ]\n"
                    "}"
                )},
            ],
            max_tokens=1000,
            temperature=0.85,
        )

        # 解析 JSON（处理可能的 markdown 代码块包裹）
        script_text_clean = script_text.strip()
        if script_text_clean.startswith("```"):
            # 去掉 ```json 和 ```
            lines = script_text_clean.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            script_text_clean = "\n".join(lines)

        script_json = json.loads(script_text_clean)

        script_data = {
            "identity": identity,
            "generated_date": today.isoformat(),
            "generated_at": datetime.now().isoformat(),
            "script": script_json,
            "raw_text": script_text,
        }
        save_script(script_data)
        return script_data

    except (json.JSONDecodeError, KeyError, Exception) as e:
        # 生成失败，返回空剧本
        return {
            "identity": identity,
            "generated_date": today.isoformat(),
            "generated_at": datetime.now().isoformat(),
            "script": {"days": []},
            "raw_text": f"生成失败: {str(e)[:100]}",
        }


def get_today_entries(script_data):
    """获取今天剧本中的活动列表。
    返回: list of str，空列表表示今天没有安排。"""
    if not script_data or not script_data.get("script"):
        return []

    today_str = datetime.now().date().isoformat()
    days = script_data["script"].get("days", [])

    for day in days:
        if day.get("date") == today_str:
            return day.get("activities", [])

    return []


def get_shareable_life_event(script_data):
    """获取一条可分享的生活动态。
    从今天（或昨天）的剧本中选一条，作为心跳分享用。
    返回: str 或 None。"""
    entries = get_today_entries(script_data)

    # 今天没有 → 尝试昨天
    if not entries:
        yesterday = (datetime.now() - timedelta(days=1)).date().isoformat()
        if script_data and script_data.get("script"):
            for day in script_data["script"].get("days", []):
                if day.get("date") == yesterday:
                    entries = day.get("activities", [])
                    break

    if not entries:
        return None

    return random.choice(entries)


def get_script_summary(script_data):
    """获取剧本摘要（用于调试/显示）。"""
    if not script_data or not script_data.get("script"):
        return "无剧本"

    identity = script_data.get("identity", "?")
    gen_date = script_data.get("generated_date", "?")
    days_count = len(script_data["script"].get("days", []))
    return f"身份={identity}, 生成于={gen_date}, {days_count}天"
