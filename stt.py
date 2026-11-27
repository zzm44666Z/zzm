"""语音识别模块。

本模块把麦克风采集到的声音转换为中文文本。默认使用本地部署的 SenseVoice
模型完成离线识别，该模型针对中文做过优化，识别过程不依赖外部网络。使用者
也可以把识别后端切换为 faster-whisper 或在线接口。
"""

import speech_recognition as sr

import config


class SpeechRecognizer:
    """封装录音、环境噪声校准与语音转文字的完整流程。"""

    def __init__(self, engine=None, mic_device=None):
        """初始化识别器；本地模型采用懒加载，避免拖慢程序启动。"""
        self.engine = config.STT_ENGINE if engine is None else engine
        self.language = config.LANGUAGE
        self.mic_device = mic_device
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self._calibrated = False
        self._model = None

    def _get_local_model(self):
        """按需加载本地 SenseVoice 模型，并缓存实例供后续识别复用。"""
        if self._model is None:
            if not config.STT_LOCAL_AVAILABLE:
                raise RuntimeError(
                    "本地识别依赖缺失，请先安装 sherpa-onnx 并下载模型文件。"
                )
            from sherpa_onnx import OfflineRecognizer

            self._model = OfflineRecognizer.from_sense_voice(
                model=config.STT_MODEL_PATH,
                tokens=config.STT_TOKENS_PATH,
                use_itn=True,
                num_threads=config.STT_NUM_THREADS,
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

    def _to_16k(self, samples, source_rate):
        """把音频重采样到 16 kHz，识别模型只接受该采样率。"""
        import numpy as np

        target_rate = 16000
        if source_rate == target_rate:
            return samples.astype(np.float32)
        source_count = len(samples)
        target_count = int(round(source_count * target_rate / source_rate))
        return np.interp(
            np.linspace(0, source_count - 1, target_count),
            np.arange(source_count),
            samples,
        ).astype(np.float32)

    def _normalize(self, samples):
        """按峰值归一化音频，补偿麦克风采集时的音量衰减。"""
        import numpy as np

        peak = float(np.abs(samples).max())
        if peak > 0.01:
            samples = samples / peak * 0.9
        return samples.astype(np.float32)

    def _transcribe_local(self, audio):
        """用本地 SenseVoice 模型把录音转换为中文文本。"""
        import numpy as np

        raw = audio.get_raw_data()
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        samples = self._to_16k(samples, audio.sample_rate)
        samples = self._normalize(samples)

        model = self._get_local_model()
        stream = model.create_stream()
        stream.accept_waveform(16000, samples)
        model.decode_stream(stream)
        text = str(stream.result.text)

        if config.STT_CHINESE_CONVERTER is not None:
            text = config.STT_CHINESE_CONVERTER.convert(text)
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

    def transcribe_audio(self, audio):
        """把一段 AudioData 交给当前识别后端，返回中文文本。"""
        if self.engine == "local":
            return self._transcribe_local(audio)
        if self.engine == "online":
            return self._transcribe_online(audio)
        raise RuntimeError(f"未知的语音识别后端：{self.engine}")

    def listen_once_vad(self):
        """用 SpeechRecognition 的能量阈值监听一次，保留为兼容通道。"""
        audio = self._record()
        if audio is None:
            return None
        return self.transcribe_audio(audio)

    def listen_until_speech(self, timeout=None):
        """用直录 VAD 等待一句话，识别后返回中文文本。

        返回值区分两种空结果：None 表示超时未检测到人声（用户还在思考，属正常
        情况），空字符串表示采到了声音但识别器没转写出文字（需要提示用户）。
        """
        from mic import DirectMic

        audio = DirectMic(self.mic_device).listen(timeout)
        if audio is None:
            return None
        print(
            f"[直录] 峰值 {DirectMic.peak(audio)}，阈值 {getattr(audio, 'threshold', 0)}，"
            f"时长 {DirectMic.duration(audio):.2f} 秒，溢出 {getattr(audio, 'overflow_chunks', 0)} 次",
            flush=True,
        )
        if DirectMic.peak(audio) < config.MIC_MIN_PEAK:
            return ""
        text = self.transcribe_audio(audio)
        return "" if not text else text

    def listen_once(self):
        """阻塞式监听一次；默认使用直录 VAD，可通过配置回退到旧通道。"""
        if config.STT_DIRECT_DEFAULT:
            return self.listen_until_speech()
        return self.listen_once_vad()

    def record_direct(self, seconds=None):
        """用直录器按固定秒数录音，返回音频对象与峰值。"""
        from mic import DirectMic

        duration = config.PUSH_TO_TALK_SECONDS if seconds is None else seconds
        mic = DirectMic(self.mic_device)
        audio = mic.record(duration)
        return audio, mic.peak(audio), mic.describe()

    def listen_once_direct(self, seconds=None):
        """直录指定秒数并整段识别；峰值过低时直接返回 None。"""
        audio, peak, _ = self.record_direct(seconds)
        if peak < config.MIC_MIN_PEAK:
            return None
        return self.transcribe_audio(audio)
