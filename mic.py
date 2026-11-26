"""麦克风直录模块。

本模块使用 PyAudio 直接读取麦克风原始音频，不经过 SpeechRecognition 的
能量阈值检测和自动断句。程序按固定时长录音，再把完整音频交给识别模块，
以此避免短指令被截断。
"""

from collections import deque

import pyaudio
import speech_recognition as sr

import config


class DirectMic:
    """按设备原生采样率录制单声道音频的麦克风封装。"""

    def __init__(self, device_index=None):
        """初始化直录器；None 表示使用系统默认输入设备。"""
        configured = config.MIC_DEVICE_INDEX
        self.device_index = device_index if device_index is not None else configured

    @staticmethod
    def list_devices():
        """返回所有可用输入设备的索引、名称与默认采样率。"""
        audio = pyaudio.PyAudio()
        devices = []
        try:
            for index in range(audio.get_device_count()):
                info = audio.get_device_info_by_index(index)
                if info.get("maxInputChannels", 0) > 0:
                    devices.append(
                        {
                            "index": index,
                            "name": info.get("name"),
                            "rate": int(info.get("defaultSampleRate", 16000)),
                        }
                    )
        finally:
            audio.terminate()
        return devices

    def describe(self):
        """返回当前输入设备的可读描述，便于在屏幕上显示诊断信息。"""
        audio = pyaudio.PyAudio()
        try:
            if self.device_index is None:
                info = audio.get_default_input_device_info()
            else:
                info = audio.get_device_info_by_index(self.device_index)
            return f"{info.get('name')}（索引 {info.get('index')}，{int(info.get('defaultSampleRate'))} Hz）"
        finally:
            audio.terminate()

    def record(self, seconds):
        """录制指定秒数的音频，返回 SpeechRecognition 的 AudioData。"""
        audio = pyaudio.PyAudio()
        stream = None
        try:
            if self.device_index is None:
                info = audio.get_default_input_device_info()
            else:
                info = audio.get_device_info_by_index(self.device_index)
            sample_rate = int(info.get("defaultSampleRate", 16000))
            chunk = max(256, int(sample_rate * 0.05))
            stream = audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=sample_rate,
                input=True,
                input_device_index=int(info.get("index")),
                frames_per_buffer=chunk,
            )
            frames = []
            overflow_chunks = 0
            total_chunks = int(round(sample_rate * seconds / chunk))
            for _ in range(total_chunks):
                try:
                    frames.append(stream.read(chunk, exception_on_overflow=True))
                except OSError:
                    # 缓冲区溢出时用静音补齐，保持时长不变，并把次数交给上层显示。
                    overflow_chunks += 1
                    frames.append(b"\x00\x00" * chunk)
            raw = b"".join(frames)
            result = sr.AudioData(raw, sample_rate, 2)
            setattr(result, "overflow_chunks", overflow_chunks)
            return result
        finally:
            if stream is not None:
                stream.close()
            audio.terminate()

    @staticmethod
    def _peak_bytes(data):
        """返回原始 PCM 数据块的最大采样幅值。"""
        import numpy as np

        samples = np.frombuffer(data, dtype="<i2")
        if samples.size == 0:
            return 0
        return int(np.abs(samples).max())

    @staticmethod
    def _read_chunk(stream, chunk):
        """读取一个数据块，并返回溢出标记。溢出时用静音补齐长度。"""
        try:
            return stream.read(chunk, exception_on_overflow=True), 0
        except OSError:
            return b"\x00\x00" * chunk, 1

    def listen(self, timeout=None):
        """等待用户开口，录下完整一句话后返回音频对象。

        本方法先测量环境噪声底，再按自适应阈值判断人声开始，并在连续静音后结束。
        与固定时长直录相比，该方法不会要求用户卡准录音窗口。
        """
        timeout = config.LISTEN_TIMEOUT if timeout is None else timeout
        preroll_seconds = config.MIC_PREROLL_SECONDS
        silence_seconds = config.MIC_SILENCE_SECONDS
        audio = pyaudio.PyAudio()
        stream = None
        try:
            if self.device_index is None:
                info = audio.get_default_input_device_info()
            else:
                info = audio.get_device_info_by_index(self.device_index)
            sample_rate = int(info.get("defaultSampleRate", 16000))
            chunk = max(160, int(sample_rate * 0.02))
            stream = audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=sample_rate,
                input=True,
                input_device_index=int(info.get("index")),
                frames_per_buffer=chunk,
            )

            preroll_length = max(1, int(round(preroll_seconds * sample_rate / chunk)))
            calibration_length = max(
                1, int(round(config.MIC_NOISE_CALIBRATION_SECONDS * sample_rate / chunk))
            )
            preroll = deque(maxlen=preroll_length)
            noise_peaks = []
            overflow_chunks = 0
            for _ in range(calibration_length):
                data, overflowed = self._read_chunk(stream, chunk)
                overflow_chunks += overflowed
                preroll.append(data)
                noise_peaks.append(self._peak_bytes(data))

            noise_floor = max(noise_peaks) if noise_peaks else 0
            threshold = max(int(noise_floor * 2.5), config.MIC_MIN_PEAK)
            frames = []
            speaking = False
            read_samples = 0
            silence_samples = 0
            timeout_samples = int(timeout * sample_rate)
            silence_limit = int(silence_seconds * sample_rate)

            while read_samples < timeout_samples:
                data, overflowed = self._read_chunk(stream, chunk)
                overflow_chunks += overflowed
                read_samples += len(data) // 2
                peak = self._peak_bytes(data)
                if not speaking:
                    preroll.append(data)
                    if peak >= threshold:
                        speaking = True
                        frames = list(preroll) + [data]
                        silence_samples = 0
                    continue
                frames.append(data)
                if peak >= threshold:
                    silence_samples = 0
                else:
                    silence_samples += len(data) // 2
                    if silence_samples >= silence_limit:
                        break

            if not frames:
                return None
            raw = b"".join(frames)
            result = sr.AudioData(raw, sample_rate, 2)
            setattr(result, "overflow_chunks", overflow_chunks)
            setattr(result, "threshold", threshold)
            setattr(result, "voice_peak", max(self._peak_bytes(frame) for frame in frames))
            return result
        finally:
            if stream is not None:
                stream.close()
            audio.terminate()

    @staticmethod
    def duration(audio_data):
        """返回音频对象的实际时长，单位为秒。"""
        return len(audio_data.get_raw_data()) / (2 * audio_data.sample_rate)

    @staticmethod
    def peak(audio_data):
        """返回音频的最大采样幅值，用于判断麦克风是否采到了声音。"""
        import numpy as np

        samples = np.frombuffer(audio_data.get_raw_data(), dtype="<i2")
        if samples.size == 0:
            return 0
        return int(np.abs(samples).max())
