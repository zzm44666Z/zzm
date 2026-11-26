"""语音识别模块。

本模块把麦克风采集到的声音转换为中文文本，底层使用 SpeechRecognition
库提供的 Google Web Speech 公开识别接口。
"""

import speech_recognition as sr

from config import LANGUAGE, LISTEN_TIMEOUT, PHRASE_TIME_LIMIT


class SpeechRecognizer:
    """封装录音与环境噪声校准的完整流程。"""

    def __init__(self, language=LANGUAGE):
        """初始化识别器并设置识别语言。"""
        self.language = language
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self._calibrated = False

    def _calibrate(self, source):
        """在首次录音前根据环境噪声校准麦克风灵敏度。"""
        if not self._calibrated:
            self.recognizer.adjust_for_ambient_noise(source, duration=1)
            self._calibrated = True

    def listen_once(self):
        """阻塞式监听一次，返回识别到的中文文本。

        当没有检测到语音或听不清时返回 None；当识别服务出错时抛出 RuntimeError。
        """
        try:
            with sr.Microphone() as source:
                self._calibrate(source)
                audio = self.recognizer.listen(
                    source,
                    timeout=LISTEN_TIMEOUT,
                    phrase_time_limit=PHRASE_TIME_LIMIT,
                )
        except sr.WaitTimeoutError:
            return None

        try:
            text = self.recognizer.recognize_google(audio, language=self.language)
            return text.strip()
        except sr.UnknownValueError:
            return None
        except sr.RequestError as exc:
            raise RuntimeError(f"语音识别服务请求失败：{exc}") from exc
