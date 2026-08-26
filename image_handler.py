"""
image_handler.py - 图片处理
图片保存、视觉识别、图片生成、背景生成
"""
import os
import shutil
from datetime import datetime

from config import APP_DIR, IMAGES_DIR, BACKGROUND_DIR


class ImageHandler:
    """图片处理管理器"""

    # v0.6: 背景生成预设提示词
    BG_PROMPT_INS = (
        "cute ins style aesthetic background, soft pastel colors, dreamy atmosphere, "
        "minimalist design, cozy vibes, warm lighting, high quality, "
        "4k wallpaper, no text, no watermark, clean composition"
    )

    BG_PROMPT_GIRL = (
        "beautiful young asian girl, natural photography style, soft lighting, "
        "casual outfit, gentle smile, looking at camera, high quality portrait, "
        "professional photography, 85mm lens, shallow depth of field, "
        "realistic skin texture, perfect anatomy, correct proportions, "
        "no distortion, no extra fingers, no deformed features, "
        "4k, ultra detailed, photorealistic"
    )

    def __init__(self, model_manager):
        self.model_manager = model_manager

    def save_user_image(self, file_path):
        """将用户选择的图片复制到 images/ 目录。
        返回: 相对路径（相对 APP_DIR）"""
        try:
            ext = os.path.splitext(file_path)[1].lower()
            if ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
                ext = ".png"
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"user_{ts}{ext}"
            dest = os.path.join(IMAGES_DIR, filename)
            shutil.copy2(file_path, dest)
            return os.path.relpath(dest, APP_DIR)
        except Exception:
            return None

    def analyze_image(self, image_path, context=""):
        """调用视觉模型分析图片内容。
        image_path: 图片的相对路径或绝对路径
        context: 可选的对话上下文
        返回: 图片描述文字"""
        # 构建绝对路径
        if not os.path.isabs(image_path):
            abs_path = os.path.join(APP_DIR, image_path)
            # 兼容旧路径：images/xxx → data/images/xxx
            if not os.path.exists(abs_path):
                from config import DATA_DIR
                fallback = os.path.join(DATA_DIR, image_path)
                if os.path.exists(fallback):
                    abs_path = fallback
        else:
            abs_path = image_path

        if not os.path.exists(abs_path):
            return "抱歉，我找不到这张图片呢"

        prompt = "请描述这张图片的内容，用自然口语化的方式，像跟男朋友聊天一样。"
        if context:
            prompt += f"\n对话上下文：{context}"

        try:
            return self.model_manager.vision_analyze(abs_path, prompt)
        except Exception as e:
            return f"图片识别出了点问题：{str(e)[:50]}"

    def generate_and_save(self, prompt):
        """调用图片生成模型，保存到 images/ 目录。
        返回: 相对路径，失败返回 None"""
        try:
            return self.model_manager.generate_image(prompt)
        except Exception:
            return None

    def get_absolute_path(self, relative_path):
        """将相对路径转为绝对路径。
        兼容旧路径：如果 images/xxx 不存在，尝试 data/images/xxx"""
        if os.path.isabs(relative_path):
            return relative_path
        abs_path = os.path.join(APP_DIR, relative_path)
        if not os.path.exists(abs_path):
            # 旧聊天记录中的 images/xxx → 尝试 data/images/xxx
            from config import DATA_DIR
            fallback = os.path.join(DATA_DIR, relative_path)
            if os.path.exists(fallback):
                return fallback
        return abs_path

    def image_exists(self, path):
        """检查图片文件是否存在"""
        abs_path = self.get_absolute_path(path)
        return os.path.exists(abs_path)


def load_image_for_display(relative_path, max_size=(200, 200)):
    """加载图片用于 UI 显示，返回缩放后的 PIL Image。
    用于在聊天气泡中显示缩略图。"""
    try:
        from PIL import Image
        if os.path.isabs(relative_path):
            abs_path = relative_path
        else:
            abs_path = os.path.join(APP_DIR, relative_path)
            # 兼容旧路径：images/xxx → data/images/xxx
            if not os.path.exists(abs_path):
                from config import DATA_DIR
                fallback = os.path.join(DATA_DIR, relative_path)
                if os.path.exists(fallback):
                    abs_path = fallback
        if not os.path.exists(abs_path):
            return None
        img = Image.open(abs_path)
        img.thumbnail(max_size)
        return img
    except Exception:
        return None


def generate_background(style, model_manager):
    """生成背景图片并保存到 backgrounds/ 目录。（已禁用）
    tkinter 不支持 frame 透明背景，图片背景无法正确显示。"""
    return None
