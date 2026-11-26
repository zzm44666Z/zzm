"""全局配置模块。

本模块集中存放语音控制机器人的可调参数，便于后续统一修改。
"""

import os

# 语音识别语言代码：zh-CN 表示普通话。
LANGUAGE = "zh-CN"

# 语音识别后端：local 表示本地离线识别，online 表示在线识别接口。
# 默认使用 local，因为在线接口需要可访问境外服务。
STT_ENGINE = os.getenv("VOICE_BOT_STT_ENGINE", "local")

# 默认是否使用直录加自研静音检测。关闭后回退到 SpeechRecognition 的自动断句。
STT_DIRECT_DEFAULT = os.getenv("VOICE_BOT_STT_DIRECT", "1") == "1"

# 本地识别模型目录，指向项目内的 SenseVoice int8 模型。
_MODEL_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "models", "sensevoice-int8"
)
STT_MODEL_PATH = os.path.join(_MODEL_DIR, "model.int8.onnx")
STT_TOKENS_PATH = os.path.join(_MODEL_DIR, "tokens.txt")
STT_NUM_THREADS = 2

# 简体中文提示词，引导模型输出简体并优先匹配本项目支持的指令用词。
STT_INITIAL_PROMPT = (
    "简体中文普通话语音指令：小爱同学，打开记事本，打开计算器，打开百度，"
    "截图，音量调大，音量调小，静音，你好，帮助，退出。"
)

# 小模型在同音词上的常见误识别纠错，键为误识别片段，值为正确用词。
STT_CORRECTIONS = {
    "小爱同鲜": "小爱同学",
    "小爱同学": "小爱同学",
    "同鲜": "同学",
    "機示本": "记事本",
    "机示本": "记事本",
    "飾本": "事本",
}

# 检查本地识别依赖是否已经安装。
try:
    import sherpa_onnx  # noqa: F401

    STT_LOCAL_AVAILABLE = True
except ImportError:
    STT_LOCAL_AVAILABLE = False

# 繁体转简体的转换器，用于规范化本地模型的输出。
try:
    from opencc import OpenCC

    STT_CHINESE_CONVERTER = OpenCC("t2s")
except ImportError:
    STT_CHINESE_CONVERTER = None

# 单次录音等待用户开口的最长秒数。
LISTEN_TIMEOUT = 12

# 单句语音的最长秒数，超时后自动结束录音。
PHRASE_TIME_LIMIT = 6


def _optional_int(value):
    """把环境变量转换为整数；空值或非数字返回 None。"""
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


# 麦克风设备索引。None 表示系统默认设备，用户可通过环境变量指定其他设备。
MIC_DEVICE_INDEX = _optional_int(os.getenv("VOICE_BOT_MIC_DEVICE"))

# 按键说话模式下每次录制的秒数。整段录音交给识别器，避免自动断句截断短指令。
PUSH_TO_TALK_SECONDS = float(os.getenv("VOICE_BOT_RECORD_SECONDS", "4"))

# 判定“采到声音”的最小峰值；低于该值意味着当前设备可能没有采集到人声。
MIC_MIN_PEAK = int(os.getenv("VOICE_BOT_MIC_MIN_PEAK", "300"))

# 直录 VAD 的预缓冲时长、静音结束时长和噪声底校准时长，单位为秒。
MIC_PREROLL_SECONDS = float(os.getenv("VOICE_BOT_MIC_PREROLL", "0.3"))
MIC_SILENCE_SECONDS = float(os.getenv("VOICE_BOT_MIC_SILENCE", "0.6"))
MIC_NOISE_CALIBRATION_SECONDS = float(os.getenv("VOICE_BOT_MIC_CALIBRATION", "0.4"))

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
