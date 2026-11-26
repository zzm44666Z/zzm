"""未实测指令的验证脚本。

本脚本覆盖此前只做了源码确认的操作项，并且全部通过唤醒词模式发起。
测试策略分为两类：

第一类是无风险或可恢复的真实调用，包括静音、打开记事本、帮助与退出。
第二类是用模拟对象拦截高风险调用，包括打开网站、文字输入、快捷键与锁屏。
第二类测试验证从语音文本到系统调用的完整映射，但不实际改变桌面状态。

运行方式：
    python tests/test_actions.py
"""

import io
import os
import subprocess
import sys
import time
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

# 让脚本可以从项目根目录直接运行。
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from config import BOT_NAME
from executor import Executor
from main import VoiceBot


def make_bot():
    """构造一个文本模式、规则解析、启用唤醒词的机器人实例。"""
    return VoiceBot(voice_enabled=False, parser_mode="rule", wake_word=True)


def spoken(text):
    """给指令文本加上唤醒词前缀，模拟唤醒词模式下的完整说法。"""
    return f"{BOT_NAME} {text}"


def notepad_pids():
    """通过系统命令列出当前所有记事本进程的进程号。"""
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq notepad.exe", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    pids = set()
    for line in result.stdout.splitlines():
        parts = line.split('","')
        if len(parts) >= 2 and "notepad.exe" in parts[0].lower():
            pid = parts[1].strip('"')
            if pid.isdigit():
                pids.add(pid)
    return pids


class WakeWordActionTests(unittest.TestCase):
    """验证唤醒词模式下各条指令从解析到执行的完整链路。"""

    def test_open_notepad(self):
        """打开记事本：真实启动进程，并在测试后关闭新启动的进程。"""
        baseline = notepad_pids()
        with redirect_stdout(io.StringIO()) as output:
            make_bot().run_text(spoken("打开记事本"))
        self.assertIn("正在打开记事本", output.getvalue())
        time.sleep(1.5)
        created = notepad_pids() - baseline
        self.assertTrue(created, "未检测到新启动的记事本进程")
        for pid in created:
            subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
        print("  [真实执行] 记事本进程已启动，测试后已关闭新增进程")

    def test_open_website(self):
        """打开网站：模拟浏览器调用，验证目标网址，避免弹出浏览器窗口。"""
        with patch("executor.webbrowser.open") as browser_open:
            with redirect_stdout(io.StringIO()) as output:
                make_bot().run_text(spoken("打开百度"))
        browser_open.assert_called_once_with("https://www.baidu.com")
        self.assertIn("正在打开百度", output.getvalue())
        print("  [模拟拦截] 浏览器调用参数正确，未真实打开网页")

    def test_mute_and_unmute(self):
        """静音与取消静音：真实调用系统接口，并在测试后恢复原状态。"""
        control = Executor._volume_control()
        original = bool(control.GetMute())
        try:
            with redirect_stdout(io.StringIO()) as muted_output:
                make_bot().run_text(spoken("静音"))
            self.assertTrue(bool(control.GetMute()), "系统未进入静音状态")
            self.assertIn("已静音", muted_output.getvalue())

            with redirect_stdout(io.StringIO()) as unmuted_output:
                make_bot().run_text(spoken("取消静音"))
            self.assertFalse(bool(control.GetMute()), "系统未取消静音状态")
            self.assertIn("已取消静音", unmuted_output.getvalue())
        finally:
            control.SetMute(original, None)
        print("  [真实执行] 静音与取消静音均生效，原状态已恢复")

    def test_type_text(self):
        """文字输入：模拟剪贴板与按键调用，避免把文字粘贴到错误窗口。"""
        with patch("executor.pyperclip.copy") as copy_text:
            with patch("executor.pyautogui.hotkey") as hotkey:
                with redirect_stdout(io.StringIO()) as output:
                    make_bot().run_text(spoken("输入 你好世界"))
        copy_text.assert_called_once_with("你好世界")
        hotkey.assert_called_once_with("ctrl", "v")
        self.assertIn("已输入文字：你好世界", output.getvalue())
        print("  [模拟拦截] 剪贴板内容与粘贴快捷键参数正确")

    def test_hotkey_copy(self):
        """快捷键：模拟按键调用，避免真实覆盖用户剪贴板里的内容。"""
        with patch("executor.pyautogui.hotkey") as hotkey:
            with redirect_stdout(io.StringIO()) as output:
                make_bot().run_text(spoken("复制"))
        hotkey.assert_called_once_with("ctrl", "c")
        self.assertIn("已执行复制操作", output.getvalue())
        print("  [模拟拦截] 复制快捷键参数正确")

    def test_lock_screen_with_confirmation(self):
        """锁屏确认：模拟语音确认与按键调用，绝不真实触发锁屏。"""
        bot = make_bot()
        bot.recognizer = MagicMock()
        bot.recognizer.listen_once.return_value = "确认"
        with patch("executor.pyautogui.hotkey") as hotkey:
            with redirect_stdout(io.StringIO()) as output:
                bot.run_text(spoken("锁屏"))
        hotkey.assert_called_once_with("win", "l")
        self.assertIn("正在锁定屏幕", output.getvalue())
        self.assertIn("请说", output.getvalue())
        print("  [模拟拦截] 确认后锁屏调用正确，未真实锁定屏幕")

    def test_lock_screen_cancelled(self):
        """锁屏取消：用户没有确认时，程序不应触发锁屏。"""
        bot = make_bot()
        bot.recognizer = MagicMock()
        bot.recognizer.listen_once.return_value = "取消"
        with patch("executor.pyautogui.hotkey") as hotkey:
            with redirect_stdout(io.StringIO()) as output:
                bot.run_text(spoken("锁屏"))
        hotkey.assert_not_called()
        self.assertIn("已取消该操作", output.getvalue())
        print("  [模拟拦截] 未确认时程序正确取消了锁屏")

    def test_help(self):
        """帮助：真实执行，验证功能列表被打印到屏幕上。"""
        with redirect_stdout(io.StringIO()) as output:
            make_bot().run_text(spoken("帮助"))
        printed = output.getvalue()
        self.assertIn("支持的语音指令", printed)
        self.assertIn("唤醒方式", printed)
        print("  [真实执行] 帮助文本已正确打印")

    def test_exit(self):
        """退出：真实执行，验证程序向主循环返回停止信号。"""
        with redirect_stdout(io.StringIO()) as output:
            should_continue = make_bot().handle(spoken("退出"))
        self.assertFalse(should_continue, "退出指令没有停止主循环")
        self.assertIn("再见", output.getvalue())
        print("  [真实执行] 退出指令正确结束了主循环")


if __name__ == "__main__":
    print(f"=== 唤醒词模式指令验证（{BOT_NAME}）===")
    unittest.main(verbosity=2)
