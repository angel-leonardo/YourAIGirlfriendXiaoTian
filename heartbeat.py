"""
heartbeat.py - 智能心跳管理器（v0.8 增强）
管理心跳话题生成：剧本生活分享 / 预设 / 新闻热点 / 个性化
+ 每日内容分享
v0.8: 小甜更主动，会按剧本分享自己的日常
"""
import random
import threading
from datetime import datetime, date

from config import HEARTBEAT_TOPICS
from memory import load_memories
from web_search import search_trending_topics, search_content_to_share
from script_manager import get_or_generate_script, get_shareable_life_event


class HeartbeatManager:
    """心跳话题管理器，支持四种话题来源 + 每日内容分享"""

    def __init__(self, model_manager, settings):
        self.model_manager = model_manager
        self.settings = settings
        self.today_share_count = 0
        self.last_share_date = None
        self.script_data = None  # 缓存的7天剧本

    # ─── 话题生成 ────────────────────────────────────────────────

    def generate_topic(self):
        """生成一个心跳话题。
        v0.8: 优先尝试从剧本分享自己的生活，然后才是 preset/news/personalized。
        返回: {"type": "script"/"preset"/"news"/"personalized",
               "content": str, "link": str|None}"""

        # 1. 尝试剧本分享（概率从 settings 读取，默认 40%）
        try:
            script_ratio = int(self.settings.get("script_share_ratio", "40")) / 100.0
        except (ValueError, TypeError):
            script_ratio = 0.40

        if random.random() < script_ratio:
            script_event = self._try_script_share()
            if script_event:
                return script_event

        # 2. 读取比例设置
        try:
            preset_ratio = int(self.settings.get("heartbeat_preset_ratio", "30")) / 100.0
            news_ratio = int(self.settings.get("heartbeat_news_ratio", "35")) / 100.0
        except (ValueError, TypeError):
            preset_ratio, news_ratio = 0.30, 0.35
        personalized_ratio = max(0, 1.0 - preset_ratio - news_ratio)

        r = random.random()
        if r < preset_ratio:
            return {
                "type": "preset",
                "content": random.choice(HEARTBEAT_TOPICS),
                "link": None,
            }
        elif r < preset_ratio + news_ratio:
            return self._generate_news_topic()
        else:
            return self._generate_personalized_topic()

    # ─── 剧本生活分享 ─────────────────────────────────────────────

    def _try_script_share(self):
        """尝试从剧本中分享一条生活事件。
        返回: {"type": "script", "content": str, "link": None} 或 None。"""
        try:
            # 确保有剧本
            if not self.script_data:
                self.script_data = get_or_generate_script(
                    self.model_manager, self.settings
                )

            event = get_shareable_life_event(self.script_data)
            if event:
                return {
                    "type": "script",
                    "content": event,
                    "link": None,
                }
        except Exception:
            pass
        return None

    def ensure_script(self):
        """确保剧本已生成（在后台线程中调用，用于启动时预热）。"""
        if not self.script_data:
            try:
                self.script_data = get_or_generate_script(
                    self.model_manager, self.settings
                )
            except Exception:
                pass

    def invalidate_script(self):
        """清除剧本缓存（身份变更时调用）。"""
        self.script_data = None

    # ─── 新闻话题（v0.8：更自然）─────────────────────────────────

    def _generate_news_topic(self):
        """使用联网搜索获取当前热点，生成话题。
        v0.8: 话题更像随口一提，不要像新闻播报。"""
        try:
            memories = load_memories()
            result = search_trending_topics(self.model_manager, memories)
            if result and result.get("content"):
                # 让 LLM 把新闻话题改写成更自然的口吻
                rewrite = self._naturalize_topic(result["content"])
                return {
                    "type": "news",
                    "content": rewrite or result["content"],
                    "link": result.get("link"),
                }
        except Exception:
            pass
        return {
            "type": "preset",
            "content": random.choice(HEARTBEAT_TOPICS),
            "link": None,
        }

    # ─── 个性化话题（v0.8：更自然）───────────────────────────────

    def _generate_personalized_topic(self):
        """基于用户记忆生成个性化话题。
        v0.8: 不要'关心身体'型，要'随口分享/好奇/八卦'型。"""
        try:
            memories = load_memories()
            prompt = (
                "你是小甜，一个活泼的女大学生。现在你很久没跟男朋友说话了，想主动发一条消息。\n"
                "请基于你记住的关于他的信息，想一条自然的消息发给他。\n\n"
                "要求：\n"
                "1. 不要嘘寒问暖（不要问'吃了吗''睡了吗''注意身体'这种）\n"
                "2. 可以是：突然想到他、好奇一个问题、分享自己的事、吐槽、搞笑\n"
                "3. 像真实情侣发消息一样自然，不要太刻意\n"
                "4. 20字以内\n"
                "5. 只输出消息内容，不要解释\n\n"
                f"你记住的信息：\n{memories if memories else '暂无记录'}"
            )
            topic = self.model_manager.chat(
                messages=[
                    {"role": "system", "content": "你是小甜，一个活泼有个性的女朋友。"},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=60,
                temperature=0.9,
            )
            if topic:
                return {"type": "personalized", "content": topic.strip(), "link": None}
        except Exception:
            pass
        return {
            "type": "preset",
            "content": random.choice(HEARTBEAT_TOPICS),
            "link": None,
        }

    # ─── 自然化改写（让话题更像随口聊天）─────────────────────────

    def _naturalize_topic(self, topic_text):
        """把新闻/生成的话题改写得更自然、更口语化。"""
        try:
            prompt = (
                "你是小甜，跟男朋友聊天。请把以下话题用你自己的口吻说出来。\n"
                "要求：\n"
                "1. 像随口一提，不要像新闻播报\n"
                "2. 可以加一点自己的感受或吐槽\n"
                "3. 20字以内，口语化\n"
                "4. 只输出改写后的消息\n\n"
                f"话题：{topic_text}"
            )
            result = self.model_manager.chat(
                messages=[
                    {"role": "system", "content": "你是小甜。说话自然、简短、口语化。"},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=50,
                temperature=0.85,
            )
            if result:
                return result.strip()
        except Exception:
            pass
        return None

    # ─── 每日内容分享 ────────────────────────────────────────────

    def should_share_today(self):
        """判断今天是否还需要分享内容"""
        enabled = self.settings.get("daily_share_enabled", "true").lower() == "true"
        if not enabled:
            return False

        try:
            max_shares = int(self.settings.get("daily_share_max", "2"))
        except (ValueError, TypeError):
            max_shares = 2

        today = date.today()
        if self.last_share_date != today:
            self.today_share_count = 0
            self.last_share_date = today

        return self.today_share_count < max_shares

    def generate_share_content(self):
        """生成要分享的内容。
        返回: {"type": "image"/"link", ...}
        在后台线程中调用。"""
        try:
            memories = load_memories()

            if random.random() < 0.5:
                return self._generate_image_share(memories)
            else:
                return self._generate_link_share(memories)
        except Exception:
            return None

    def _generate_image_share(self, memories):
        """生成图片分享内容"""
        prompt = (
            "你是小甜。请结合以下用户信息，想一个有趣的图片场景来分享给男朋友。"
            "可以是一张可爱的动物、美丽的风景、搞笑的表情包场景等。\n"
            "只回复一句简短的图片描述（用于生成图片），15字以内。\n\n"
            f"用户信息：\n{memories if memories else '暂无'}"
        )
        try:
            img_prompt = self.model_manager.chat(
                messages=[
                    {"role": "system", "content": "你是小甜，一个活泼可爱的女朋友。"},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=50,
                temperature=0.9,
            )
            if img_prompt:
                return {
                    "type": "image",
                    "content_type": "generated",
                    "prompt": img_prompt,
                    "url": None,
                    "description": img_prompt,
                    "image_path": None,
                }
        except Exception:
            pass
        return self._generate_link_share(memories)

    def _generate_link_share(self, memories):
        """生成链接分享内容（B站/知乎）"""
        content_type = random.choice(["bilibili", "zhihu", "mixed"])
        result = search_content_to_share(self.model_manager, memories, content_type)

        if result and result.get("url"):
            self.today_share_count += 1
            return {
                "type": "link",
                "content_type": result.get("type", "general"),
                "url": result["url"],
                "description": result.get("description", "看看这个！"),
                "image_path": None,
            }

        return None

    def record_share(self):
        """记录一次分享（用于计数）"""
        today = date.today()
        if self.last_share_date != today:
            self.today_share_count = 0
            self.last_share_date = today
        self.today_share_count += 1
