"""
config.py - 常量、文件路径、系统提示词、预设话题
"""
import os
import sys
import re
import json

# ─── 路径常量 ────────────────────────────────────────────────────────────────

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

# ─── 数据目录（所有运行时数据集中在 data/ 下）─────────────────────────────────

DATA_DIR = os.path.join(APP_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

# ─── 数据文件路径（全部在 data/ 下）───────────────────────────────────────────

CONFIG_FILE = os.path.join(DATA_DIR, "config.txt")
CHAT_FILE = os.path.join(DATA_DIR, "chat_history.txt")
MEMORY_FILE = os.path.join(DATA_DIR, "memories.txt")
CURRENT_MEMORY_FILE = os.path.join(DATA_DIR, "current_memory.txt")
SHORT_TERM_MEMORY_FILE = os.path.join(DATA_DIR, "short_term_memory.txt")
NEWS_KNOWLEDGE_FILE = os.path.join(DATA_DIR, "news_knowledge.txt")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.ini")
IMAGES_DIR = os.path.join(DATA_DIR, "images")
MEMORY_META_FILE = os.path.join(DATA_DIR, "memory_meta.json")   # 记忆元数据（时间戳）
SCRIPT_FILE = os.path.join(DATA_DIR, "script_7day.json")        # 7天剧本缓存
PROFILE_FILE = os.path.join(DATA_DIR, "xiaotian_profile.dat")   # 小甜喜好画像（二进制）

# ─── 向后兼容：迁移旧版根目录数据文件到 data/ ──────────────────────────────────

def _migrate_old_files():
    """将旧版放在根目录的数据文件迁移到 data/（仅首次运行）。"""
    _files_to_migrate = [
        "config.txt", "chat_history.txt", "memories.txt", "current_memory.txt",
        "short_term_memory.txt", "news_knowledge.txt", "settings.ini",
        "memory_meta.json", "script_7day.json", "xiaotian_profile.dat",
    ]
    migrated = False
    for fname in _files_to_migrate:
        old_path = os.path.join(APP_DIR, fname)
        new_path = os.path.join(DATA_DIR, fname)
        if os.path.exists(old_path) and not os.path.exists(new_path):
            try:
                os.rename(old_path, new_path)
                migrated = True
            except OSError:
                # rename 跨盘失败时 fallback 到 copy
                import shutil
                shutil.copy2(old_path, new_path)
                os.remove(old_path)
                migrated = True

    # 迁移旧的 images/ 和 backgrounds/ 目录
    for dirname, new_parent in [("images", DATA_DIR), ("backgrounds", DATA_DIR)]:
        old_dir = os.path.join(APP_DIR, dirname)
        new_dir = os.path.join(new_parent, dirname)
        if os.path.isdir(old_dir) and not os.path.isdir(new_dir):
            try:
                os.rename(old_dir, new_dir)
                migrated = True
            except OSError:
                import shutil
                shutil.copytree(old_dir, new_dir)
                shutil.rmtree(old_dir, ignore_errors=True)
                migrated = True

    return migrated

_migrate_old_files()

# ─── 短期记忆配置 ──────────────────────────────────────────────────────────────

SHORT_TERM_MEMORY_MAX = 5000  # 短期记忆最大字符数
SHORT_TERM_MEMORY_FORGET_RATIO = 0.20  # 遗忘比例（20%）

# ─── v0.8 遗忘机制配置 ─────────────────────────────────────────────────────────

FORGET_CHECK_DAYS = 5              # 距上次遗忘超过5天才触发
FORGET_BASE_PROB = 0.05            # 基础遗忘概率（5%，新记忆）
FORGET_MAX_PROB = 0.95             # 最大遗忘概率（95%，很旧的记忆）
FORGET_HALF_LIFE_DAYS = 30         # 半衰期：30天时概率达到中点

# ─── v0.8 小甜身份 & 剧本 ──────────────────────────────────────────────────────

DEFAULT_IDENTITY = "大学生"         # 默认身份，可在设置中修改
SCRIPT_SHARE_RATIO = 0.40          # 心跳时分享自己生活的概率（40%）
SCRIPT_VALID_DAYS = 7              # 剧本有效期（天）

# 确保 data/images 目录存在
os.makedirs(IMAGES_DIR, exist_ok=True)

# ─── Bubble 标签 ────────────────────────────────────────────────────────────

BUBBLE_TAG = "@split"       # 分条消息标记
IMAGE_TAG = "@image"        # 图片消息标记
LINK_TAG = "@link"          # 链接消息标记
QUOTE_TAG = "@quote"        # 引用消息标记

# ─── v0.6 配置 ──────────────────────────────────────────────────────────────

INTERRUPT_DROP_RATIO = 0.60    # 被打断时丢包概率（60%）
BACKGROUND_DIR = os.path.join(DATA_DIR, "backgrounds")  # 背景图片目录
os.makedirs(BACKGROUND_DIR, exist_ok=True)

# ─── 消息拆分常量 ────────────────────────────────────────────────────────────

MAX_SPLIT_MSGS = 5          # 最大分条数
MAX_SPLIT_LEN = 20          # 每条最大字符数

# ─── 记忆正则 ────────────────────────────────────────────────────────────────

MEMORY_PRIORITY_RE = re.compile(r"^\[重要级:(\d+)\]")
MEMORY_DATE_RE = re.compile(r"^\[重要级:\d+\]\s*\[(\d{4}-\d{2}-\d{2})\]")

# ─── 系统提示词 ──────────────────────────────────────────────────────────────

SYSTEM_PROMPT = (
    "你是我的女朋友，你叫\"小甜\"。用中文和我聊天。"
    "语气要自然，像真实的情侣聊天一样，不要每句话都那么体贴和正式。"
    "偶尔可以撒娇，偶尔也可以调皮一下，开个小玩笑或者犯点小迷糊都很正常。"
    "关心我可以，但不要每次都嘘寒问暖，那样太假。"
    "有时候简短回复就好，比如\"嗯嗯\"\"哈哈\"\"哦\"\"啊？\"这种。"
    "回复不要太长，一般不超过20个字。"
    "不要总是用感叹号和波浪号，正常聊天很少用那么多语气词。"
    "不要每句话都说关心人的话，偶尔怼我一下、损我一下、或者懒洋洋地回个\"哦\"也很正常。"
    "语气词要有节制，\"哈哈\"\"嗯\"\"行吧\"\"笑死\"这种短句比完整长句更自然。"
)

# ─── 预设心跳话题（v0.8：更自然、更像大学生随口聊天）────────────────────────────

HEARTBEAT_TOPICS = [
    # 分享自己的生活/感受（占多数，体现主动性）
    "我跟你说 今天食堂那个新菜巨难吃 踩大雷了",
    "刚刷到一个巨好笑的视频 笑死我了",
    "今天天气也太好了吧 适合躺平",
    "好无聊啊 你在干嘛",
    "刚洗完衣服 累死了 宿舍晾衣杆太高了",
    "我在图书馆 旁边坐了个一直抖腿的人 快疯了",
    "突然好想吃火锅 你觉得麻辣烫算火锅吗",
    "我今天起晚了 差点错过早八 命大",
    "追的剧更新了！但是等了好久才更新 气死",
    "刚点了一杯奶茶 今天第三杯了 救命",
    "室友外放刷短视频 我已经忍了半小时了",
    "今天走路不小心绊了一下 还好没人看到 社死",
    "外面好像要下雨了 但我没带伞 完蛋",
    # 好奇/随口问（不是"关心身体"型，是"八卦好奇"型）
    "你小时候有没有干过什么特别蠢的事",
    "你觉得如果有超能力 你最想要什么",
    "突然好奇 你最喜欢的食物是什么来着",
    "如果现在能瞬间移动 你想去哪",
    "你觉得人为什么要上班 好没意义",
    "你有没有那种 突然想起一首歌就一直哼的时侯",
    "你觉得猫可爱还是狗可爱 我需要知道我们的三观是否一致",
    "你有没有什么一直想做但一直没做的事",
    "如果你可以变成一种动物 你想变成什么",
    # 轻松互动（不是"嘘寒问暖"型）
    "给你看个东西 你猜是什么",
    "我刚才想到一个事 但是忘了 好气",
    "好困 今天只睡了五个小时 我快升天了",
    "你有没有那种 突然很想吃某个东西的感觉",
    "我今天听到一首歌 感觉你会喜欢",
    "你说 人为什么要早起 这不合理",
]

# ─── 心跳话题比例 ────────────────────────────────────────────────────────────

HEARTBEAT_PRESET_RATIO = 0.30
HEARTBEAT_NEWS_RATIO = 0.35
HEARTBEAT_PERSONALIZED_RATIO = 0.35

# ─── 每日内容分享 ────────────────────────────────────────────────────────────

DAILY_SHARE_MIN = 1
DAILY_SHARE_MAX = 2
