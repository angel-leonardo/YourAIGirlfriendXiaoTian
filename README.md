# AI 女友聊天助手

一个基于 PyQt5 的桌面聊天程序，让 AI 成为你的女朋友。

## 功能

- 模拟女朋友语气，温柔体贴地与你聊天
- 自动保存聊天记录到 `chat_history.txt`
- 自动提取你的偏好、习惯等信息到 `memories.txt`，让 AI "记住"你
- 支持所有 OpenAI 兼容的 API（OpenAI、DeepSeek、SiliconFlow 等）
- 精美的 PyQt5 界面，圆角气泡设计
- 聊天背景自定义：纯色 / 导入图片 / AI 一键生成（INS风、iPhone真人美女风）
- 异步回复、引用回复、消息拆分、心跳话题、睡眠模式等丰富功能

## 快速开始

### 1. 配置 API

编辑 `config.txt` 文件，填入你的 API 信息：

```
api_key=你的API密钥
api_base=API地址
model=模型名称
```

**常用 API 配置示例：**

| 服务商 | api_base | 示例 model |
|--------|----------|------------|
| OpenAI | https://api.openai.com/v1 | gpt-4o-mini |
| DeepSeek | https://api.deepseek.com/v1 | deepseek-chat |
| SiliconFlow | https://api.siliconflow.cn/v1 | Pro/deepseek-ai/DeepSeek-V3 |
| 其他兼容 OpenAI 格式的 API | 填写对应的 base URL | 填写对应的模型名 |

### 2. 运行程序

**方式一：直接运行 exe**

双击 `dist/AI_Girlfriend.exe` 即可运行。

**方式二：从源码运行**

```bash
pip install openai Pillow PyQt5
python main.py
```

### 3. 开始聊天

在输入框中输入文字，按回车或点击"发送"按钮即可。

## 文件说明

| 文件 | 说明 |
|------|------|
| `config.txt` | API 配置文件，首次使用前需编辑 |
| `girlfriend.py` | 主程序源码 |
| `chat_history.txt` | 聊天记录（自动生成） |
| `memories.txt` | 长期记忆（自动提取生成） |
| `current_memory.txt` | 当前加载的记忆（自动生成，每次启动自动读取） |
| `build.py` | 打包脚本 |
| `README.md` | 本文件 |

## 打包为 exe

```bash
python build.py
```

打包完成后，exe 文件位于 `dist/AI_Girlfriend.exe`。

## 注意事项

- 请妥善保管 `config.txt` 中的 API Key，不要分享给他人
- `memories.txt` 和 `chat_history.txt` 可以手动编辑或删除后重新生成
- 程序会保留最近 20 条对话在上下文中，更早的内容通过记忆文件提供
