# AI 女友聊天助手

一个基于 tkinter 的桌面聊天程序，让 AI 成为你的女朋友。

## 功能

- 模拟女朋友语气，温柔体贴地与你聊天
- 自动保存聊天记录到 `chat_history.txt`
- 自动提取你的偏好、习惯等信息到 `memories.txt`，让 AI "记住"你
- 支持所有 OpenAI 兼容的 API（OpenAI、DeepSeek、SiliconFlow 等）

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

安装与运行目前一致打包为脚本文件

#### 使用安装与运行脚本

运行`install.bat`会检查系统是否有conda或系统python，若有将直接解决环境，然后直接运行`run.bat`即可

#### 手动

查一下代码，用python手动解决一下环境即可，就一个OpenAI的库

### 3. 开始聊天

在输入框中输入文字，按回车或点击"发送"按钮即可。

## 文件说明

| 文件 | 说明 |
|------|------|
| `config.txt` | API 配置文件，首次使用前需编辑 |
| `CHANGELOG.md` | 更新日志 |
| `girlfriend.py` | 主程序源码 |
| `settings,ini` | 保留系统设置，请在UI中修改 |
| `chat_history.txt` | 聊天记录（自动生成） |
| `memories.txt` | 长期记忆（自动提取生成） |
| `current_memory.txt` | 当前加载的记忆（自动生成，每次启动自动读取） |
| `install.bat` | 安装环境脚本 |
| `run.bat` | python运行脚本 |
| `README.md` | 本文件 |

## 注意事项

- 请妥善保管 `config.txt` 中的 API Key，不要分享给他人
- `memories.txt` 和 `chat_history.txt` 可以手动编辑或删除后重新生成
