"""语音控制电脑机器人主程序。

程序运行后持续监听麦克风，把识别到的中文指令解析并交给执行器完成操作。
"""

import argparse
import sys

# Windows 控制台默认编码可能不是 UTF-8，这里统一输出编码以避免中文乱码。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from config import BOT_NAME, CONFIRM_DANGEROUS, WAKE_WORD_ENABLED


HELP_TEXT = """支持的语音指令：
  1. 打开程序：打开记事本、打开计算器、打开画图、打开资源管理器、打开命令提示符、打开任务管理器
  2. 打开网站：打开百度、打开谷歌、打开哔哩哔哩、打开知乎、打开腾讯网
  3. 屏幕截图：截图、截屏
  4. 音量控制：音量调大、音量调小、音量设为50、静音、取消静音
  5. 文字输入：输入 你好世界
  6. 快捷键：复制、粘贴、保存、全选、撤销、搜索、运行
  7. 系统操作：锁屏（需要语音二次确认）
  8. 对话控制：你好、帮助、退出

唤醒方式：
  默认直接说指令即可；加 --wake-word 参数后，需要先说“小爱同学”。
  默认语音模式使用直录 VAD：程序等待用户开口，检测到连续静音后自动结束录音。
  唤醒词模式下可以说“小爱同学 打开记事本”，也可以单独说“小爱同学”后再下指令。

  按键说话：
  --push-to-talk 使用直录模式。用户按回车后说一句完整指令，程序录满固定秒数再识别，
  该模式绕开自动断句，适合识别短指令不完整的情形。
  --record-seconds 6 可把每次录音时长改为 6 秒，避免说得慢时尾部被截断。
  --mic-device N 可指定麦克风设备索引，--list-mics 可列出全部输入设备。

解析方式：
  --parser auto   模型优先，调用失败时回退规则解析（默认）
  --parser llm    仅使用大语言模型，不回退
  --parser rule   仅使用关键词规则

使用方式：
  语音模式：python main.py
  唤醒模式：python main.py --wake-word
  文本模式：python main.py --text "打开记事本"
  查看指令：python main.py --list-commands
  显示解析来源：python main.py --text "打开记事本" --show-parser"""


