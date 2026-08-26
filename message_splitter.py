"""
message_splitter.py - 消息拆分工具
将长消息拆分为多条短句，模拟真人打字节奏
"""
from config import MAX_SPLIT_MSGS, MAX_SPLIT_LEN


def split_message(text):
    """将长 AI 回复拆分为多条短消息（1-20字/条，最多5条）。
    优先在标点符号处断句，保持语义自然。"""
    if len(text) <= MAX_SPLIT_LEN:
        return [text]

    parts = []
    remaining = text

    while remaining and len(parts) < MAX_SPLIT_MSGS:
        # 如果剩余内容可以一条放下
        if len(remaining) <= MAX_SPLIT_LEN:
            parts.append(remaining)
            remaining = ""
            continue

        # 如果已经到达最大条数，把剩余全部放入最后一条
        if len(parts) >= MAX_SPLIT_MSGS - 1:
            parts.append(remaining)
            remaining = ""
            continue

        # 在前 MAX_SPLIT_LEN 个字符内寻找断句点
        chunk = remaining[:MAX_SPLIT_LEN]
        cut = MAX_SPLIT_LEN

        # 优先在句号、感叹号、问号等句末标点处断开
        for p in ["。", "！", "？", "；", "…", "\n"]:
            idx = chunk.rfind(p)
            if idx > 0:
                cut = idx + 1
                break
        else:
            # 退而求其次：在逗号或空格处断开
            for p in [",", "，", " "]:
                idx = chunk.rfind(p)
                if idx > 0:
                    cut = idx + 1
                    break

        parts.append(remaining[:cut])
        remaining = remaining[cut:]

    # 如果还有剩余，追加（可能略微超出最大条数）
    if remaining:
        parts.append(remaining)

    return [p.strip() for p in parts if p.strip()]
