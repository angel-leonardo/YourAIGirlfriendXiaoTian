"""
profile_manager.py - 小甜喜好画像管理（v0.8）
基于角色身份随机生成小甜的个人喜好画像：
口味、喜欢的季节、喜爱的文艺作品、童年生活等。
画像不展示给用户，用户也不能设置，存储为二进制文件。
画像会注入系统提示词，参与小甜回答的身份信息。
"""
import os
import pickle
from datetime import datetime

from config import PROFILE_FILE, DEFAULT_IDENTITY

# 画像的 pickle 文件使用简单混淆，避免用户直接打开看到明文
_MAGIC = b"XIAOTIAN_PROFILE_V1_"


def _load_raw():
    """从二进制文件加载画像数据。返回 dict 或 None。"""
    if not os.path.exists(PROFILE_FILE):
        return None
    try:
        with open(PROFILE_FILE, "rb") as f:
            magic = f.read(len(_MAGIC))
            if magic != _MAGIC:
                return None
            return pickle.load(f)
    except Exception:
        return None


def _save_raw(data):
    """将画像数据保存为二进制文件。"""
    try:
        with open(PROFILE_FILE, "wb") as f:
            f.write(_MAGIC)
            pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:
        pass


def load_profile():
    """加载小甜喜好画像。返回 dict 或 None。
    dict 字段: identity, generated_at, food, season, works, childhood,
              hobbies, personality, catchphrases, backstory"""
    return _load_raw()


def is_profile_valid(profile, current_identity):
    """检查画像是否有效（身份匹配）。"""
    if not profile:
        return False
    return profile.get("identity") == current_identity


def generate_profile(model_manager, identity):
    """基于身份生成小甜的喜好画像。
    在后台线程中调用。返回: dict。"""
    if not identity:
        identity = DEFAULT_IDENTITY

    prompt = (
        f"请为一个虚拟角色「小甜」生成一份详细的个人喜好画像。\n"
        f"她的身份是：{identity}\n\n"
        "要求：\n"
        "1. 画像要具体、有个性、有细节，不要泛泛而谈\n"
        "2. 要符合她的身份（年龄、生活场景、时代背景）\n"
        "3. 要有真实感，像一个真实的人的喜好\n"
        "4. 可以有一些小缺点、小偏好、小众爱好，不要太完美\n"
        "5. 每一项都要具体（不要'喜欢吃辣的'，要'喜欢吃麻辣烫加两份宽粉'）\n\n"
        "严格按以下 JSON 格式输出（不要 markdown 代码块，直接输出 JSON）：\n"
        "{\n"
        '  "food": "口味偏好，具体到喜欢的食物/菜式/零食/饮料",\n'
        '  "disliked_food": "不喜欢/讨厌的食物",\n'
        '  "season": "最喜欢的季节及原因",\n'
        '  "weather": "喜欢的天气",\n'
        '  "works": "喜欢的电影/电视剧/动漫/书/音乐（具体作品名，2-4个）",\n'
        '  "childhood": "童年生活的简短回忆（2-3句话，有具体细节）",\n'
        '  "hobbies": "平时的兴趣爱好（2-3个，具体）",\n'
        '  "personality": "性格特点（3-4个关键词 + 一句描述）",\n'
        '  "catchphrases": "口头禅或常说的话（1-2句）",\n'
        '  "pet_peeves": "最讨厌/最不能忍的事（1-2个）",\n'
        '  "dream": "一个不大不小的梦想或愿望",\n'
        '  "backstory": "一段简短的背景故事（家庭/成长/最近状态，2-3句）"\n'
        "}"
    )

    try:
        result = model_manager.chat(
            messages=[
                {"role": "system", "content": (
                    "你是一个角色设定师。你负责为虚拟角色创造丰富、具体、有个性的人物画像。"
                    "画像要像真实的人一样有细节、有缺点、有偏好。"
                )},
                {"role": "user", "content": prompt},
            ],
            max_tokens=600,
            temperature=0.9,
        )

        # 解析 JSON（处理可能的 markdown 代码块包裹）
        result_clean = result.strip()
        if result_clean.startswith("```"):
            lines = result_clean.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            result_clean = "\n".join(lines)

        import json
        profile_data = json.loads(result_clean)

        # 组装完整画像
        profile = {
            "identity": identity,
            "generated_at": datetime.now().isoformat(),
            **profile_data,
        }

        _save_raw(profile)
        return profile

    except Exception as e:
        # 生成失败，返回一个基础画像
        fallback = {
            "identity": identity,
            "generated_at": datetime.now().isoformat(),
            "food": "喜欢吃麻辣烫和奶茶",
            "disliked_food": "香菜和苦瓜",
            "season": "秋天，不冷不热最舒服",
            "weather": "晴天但有风",
            "works": "喜欢看综艺节目",
            "childhood": "小时候在爷爷奶奶家长大",
            "hobbies": "刷短视频、逛街",
            "personality": "活泼、有点懒、爱吐槽",
            "catchphrases": "笑死",
            "pet_peeves": "排队有人插队",
            "dream": "想去日本玩一次",
            "backstory": "普通家庭，生活平淡但温馨",
        }
        _save_raw(fallback)
        return fallback


def get_profile_text(profile):
    """将画像转换为可注入系统提示词的文本。
    如果画像为 None，返回空字符串。"""
    if not profile:
        return ""

    parts = []
    field_labels = {
        "food": "口味偏好",
        "disliked_food": "不喜欢的食物",
        "season": "喜欢的季节",
        "weather": "喜欢的天气",
        "works": "喜欢的作品",
        "childhood": "童年回忆",
        "hobbies": "兴趣爱好",
        "personality": "性格特点",
        "catchphrases": "口头禅",
        "pet_peeves": "最不能忍的事",
        "dream": "梦想",
        "backstory": "背景故事",
    }

    for key, label in field_labels.items():
        val = profile.get(key)
        if val:
            parts.append(f"- {label}：{val}")

    if not parts:
        return ""

    return "【小甜的个人画像（你的真实设定，不要主动暴露，但回答时要自然体现）】\n" + "\n".join(parts)


def ensure_profile(model_manager, identity):
    """确保画像存在且匹配当前身份。
    如果不存在或身份不匹配，重新生成。
    在后台线程中调用。返回: profile dict。"""
    profile = load_profile()

    if is_profile_valid(profile, identity):
        return profile

    return generate_profile(model_manager, identity)


def invalidate_profile():
    """清除画像（身份变更时调用）。"""
    if os.path.exists(PROFILE_FILE):
        try:
            os.remove(PROFILE_FILE)
        except Exception:
            pass