class VoiceBot:
    """协调语音识别、指令解析、操作执行与语音反馈的核心对象。"""

    def __init__(
        self,
        voice_enabled=True,
        parser_mode="auto",
        show_parser=False,
        wake_word=None,
        mic_device=None,
        record_seconds=None,
    ):
        """初始化机器人；文本模式下不加载麦克风与语音合成模块。"""
        from commands import CommandParser
        from config import (
            LLM_API_KEY,
            LLM_BASE_URL,
            LLM_ENABLED,
            LLM_MODEL,
            LLM_TEMPERATURE,
            LLM_TIMEOUT,
        )
        from executor import Executor
        from llm import LLMParser

        self.rule_parser = CommandParser()
        self.llm = LLMParser(
            LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_TIMEOUT, LLM_TEMPERATURE
        )
        self.parser_mode = parser_mode
        self.show_parser = show_parser
        self.wake_word_enabled = WAKE_WORD_ENABLED if wake_word is None else wake_word
        self.awake = not self.wake_word_enabled
        self.push_to_talk = False
        self.use_llm = LLM_ENABLED and self.llm.configured and parser_mode != "rule"
        self.executor = Executor()
        self.voice_enabled = voice_enabled
        self.mic_device = mic_device
        self.record_seconds = record_seconds
        self.recognizer = None
        self.speaker = None

        if voice_enabled:
            from stt import SpeechRecognizer
            from tts import Speaker

            self.recognizer = SpeechRecognizer(mic_device=mic_device)
            self.speaker = Speaker()

    def resolve_command(self, text):
        """按配置选择解析通道，返回指令对象与解析来源。"""
        from commands import Command

        if self.parser_mode == "rule":
            return self.rule_parser.parse(text), "规则解析"
        if self.use_llm:
            command = self.llm.parse(text)
            if command is not None:
                return command, "模型识别"
            if self.parser_mode == "llm":
                return Command(action="unknown", reply="模型未能返回有效指令。"), "模型识别"
        return self.rule_parser.parse(text), "规则解析"

    def apply_wake_word(self, text):
        """在唤醒词模式下处理唤醒逻辑。

        返回值是一个三元组：是否处理、剥离唤醒词后的文本、需要播报的提示。
        单独说出唤醒词时程序进入待命状态，并播报“我在”。
        """
        if not self.wake_word_enabled:
            return True, text, ""
        content = text.strip()
        if content.startswith(BOT_NAME):
            remainder = content[len(BOT_NAME):].strip(" ，,。！!~")
            self.awake = True
            if remainder:
                return True, remainder, ""
            return False, "", "我在，请说指令。"
        if self.awake:
            return True, content, ""
        return False, "", ""

    def feedback(self, text):
        """在屏幕上打印反馈文本，并在语音模式下同步播报。"""
        print(f"{BOT_NAME}：{text}", flush=True)
        if self.speaker is not None:
            self.speaker.say(text)

    def confirm_dangerous(self, action_name):
        """对敏感操作发起语音二次确认，只有明确同意才返回 True。"""
        self.feedback(f"即将执行{action_name}，请说“确认”以继续。")
        if self.recognizer is None:
            return False
        reply = (
            self.recognizer.listen_once_direct(2)
            if self.push_to_talk
            else self.recognizer.listen_once()
        )
        if not reply:
            return False
        return any(word in reply for word in ("确认", "确定", "是的", "继续", "好的"))

    def handle(self, text):
        """处理一条指令，返回 False 表示应当退出主循环。"""
        command, source = self.resolve_command(text)
        if self.show_parser:
            print(f"[解析来源] {source}", flush=True)

        if command.action == "exit":
            self.feedback(command.reply)
            return False
        if command.action == "help":
            print(HELP_TEXT, flush=True)
            self.feedback("已将功能列表显示在屏幕上。")
            return True
        if command.action in ("greet", "unknown"):
            self.feedback(command.reply)
            return True

        if command.dangerous and CONFIRM_DANGEROUS:
            if not self.confirm_dangerous(command.action):
                self.feedback("已取消该操作。")
                return True

        try:
            method = getattr(self.executor, command.action)
            reply = method(**command.params)
            self.feedback(reply or "操作已完成。")
        except Exception as exc:
            self.feedback(f"操作执行失败：{exc}")
        return True

    def _process_text(self, text):
        """处理一条识别结果，返回 False 表示应当退出主循环。

        text 为 None 表示超时未检测到人声，属于用户仍在思考的正常情况，
        静默回到监听即可，不再播报提示打断对话；空字符串才表示采到了声音
        但没识别出文字，需要提醒用户重说。
        """
        if text is None:
            return True
        if not text:
            self.feedback("没听清，请再说一次。")
            return True
        print(f"你：{text}", flush=True)
        should_handle, processed, notice = self.apply_wake_word(text)
        if notice:
            self.feedback(notice)
        if not should_handle:
            return True
        clean_text = processed.strip(" ，,。！!~")
        if clean_text in ("打开", "开启"):
            self.feedback("请说完整目标，例如：打开记事本、打开计算器、打开百度。")
            return True
        return self.handle(processed)

    def _warm_up_model(self):
        """在后台加载本地识别模型，缩短首句指令的等待时间。"""
        try:
            self.recognizer._get_local_model()
            print("[预热] 本地识别模型已加载完成。", flush=True)
        except Exception as exc:
            print(f"[预热] 模型加载失败：{exc}", flush=True)

    def run(self):
        """启动持续语音监听循环。"""
        if self.wake_word_enabled:
            greeting = f"您好，我是{BOT_NAME}，已就绪。请说“{BOT_NAME}”唤醒我，或直接说出指令。"
        else:
            greeting = f"您好，我是{BOT_NAME}，已就绪。请说出指令，或说帮助查看功能。"
        self.feedback(greeting)
        # 在后台预热本地识别模型，让首句指令无需等待模型加载。
        if self.recognizer is not None and self.recognizer.engine == "local":
            import threading

            threading.Thread(
                target=self._warm_up_model, daemon=True, name="model-warmup"
            ).start()
        while True:
            try:
                text = self.recognizer.listen_once()
            except RuntimeError as exc:
                self.feedback(f"语音识别出现问题：{exc}")
                continue
            if not self._process_text(text):
                break

    def run_push_to_talk(self):
        """启动按键说话模式，按回车后录制整段语音再识别。"""
        from config import MIC_MIN_PEAK, PUSH_TO_TALK_SECONDS
        from mic import DirectMic

        self.push_to_talk = True
        seconds = self.record_seconds if self.record_seconds is not None else PUSH_TO_TALK_SECONDS
        self.feedback(
            f"已进入按键说话模式，每次录音 {seconds} 秒。请按回车后说一句完整指令。"
        )
        print(f"[当前麦克风] {DirectMic(self.mic_device).describe()}", flush=True)
        while True:
            try:
                input("\n按回车开始说话... ")
            except EOFError:
                break
            try:
                audio, peak, device = self.recognizer.record_direct(seconds)
                duration = DirectMic.duration(audio)
                overflow = getattr(audio, "overflow_chunks", 0)
                print(f"[麦克风] {device}，峰值 {peak}", flush=True)
                print(f"[录音] 时长 {duration:.2f} 秒，缓冲区溢出 {overflow} 次", flush=True)
                if overflow:
                    print("[录音] 检测到缓冲区溢出，本次音频可能不完整。", flush=True)
                if peak < MIC_MIN_PEAK:
                    print("[麦克风] 未采到足够声音，请检查设备索引或靠近麦克风。", flush=True)
                    continue
                text = self.recognizer.transcribe_audio(audio)
            except Exception as exc:
                self.feedback(f"语音识别出现问题：{exc}")
                continue
            if not self._process_text(text):
                break

    def run_text(self, text):
        """在文本模式下执行单条指令。"""
        self._process_text(text)


