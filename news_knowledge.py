"""
news_knowledge.py - 新闻知识库管理（v0.8 增强：生成小甜自己的观点）
检测用户是否在聊新闻/热点，搜索知识库或联网搜索，缓存结果，
同时生成小甜自己的观点，讨论时参考自己的观点。
"""
import os
import re
from datetime import datetime

from config import NEWS_KNOWLEDGE_FILE


def load_knowledge_base():
    """加载新闻知识库。
    返回: {topic: {"content": str, "date": str, "source": str, "opinion": str}}
    兼容旧格式（无 opinion 字段）。"""
    kb = {}
    if not os.path.exists(NEWS_KNOWLEDGE_FILE):
        return kb

    with open(NEWS_KNOWLEDGE_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    # 格式: === topic ===\n[date] source\ncontent\n[观点: opinion]\n
    # 使用正则匹配每个条目
    entries = re.findall(
        r"===\s*(.+?)\s*===\n\[(\d{4}-\d{2}-\d{2})\]\s*(.*?)\n(.*?)(?=\n===|$)",
        content,
        re.DOTALL,
    )

    for match in entries:
        topic = match[0].strip()
        date = match[1].strip()
        source = match[2].strip()
        body_raw = match[3].strip()

        if topic:
            # 分离观点和正文
            opinion = ""
            content_body = body_raw
            opinion_match = re.search(r"\[观点:\s*(.+?)\]", body_raw, re.DOTALL)
            if opinion_match:
                opinion = opinion_match.group(1).strip()
                content_body = body_raw[:opinion_match.start()].strip()

            kb[topic] = {
                "date": date,
                "source": source,
                "content": content_body,
                "opinion": opinion,
            }

    return kb


def save_knowledge_base(kb):
    """保存知识库到文件（包含观点）。"""
    with open(NEWS_KNOWLEDGE_FILE, "w", encoding="utf-8") as f:
        for topic, data in kb.items():
            f.write(f"=== {topic} ===\n")
            f.write(f"[{data['date']}] {data['source']}\n")
            f.write(f"{data['content']}\n")
            if data.get("opinion"):
                f.write(f"[观点: {data['opinion']}]\n")
            f.write("\n")


def search_knowledge_base(topic, kb):
    """在知识库中搜索相关新闻，返回匹配的内容或 None。
    使用简单的关键词匹配。"""
    topic_lower = topic.lower()
    for key, data in kb.items():
        key_lower = key.lower()
        # 检查关键词是否匹配
        if key_lower in topic_lower or topic_lower in key_lower:
            return data
        # 检查内容中是否包含关键词
        if topic in data["content"] or key in data["content"]:
            return data
    return None


def add_to_knowledge_base(topic, content, source="网络搜索", opinion=""):
    """添加新闻到知识库（v0.8：含观点）。"""
    kb = load_knowledge_base()
    date = datetime.now().strftime("%Y-%m-%d")
    kb[topic] = {
        "date": date,
        "source": source,
        "content": content,
        "opinion": opinion,
    }
    save_knowledge_base(kb)


def detect_news_topic(user_msg, model_manager):
    """检测用户消息是否在讨论新闻/社会热点。
    返回: (is_news, topic) 或 (False, None)"""
    prompt = (
        "请判断以下用户消息是否在讨论新闻、社会热点、时事话题。\n"
        "如果是新闻相关，提取新闻主题（简短的关键词）。\n"
        "如果不是新闻，只回复 NONE。\n\n"
        "格式：\n"
        "- 如果是新闻：NEWS: 主题关键词\n"
        "- 如果不是：NONE\n\n"
        f"用户消息：{user_msg}"
    )

    try:
        result = model_manager.chat(
            messages=[
                {"role": "system", "content": "你是话题分类助手。"},
                {"role": "user", "content": prompt},
            ],
            max_tokens=50,
            temperature=0.1,
        )

        result = result.strip()
        if result.startswith("NEWS:"):
            topic = result[5:].strip()
            return True, topic
        else:
            return False, None
    except Exception:
        return False, None


def search_news_online(topic, model_manager):
    """联网搜索新闻，返回搜索结果摘要"""
    prompt = (
        f"请搜索关于「{topic}」的最新新闻和相关信息。\n"
        "要求：\n"
        "1. 提供事件的简要概述（100-200字）\n"
        "2. 包含关键信息和背景\n"
        "3. 如果有争议，简要说明不同观点\n"
        "4. 客观中立，不要带个人感情色彩\n"
        "5. 用简洁的语言总结，方便聊天时引用"
    )

    try:
        result = model_manager.chat_with_search(
            messages=[
                {"role": "system", "content": "你是新闻搜索助手。"},
                {"role": "user", "content": prompt},
            ],
            max_tokens=300,
            temperature=0.3,
        )
        return result.strip()
    except Exception as e:
        return f"搜索失败: {str(e)[:50]}"


def generate_opinion(topic, news_content, model_manager):
    """生成小甜对这个新闻的个人观点。
    返回: 观点文字（口语化、有个性）。"""
    prompt = (
        f"新闻话题：{topic}\n"
        f"新闻内容：{news_content[:300]}\n\n"
        "你是小甜，一个有个性的女大学生。看到这个新闻，你心里是怎么想的？\n"
        "用一句口语化的话说出你的真实想法（要有立场、有态度，不要中立客观）。\n"
        "可以吐槽、可以感慨、可以生气、可以觉得好笑，就像跟男朋友随口聊到这个新闻一样。\n"
        "25字以内，不要解释，不要'我觉得'开头。"
    )

    try:
        result = model_manager.chat(
            messages=[
                {"role": "system", "content": (
                    "你是小甜，一个有个性的女朋友。"
                    "对事情有自己的看法，不会装中立。"
                    "说话直接、口语化、有态度。"
                )},
                {"role": "user", "content": prompt},
            ],
            max_tokens=60,
            temperature=0.85,
        )
        return result.strip()[:80]
    except Exception:
        return ""


def get_news_context(user_msg, model_manager):
    """获取新闻上下文 + 小甜的观点，用于注入系统提示词。
    返回: (has_news, context_str)"""
    # 1. 检测是否在聊新闻
    is_news, topic = detect_news_topic(user_msg, model_manager)
    if not is_news or not topic:
        return False, ""

    # 2. 搜索知识库（可能已有观点缓存）
    kb = load_knowledge_base()
    cached = search_knowledge_base(topic, kb)

    if cached:
        # 知识库命中
        context = f"【{topic} 背景信息】\n{cached['content']}"
        if cached.get("opinion"):
            context += f"\n\n【小甜对这个新闻的想法】\n{cached['opinion']}"
        return True, context

    # 3. 联网搜索
    news_content = search_news_online(topic, model_manager)
    if news_content and not news_content.startswith("搜索失败"):
        # v0.8：同时生成小甜的观点
        opinion = generate_opinion(topic, news_content, model_manager)

        # 保存到知识库（含观点）
        add_to_knowledge_base(topic, news_content, source="网络搜索", opinion=opinion)

        context = f"【{topic} 背景信息】\n{news_content}"
        if opinion:
            context += f"\n\n【小甜对这个新闻的想法】\n{opinion}"
        return True, context

    return True, ""
