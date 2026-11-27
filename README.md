# 语音控制电脑机器人

> 仓库定位：是用来做自媒体、网页编程、数据分析。

本项目是一个运行在 Windows 上的语音交互程序，机器人名称为“小爱同学”。程序通过麦克风接收中文语音指令，把语音转成文字，解析出用户意图后执行相应的电脑操作，最后用语音播报执行结果。

程序默认允许直接说出指令。使用者也可以加 `--wake-word` 参数启用唤醒词模式，此时需要先说“小爱同学”才能下达操作。唤醒词模式支持两种说法：使用者可以说“小爱同学 打开记事本”一次完成唤醒与指令，也可以先单独说“小爱同学”，听到回应后再说具体指令。

当自动断句导致短指令被截断时，使用者可以改用按键说话模式。该模式让用户按回车后说一句完整指令，程序录满固定秒数后再交给识别模型，不依赖自动断句。

## 已实现的功能

程序当前支持下列八类指令：

1. 打开 Windows 内置程序，例如记事本、计算器、画图、资源管理器、命令提示符和任务管理器。
2. 打开常用网站，例如百度、谷歌、哔哩哔哩、知乎和腾讯网。
3. 截取当前屏幕，并把图片保存到桌面的 `screenshots` 文件夹。
4. 控制主音量，包括调大、调小、设为指定百分比、静音和取消静音。
5. 把指定文字输入到当前焦点窗口。
6. 触发常用快捷键，例如复制、粘贴、保存、全选、撤销、搜索和运行。
7. 锁定屏幕。该操作需要语音二次确认，程序会等待用户说出“确认”后才会执行。
8. 基础对话，包括问候、查看帮助和退出程序。

## 安装步骤

项目需要 Python 3.10 或更高版本。请在项目根目录执行下列命令：

```bash
python -m pip install -r requirements.txt
```

依赖清单包含语音识别、语音合成、音频播放、鼠标键盘控制和系统音量控制所需的库。模型文件不包含在仓库中，首次使用时需要执行下面的命令下载到本地。脚本会从国内镜像获取约 237 MB 的 SenseVoice 模型文件，下载后保存在 `models/sensevoice-int8` 目录。

```bash
python download_model.py
```

## 使用方式

启动语音模式后，程序会持续监听麦克风：

```bash
python main.py
```

默认语音模式使用直录 VAD。程序先测量环境噪声底，再按自适应阈值等待用户开口，并在检测到连续静音后结束录音。使用者不需要按回车，也不需要卡准录音窗口。若需要回退到旧的自动断句通道，可以设置环境变量 `VOICE_BOT_STT_DIRECT=0`。

为提升连续对话的流畅度，直录器会复用同一个声卡实例与输入流，避免每轮监听重新初始化设备带来的延迟；噪声底取校准样本的高分位数，避免一次瞬时噪声抬高阈值导致正常说话始终达不到门限；程序启动时还会在后台预热本地识别模型，让首句指令无需等待加载。监听结果区分两种空情况：超时未检测到人声属于用户仍在思考，程序静默回到监听、不播报提示；只有采到声音却没识别出文字时才会提醒重说。这个区分可以打断此前播报回声触发误监听、进而反复提示“未听清”的循环。

在没有麦克风或不便发声的场景中，可以使用文本模式验证指令逻辑：

```bash
python main.py --text "打开记事本"
```

查看全部受支持指令，可以执行：

```bash
python main.py --list-commands
```

程序提供唤醒词开关，可以通过 `--wake-word` 参数启用：

```bash
python main.py --wake-word              # 唤醒词模式，需先说“小爱同学”
python main.py --text "小爱同学 截图" --wake-word   # 文本方式测试唤醒词
```

按键说话模式可以绕开自动断句，按回车后说一句完整指令即可：

```bash
python main.py --push-to-talk                         # 默认麦克风，每次录 4 秒
python main.py --push-to-talk --record-seconds 6       # 每次录 6 秒，避免说得慢时尾部被截断
python main.py --push-to-talk --mic-device 5          # 指定 5 号麦克风
python main.py --list-mics                            # 列出所有输入设备
VOICE_BOT_RECORD_SECONDS=6 python main.py --push-to-talk  # 通过环境变量设置默认录音时长
```

按键说话模式会在屏幕上显示本次录音的实际时长和缓冲区溢出次数。缓冲区溢出表示采集过程曾丢失数据，程序会用静音补齐并保持录音时长不变，同时提示本次音频可能不完整。

程序提供三种意图解析模式，可以通过 `--parser` 参数选择：

```bash
python main.py --parser auto     # 模型优先，失败时回退规则（默认）
python main.py --parser llm      # 仅使用大语言模型
python main.py --parser rule     # 仅使用关键词规则
```

加上 `--show-parser` 参数后，程序会在每条指令后显示实际采用的解析来源：

```bash
python main.py --text "把声音调小一点" --show-parser
```

## 大语言模型配置

程序通过环境变量读取模型连接参数。使用者需要先设置密钥，再启动程序：

```bash
# Windows PowerShell 示例
$env:VOICE_BOT_LLM_API_KEY = "你的密钥"
$env:VOICE_BOT_LLM_BASE_URL = "https://api.openai.com/v1"
$env:VOICE_BOT_LLM_MODEL = "gpt-4o-mini"
```

三个环境变量的含义如下：

| 变量名 | 作用 | 默认值 |
|--------|------|--------|
| `VOICE_BOT_LLM_API_KEY` | 服务商提供的 API 密钥 | 空 |
| `VOICE_BOT_LLM_BASE_URL` | 兼容接口的服务地址 | `https://api.openai.com/v1` |
| `VOICE_BOT_LLM_MODEL` | 模型 ID，需按服务商文档填写 | `gpt-4o-mini` |