def main():
    """解析命令行参数并启动对应模式。"""
    parser = argparse.ArgumentParser(description="语音控制电脑机器人")
    parser.add_argument("--text", help="文本模式：直接输入指令，无需麦克风")
    parser.add_argument("--list-commands", action="store_true", help="列出支持的指令")
    parser.add_argument(
        "--parser",
        choices=["auto", "llm", "rule"],
        default="auto",
        help="意图解析方式，默认 auto",
    )
    parser.add_argument("--show-parser", action="store_true", help="显示每条指令的解析来源")
    parser.add_argument(
        "--wake-word",
        action="store_true",
        help=f"启用{BOT_NAME}唤醒词模式，默认关闭",
    )
    parser.add_argument(
        "--push-to-talk",
        action="store_true",
        help="启用按键说话模式，按回车后录制整段语音再识别",
    )
    parser.add_argument(
        "--mic-device",
        type=int,
        default=None,
        help="指定麦克风设备索引；不指定时使用系统默认设备",
    )
    parser.add_argument(
        "--record-seconds",
        type=float,
        default=None,
        help="按键说话模式下每次录音的秒数；默认由 VOICE_BOT_RECORD_SECONDS 指定",
    )
    parser.add_argument(
        "--list-mics",
        action="store_true",
        help="列出全部可用麦克风设备索引",
    )
    args = parser.parse_args()

    if args.list_mics:
        from mic import DirectMic

        for item in DirectMic.list_devices():
            print(f"{item['index']}: {item['name']} ({item['rate']} Hz)")
        return

    if args.list_commands:
        print(HELP_TEXT)
        return

    if args.text:
        VoiceBot(
            voice_enabled=False,
            parser_mode=args.parser,
            show_parser=args.show_parser,
            wake_word=args.wake_word,
            mic_device=args.mic_device,
            record_seconds=args.record_seconds,
        ).run_text(args.text)
        return

    try:
        bot = VoiceBot(
            voice_enabled=True,
            parser_mode=args.parser,
            show_parser=args.show_parser,
            wake_word=args.wake_word,
            mic_device=args.mic_device,
            record_seconds=args.record_seconds,
        )
        if args.push_to_talk:
            bot.run_push_to_talk()
        else:
            bot.run()
    except KeyboardInterrupt:
        print(f"\n{BOT_NAME}：程序已被用户中断。", flush=True)


if __name__ == "__main__":
    main()
