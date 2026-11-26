# 语音控制电脑机器人

本项目是一个运行在 Windows 上的语音交互程序。程序通过麦克风接收中文语音指令，把语音转成文字，解析出用户意图后执行相应的电脑操作，最后用语音播报执行结果。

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

依赖清单包含语音识别、语音合成、音频播放、鼠标键盘控制和系统音量控制所需的库。

## 使用方式

启动语音模式后，程序会持续监听麦克风：

```bash
python main.py
```

在没有麦克风或不便发声的场景中，可以使用文本模式验证指令逻辑：

```bash
python main.py --text "打开记事本"
```

查看全部受支持指令，可以执行：

```bash
python main.py --list-commands
```

## 项目结构

| 文件 | 职责 |
|------|------|
| `main.py` | 程序入口，负责命令行参数、主循环和语音交互流程 |
| `config.py` | 集中存放语言、录音时长、语音角色等可调参数 |
| `stt.py` | 语音识别，把麦克风输入转换为中文文本 |
| `tts.py` | 语音合成，把反馈文本播报为中文语音 |
| `commands.py` | 指令解析，把自然语言匹配为结构化动作 |
| `executor.py` | 操作执行，调用系统接口完成具体任务 |
| `requirements.txt` | 依赖清单 |

## 技术说明

语音识别部分使用 SpeechRecognition 库调用 Google Web Speech 的公开识别接口，并把识别语言设置为 `zh-CN`。语音合成部分使用 edge-tts 生成中文语音，再由 pygame 播放生成的临时音频文件。电脑操作部分使用 PyAutoGUI 处理鼠标、键盘与截图，使用 pycaw 读取和修改 Windows 主音量。

## 已知限制

下列限制来自相关服务的公开工作方式，属于实际使用时需要留意的客观条件：

1. 语音识别依赖联网服务，录音数据需要发送到 Google 的识别接口，离线环境无法完成识别。
2. 语音合成依赖微软 Edge 的在线语音服务，离线环境无法生成语音。
3. 识别准确率会受到麦克风质量、环境噪声和发音清晰度的影响。
4. 音量控制功能依赖 Windows 音频设备，没有可用音频设备时会返回错误提示。
5. 当前版本采用关键词规则解析指令，只能识别“已实现的功能”中列出的表达方式。

## 参考资料（MLA 格式）

- "SpeechRecognition 3.17.0." *PyPI*, Python Software Foundation, pypi.org/project/SpeechRecognition/. Accessed 26 Nov. 2026.
- "edge-tts 7.3.1." *PyPI*, Python Software Foundation, pypi.org/project/edge-tts/. Accessed 26 Nov. 2026.
- "PyAutoGUI 0.9.54." *PyPI*, Python Software Foundation, pypi.org/project/PyAutoGUI/. Accessed 26 Nov. 2026.
- "pycaw." *PyPI*, Python Software Foundation, pypi.org/project/pycaw/. Accessed 26 Nov. 2026.
- "PyAudio 0.2.14." *PyPI*, Python Software Foundation, pypi.org/project/PyAudio/. Accessed 26 Nov. 2026.