任何实现 OpenAI 兼容 Chat Completions 接口的服务都可以通过修改 `VOICE_BOT_LLM_BASE_URL` 接入。程序向 `{BASE_URL}/chat/completions` 发送 `POST` 请求，并使用 `Authorization: Bearer` 头传递密钥。默认模型名仅作为示例，使用者应按所选服务商的文档填写准确的模型 ID。

未设置密钥时，程序自动使用关键词规则解析，不会发出模型请求。在 `auto` 模式下，模型调用失败、返回格式错误或输出越权动作时，程序也会回退到关键词规则。

模型输出只会被接受为动作白名单内的合法指令。程序会校验参数类型与数值范围，程序名、网站名和快捷键名必须出现在内置列表中。锁屏操作的敏感标志由代码决定，模型无法自行绕过二次确认。

## 项目结构

| 文件 | 职责 |
|------|------|
| `main.py` | 程序入口，负责命令行参数、主循环和语音交互流程 |
| `config.py` | 集中存放语言、录音时长、语音角色等可调参数 |
| `stt.py` | 语音识别，把麦克风输入转换为中文文本 |
| `mic.py` | 麦克风直录，按设备原生采样率读取原始音频 |
| `tts.py` | 语音合成，把反馈文本播报为中文语音 |
| `commands.py` | 关键词规则解析，作为模型不可用时的降级通道 |
| `llm.py` | 大语言模型意图识别，负责请求、解析与白名单校验 |
| `executor.py` | 操作执行，调用系统接口完成具体任务 |
| `requirements.txt` | 依赖清单 |

## 技术说明

语音识别部分默认使用本地部署的 SenseVoice int8 模型，该模型由阿里通义实验室研发，针对中文识别做过专门优化。在 FunASR 官方公布的 184 段中文测试集上，SenseVoice 的字错率为 8.01%，而 whisper.cpp small 为 22.12%。识别流程在 CPU 上完成，重采样、峰值归一化和文字转换全部在本机执行，不需要联网。默认语音模式和按键说话模式都改用 `mic.py` 中的直录器，通过 PyAudio 按设备原生采样率读取完整音频；默认模式另加自适应静音检测，按键模式则按固定秒数整段录音。两种方式都避免自动断句截断短指令。SpeechRecognition 只保留为旧通道，供环境变量 `VOICE_BOT_STT_DIRECT=0` 回退使用。使用者可以把环境变量 `VOICE_BOT_STT_ENGINE` 设为 `online`，切换回 Google Web Speech 在线识别接口。本地识别的输出会统一转为简体中文，并对同音误识别做关键词纠正。语音合成部分使用 edge-tts 生成中文语音，再由 pygame 播放生成的临时音频文件。电脑操作部分使用 PyAutoGUI 处理鼠标、键盘与截图，使用 pycaw 读取和修改 Windows 主音量。意图识别部分在配置密钥后改用大语言模型，请求格式遵循 Chat Completions 接口规范，请求体包含 `model`、`messages`、`temperature` 与 `response_format` 字段，响应内容从 `choices[0].message.content` 读取。大语言模型模块使用标准库的 `urllib.request` 发起请求，因此接入该功能不需要安装额外依赖。

## 已知限制

下列限制来自相关服务的公开工作方式，属于实际使用时需要留意的客观条件：

1. 本地语音识别不需要联网，但识别结果仍受发音清晰度、麦克风距离和环境噪声影响；繁简转换与同音词纠正只覆盖已配置的常见用词，不保证覆盖所有表达。语音合成仍然依赖 edge-tts 的联网服务，断网时无法播报反馈语。
2. 语音合成依赖微软 Edge 的在线语音服务，离线环境无法生成语音。
3. 识别准确率会受到麦克风质量、环境噪声和发音清晰度的影响。
4. 音量控制功能依赖 Windows 音频设备，没有可用音频设备时会返回错误提示。
5. 关键词规则解析器只能识别固定表达方式，模型模式可以缓解这一限制。
6. 大语言模型识别需要用户自行提供密钥，调用是否产生费用取决于服务商的计费规则。
7. 大语言模型只输出动作分类，不会扩展程序本身的操作能力；白名单之外的操作仍然无法执行。
8. 按键说话模式按固定秒数录音，使用者需要在提示音之后立即说出完整指令；当前麦克风没有采集到人声时，屏幕会显示峰值并提示更换设备。

## 参考资料（MLA 格式）

- "SpeechRecognition 3.17.0." *PyPI*, Python Software Foundation, pypi.org/project/SpeechRecognition/. Accessed 26 Nov. 2026.
- "edge-tts 7.3.1." *PyPI*, Python Software Foundation, pypi.org/project/edge-tts/. Accessed 26 Nov. 2026.
- "PyAutoGUI 0.9.54." *PyPI*, Python Software Foundation, pypi.org/project/PyAutoGUI/. Accessed 26 Nov. 2026.
- "pycaw." *PyPI*, Python Software Foundation, pypi.org/project/pycaw/. Accessed 26 Nov. 2026.
- "PyAudio 0.2.14." *PyPI*, Python Software Foundation, pypi.org/project/PyAudio/. Accessed 26 Nov. 2026.
- "OpenAI API Specification." *GitHub*, OpenAI, raw.githubusercontent.com/openai/openai-openapi/master/openapi.yaml. Accessed 26 Nov. 2026.
