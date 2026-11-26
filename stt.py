"""语音识别模块。

本模块把麦克风采集到的声音转换为中文文本。默认使用本地部署的
faster-whisper 模型完成离线识别，识别过程不依赖外部网络。使用者也可以
把识别后端切换为在线接口，作为本地模型不可用时的备选方案。
"""

import speech_recognition as sr

import config


class SpeechRecognizer:
    """封装录音、环境噪声校准与语音转文字的完整流程。"""

    def __init__(self, engine=None):
        """初始化识别器；本地模型采用懒加载，避免拖慢程序启动。"""
        self.engine = config.STT_ENGINE if engine is None else engine
        self.language = config.LANGUAGE
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self._calibrated = False
        self._model = None

    def _get_local_model(self):
        """按需加载本地 faster-whisper 模型，并缓存实例供后续识别复用。"""
        if self._model is None:
            if not config.STT_LOCAL_AVAILABLE:
                raise RuntimeError(
                    "本地识别依赖缺失，请先安装 faster-whisper 并下载模型文件。"
                )
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                config.STT_MODEL_PATH,
                device=config.STT_DEVICE,
                compute_type=config.STT_COMPUTE_TYPE,
            )
        return self._model

    def _calibrate(self, source):
        """在首次录音前根据环境噪声校准麦克风灵敏度。"""
        if not self._calibrated:
            self.recognizer.adjust_for_ambient_noise(source, duration=1)
            self._calibrated = True

    def _record(self):
        """录制一次语音，超时或未检测到声音时返回 None。"""
        try:
            with sr.Microphone() as source:
                self._calibrate(source)
                return self.recognizer.listen(
                    source,
                    timeout=config.LISTEN_TIMEOUT,
                    phrase_time_limit=config.PHRASE_TIME_LIMIT,
                )
        except sr.WaitTimeoutError:
            return None

    def _transcribe_local(self, audio):
        """用本地模型把录音转换为中文文本。"""
        import numpy as np

        raw = audio.get_raw_data()
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

        # faster-whisper 要求输入为 16 kHz。麦克风实际采样率可能不同，
        # 这里用线性插值把音频重采样到目标采样率。
        source_rate = audio.sample_rate
        target_rate = 16000
        if source_rate != target_rate:
            source_count = len(samples)
            target_count = int(round(source_count * target_rate / source_rate))
            source_positions = np.arange(source_count)
            target_positions = np.linspace(0, source_count - 1, target_count)
            samples = np.interp(target_positions, source_positions, samples).astype(np.float32)

        model = self._get_local_model()
        segments, _ = model.transcribe(
            samples,
            language="zh",
            beam_size=config.STT_BEAM_SIZE,
            vad_filter=True,
            initial_prompt=config.STT_INITIAL_PROMPT,
        )
        text = "".join(segment.text for segment in segments)

        # 小模型可能输出繁体字，这里统一转换为简体。
        if config.STT_CHINESE_CONVERTER is not None:
            text = config.STT_CHINESE_CONVERTER.convert(text)

        # 按配置修正同音误识别片段。
        for wrong, correct in config.STT_CORRECTIONS.items():
            text = text.replace(wrong, correct)

        return text.strip() or None

    def _transcribe_online(self, audio):
        """用在线接口把录音转换为中文文本。"""
        try:
            return self.recognizer.recognize_google(audio, language=self.language).strip()
        except sr.UnknownValueError:
            return None
        except sr.RequestError as exc:
            raise RuntimeError(f"语音识别服务请求失败：{exc}") from exc

    def listen_once(self):
        """阻塞式监听一次，返回识别到的中文文本。

        当没有检测到语音或听不清时返回 None；当识别后端出错时抛出 RuntimeError。
        """
        audio = self._record()
        if audio is None:
            return None
        if self.engine == "local":
            return self._transcribe_local(audio)
        if self.engine == "online":
            return self._transcribe_online(audio)
        raise RuntimeError(f"未知的语音识别后端：{self.engine}")
