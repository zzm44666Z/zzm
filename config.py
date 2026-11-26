"""全局配置模块。

本模块集中存放语音控制机器人的可调参数，便于后续统一修改。
"""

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
