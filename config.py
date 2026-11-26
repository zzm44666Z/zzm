"""全局配置模块。

本模块集中存放语音控制机器人的可调参数，便于后续统一修改。
"""

import os

# 语音识别语言代码：zh-CN 表示普通话。
LANGUAGE = "zh-CN"

# 单次录音等待用户开口的最长秒数。
LISTEN_TIMEOUT = 12

# 单句语音的最长秒数，超时后自动结束录音。
PHRASE_TIME_LIMIT = 6

# edge-tts 提供的中文女声名称（公开可用的语音标识）。
TTS_VOICE = "zh-CN-XiaoxiaoNeural"

# 语速调整值，"+0%" 表示原速。
TTS_RATE = "+0%"

# 危险操作是否需要语音二次确认。
CONFIRM_DANGEROUS = True

# 机器人的名称，既作为播报时的自称，也作为唤醒词。
BOT_NAME = "小爱同学"

# 是否默认启用唤醒词模式。开启后需要先说“小爱同学”机器人才响应。
WAKE_WORD_ENABLED = False

# 是否启用大语言模型意图识别。关闭后程序只使用关键词规则解析。
LLM_ENABLED = True

# 大语言模型的连接参数。密钥和服务地址通过环境变量提供，避免写死在代码中。
LLM_API_KEY = os.getenv("VOICE_BOT_LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("VOICE_BOT_LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("VOICE_BOT_LLM_MODEL", "gpt-4o-mini")

# 单次模型请求的最长等待秒数，以及输出随机程度。
LLM_TIMEOUT = 15
LLM_TEMPERATURE = 0.0
