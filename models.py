"""
models.py - 统一 API 客户端管理
管理三种模型的调用：聊天、视觉识别、图片生成
"""
import os
import re
import base64
import time
import json
from datetime import datetime

import openai
import requests

from config import APP_DIR, IMAGES_DIR


class ModelManager:
    """管理聊天/视觉/图片生成三种模型的 OpenAI 兼容客户端"""

    def __init__(self, config):
        """
        config 字段:
            api_key, api_base, model - 聊天模型
            vision_model - 视觉识别模型（如 qwen-vl-plus）
            image_gen_model - 图片生成模型（如 wanx2.1-t2i-turbo）
        """
        self.api_key = config["api_key"]
        self.api_base = config.get("api_base", "https://api.openai.com/v1")
        self.chat_model = config.get("model", "gpt-3.5-turbo")
        self.vision_model = config.get("vision_model", "qwen-vl-plus")
        self.image_gen_model = config.get("image_gen_model", "wanx2.1-t2i-turbo")

        self.client = openai.OpenAI(
            api_key=self.api_key,
            base_url=self.api_base,
        )

    # ─── 聊天 ───────────────────────────────────────────────────────

    def chat(self, messages, **kwargs):
        """普通聊天调用"""
        resp = self.client.chat.completions.create(
            model=self.chat_model,
            messages=messages,
            **kwargs,
        )
        return resp.choices[0].message.content.strip()

    # ─── 联网搜索聊天 ───────────────────────────────────────────────

    def chat_with_search(self, messages, **kwargs):
        """带联网搜索的聊天（用于心跳话题生成）
        使用 DashScope 的 enable_search 参数"""
        resp = self.client.chat.completions.create(
            model=self.chat_model,
            messages=messages,
            extra_body={"enable_search": True},
            **kwargs,
        )
        return resp.choices[0].message.content.strip()

    # ─── 视觉识别 ───────────────────────────────────────────────────

    def vision_analyze(self, image_path, prompt="请描述这张图片的内容"):
        """调用视觉模型分析图片内容。
        image_path: 图片文件的绝对路径
        返回: 图片描述文字"""
        # 读取图片并编码为 base64
        with open(image_path, "rb") as f:
            img_data = f.read()
        b64 = base64.b64encode(img_data).decode("utf-8")

        # 推断 MIME 类型
        ext = os.path.splitext(image_path)[1].lower()
        mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                    ".png": "image/png", ".gif": "image/gif",
                    ".webp": "image/webp"}
        mime = mime_map.get(ext, "image/jpeg")
        data_uri = f"data:{mime};base64,{b64}"

        # DashScope qwen-vl 兼容 OpenAI vision 格式
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_uri}},
                    {"type": "text", "text": prompt},
                ],
            }
        ]

        resp = self.client.chat.completions.create(
            model=self.vision_model,
            messages=messages,
            max_tokens=500,
        )
        return resp.choices[0].message.content.strip()

    # ─── 图片生成 ───────────────────────────────────────────────────

    def generate_image(self, prompt):
        """调用图片生成模型生成图片。
        DashScope wanx 系列使用异步任务模式。
        返回: 保存后的图片相对路径（相对 APP_DIR），失败返回 None"""
        try:
            # DashScope 图片生成使用专用 API 端点
            # 基础URL: https://dashscope.aliyuncs.com/compatible-mode/v1
            # 图片生成: https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis

            # 提取DashScope的基础域名
            if "dashscope" in self.api_base:
                # DashScope 专用端点
                submit_url = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis"
                poll_base = "https://dashscope.aliyuncs.com/api/v1/tasks"
            else:
                # OpenAI 兼容模式
                submit_url = f"{self.api_base}/images/generations"
                poll_base = f"{self.api_base}/tasks"

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "X-DashScope-Async": "enable",
            }
            payload = {
                "model": self.image_gen_model,
                "input": {
                    "prompt": prompt,
                },
                "parameters": {
                    "size": "1024*1024",
                    "n": 1,
                },
            }
            resp = requests.post(submit_url, headers=headers, json=payload, timeout=30)
            result = resp.json()

            # 检查是否有错误
            if "code" in result:
                return None

            # 检查是否直接返回了图片 URL（某些模型可能同步返回）
            if "output" in result and "results" in result["output"]:
                img_url = result["output"]["results"][0].get("url")
                if img_url:
                    return self._download_image(img_url)

            # 异步模式：获取 task_id
            task_id = result.get("output", {}).get("task_id")
            if not task_id:
                # 尝试兼容 OpenAI 格式
                if "data" in result and len(result["data"]) > 0:
                    img_url = result["data"][0].get("url")
                    if img_url:
                        return self._download_image(img_url)
                return None

            # 第二步：轮询任务状态
            poll_url = f"{poll_base}/{task_id}"
            poll_headers = {"Authorization": f"Bearer {self.api_key}"}

            for _ in range(60):  # 最多等待 60 次（约 2 分钟）
                time.sleep(2)
                poll_resp = requests.get(poll_url, headers=poll_headers, timeout=15)
                poll_result = poll_resp.json()
                status = poll_result.get("output", {}).get("task_status", "")

                if status == "SUCCEEDED":
                    results = poll_result["output"].get("results", [])
                    if results:
                        img_url = results[0].get("url")
                        if img_url:
                            return self._download_image(img_url)
                    return None
                elif status == "FAILED":
                    return None
                # PENDING / RUNNING → 继续等待

            return None
        except Exception:
            return None

    def _download_image(self, url):
        """下载图片到 images/ 目录，返回相对路径"""
        try:
            resp = requests.get(url, timeout=30)
            if resp.status_code == 200:
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                ext = ".png"
                content_type = resp.headers.get("content-type", "")
                if "jpeg" in content_type or "jpg" in content_type:
                    ext = ".jpg"
                elif "webp" in content_type:
                    ext = ".webp"
                elif "gif" in content_type:
                    ext = ".gif"

                filename = f"ai_{ts}{ext}"
                filepath = os.path.join(IMAGES_DIR, filename)
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                # 返回相对路径
                return os.path.relpath(filepath, APP_DIR)
        except Exception:
            return None
        return None
