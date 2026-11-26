"""语音合成模块。

本模块把文本播报为中文语音，底层使用 edge-tts 生成音频，
再用 pygame 播放生成的临时音频文件。
"""

import asyncio
import os
import tempfile

import edge_tts
import pygame

from config import TTS_RATE, TTS_VOICE


class Speaker:
    """提供同步的中文语音播报能力。"""

    def __init__(self, voice=TTS_VOICE, rate=TTS_RATE):
        """初始化语音合成器与音频播放引擎。"""
        self.voice = voice
        self.rate = rate
        pygame.mixer.init()

    async def _synthesize(self, text, path):
        """异步生成语音并保存到临时文件。"""
        communicate = edge_tts.Communicate(text, self.voice, rate=self.rate)
        await communicate.save(path)

    def say(self, text):
        """同步播报一段文本，播放完成后自动清理临时文件。"""
        if not text:
            return

        handle, path = tempfile.mkstemp(suffix=".mp3")
        os.close(handle)
        try:
            asyncio.run(self._synthesize(text, path))
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            clock = pygame.time.Clock()
            while pygame.mixer.music.get_busy():
                clock.tick(10)
        finally:
            try:
                pygame.mixer.music.unload()
            except pygame.error:
                pass
            if os.path.exists(path):
                os.remove(path)
