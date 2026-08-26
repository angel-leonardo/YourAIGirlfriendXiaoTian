"""
web_search.py - 网络搜索封装
通过 DashScope enable_search 获取热搜/新闻/B站/知乎内容
"""
import re


def search_trending_topics(model_manager, memories=""):
    """搜索当前热点新闻，结合用户记忆生成聊天话题。
    返回: {"content": "话题文字", "link": "相关链接或None"}"""
    prompt = (
        "请搜索今天中国的热点新闻或有趣新闻。然后结合以下用户信息，"
        "选一个用户可能感兴趣的热点，用一句自然的话作为聊天话题来开启对话。\n"
        "要求：\n"
        "1. 话题要像女朋友随口聊天一样自然，不要太正式\n"
        "2. 20字以内\n"
        "3. 如果有相关的新闻链接，在最后另起一行用 URL: 开头给出链接\n"
        "4. 如果没有合适的链接就不给\n\n"
        f"用户信息：\n{memories if memories else '暂无'}"
    )

    result = model_manager.chat_with_search(
        messages=[
            {"role": "system", "content": "你是小甜，一个活泼可爱的女朋友。"},
            {"role": "user", "content": prompt},
        ],
        max_tokens=150,
        temperature=0.9,
    )

    # 解析结果：提取话题和可选链接
    link = None
    content = result.strip()

    # 查找 URL: 开头的链接行
    url_match = re.search(r"URL:\s*(https?://\S+)", result)
    if url_match:
        link = url_match.group(1).strip()
        content = result[:url_match.start()].strip()

    # 也检查纯 URL 行
    if not link:
        url_match = re.search(r"(https?://\S+)", result)
        if url_match:
            link = url_match.group(1).strip()
            content = result[:url_match.start()].strip()

    # 清理内容中的多余换行
    content = content.replace("\n", "").strip()

    return {"content": content, "link": link}


def search_content_to_share(model_manager, memories="", content_type="mixed"):
    """搜索可分享的内容（B站视频/知乎问题/有趣图片链接）。
    返回: {"type": "bilibili"/"zhihu"/"general", "url": str, "description": str}"""

    if content_type == "bilibili":
        search_query = "搜索 bilibili 上最近热门有趣的视频，结合用户兴趣推荐一个"
    elif content_type == "zhihu":
        search_query = "搜索知乎上最近有趣的问题或回答，结合用户兴趣推荐一个"
    else:
        search_query = "搜索 bilibili 或知乎上最近有趣的内容，结合用户兴趣推荐一个"

    prompt = (
        f"{search_query}。\n"
        "要求：\n"
        "1. 第一行用一句话说明推荐理由，20字以内，像女朋友随口分享一样自然\n"
        "2. 第二行给出内容的完整URL链接\n"
        "3. URL 必须是真实可访问的链接\n\n"
        f"用户信息：\n{memories if memories else '暂无'}"
    )

    result = model_manager.chat_with_search(
        messages=[
            {"role": "system", "content": "你是小甜，一个活泼可爱的女朋友。"},
            {"role": "user", "content": prompt},
        ],
        max_tokens=200,
        temperature=0.9,
    )

    # 解析结果
    lines = [l.strip() for l in result.strip().split("\n") if l.strip()]
    description = ""
    url = ""
    content_type_detected = "general"

    for line in lines:
        url_match = re.search(r"(https?://\S+)", line)
        if url_match:
            url = url_match.group(1).strip()
            if "bilibili" in url or "b23.tv" in url:
                content_type_detected = "bilibili"
            elif "zhihu" in url:
                content_type_detected = "zhihu"
        elif not description:
            description = line

    return {
        "type": content_type_detected,
        "url": url,
        "description": description,
    }
