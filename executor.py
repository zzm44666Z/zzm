"""操作执行模块。

本模块负责把解析后的动作转换为真实的电脑操作，并提供统一的文字反馈。
"""

import os
import subprocess
import webbrowser
from datetime import datetime

import pyautogui
import pyperclip

try:
    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    _PYCAW_AVAILABLE = True
except ImportError:
    _PYCAW_AVAILABLE = False


# 保存已经启动但尚未退出的子进程对象，避免 Popen 被回收时产生 ResourceWarning。
_LAUNCHED_PROCESSES = []


# 常见 Windows 程序名称到可执行文件的映射。
APP_ALIASES = {
    "记事本": "notepad.exe",
    "计算器": "calc.exe",
    "画图": "mspaint.exe",
    "资源管理器": "explorer.exe",
    "文件管理器": "explorer.exe",
    "命令提示符": "cmd.exe",
    "任务管理器": "taskmgr.exe",
}

# 常见网站名称到网址的映射。
WEB_ALIASES = {
    "百度": "https://www.baidu.com",
    "谷歌": "https://www.google.com",
    "哔哩哔哩": "https://www.bilibili.com",
    "知乎": "https://www.zhihu.com",
    "腾讯网": "https://www.qq.com",
}

# 常见语义快捷键到实际按键组合的映射。
HOTKEY_ALIASES = {
    "复制": ("ctrl", "c"),
    "粘贴": ("ctrl", "v"),
    "保存": ("ctrl", "s"),
    "全选": ("ctrl", "a"),
    "撤销": ("ctrl", "z"),
    "搜索": ("win", "s"),
    "运行": ("win", "r"),
}


class Executor:
    """执行具体电脑操作的执行器。"""

    def __init__(self):
        """初始化执行器，并关闭鼠标移动到角落触发的中断保护。"""
        pyautogui.FAILSAFE = False
        pyautogui.PAUSE = 0.1

    @staticmethod
    def _volume_control():
        """获取 Windows 主音量控制接口，兼容不同版本的 pycaw。"""
        if not _PYCAW_AVAILABLE:
            raise RuntimeError("当前环境不支持音量控制。")
        device = AudioUtilities.GetSpeakers()
        if hasattr(device, "EndpointVolume"):
            return device.EndpointVolume
        interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(interface, POINTER(IAudioEndpointVolume))

    def open_app(self, name):
        """按中文名称启动 Windows 内置程序。"""
        executable = APP_ALIASES.get(name)
        if executable is None:
            return f"我不知道如何打开“{name}”。"
        process = subprocess.Popen(executable, shell=True)
        _LAUNCHED_PROCESSES.append(process)
        return f"正在打开{name}。"

    def open_website(self, name):
        """按中文名称打开常用网站。"""
        url = WEB_ALIASES.get(name)
        if url is None:
            return f"我不知道网站“{name}”对应的网址。"
        webbrowser.open(url)
        return f"正在打开{name}。"

    def screenshot(self):
        """把当前屏幕截图保存到桌面的 screenshots 文件夹。"""
        target_dir = os.path.join(os.path.expanduser("~"), "Desktop", "screenshots")
        os.makedirs(target_dir, exist_ok=True)
        filename = datetime.now().strftime("screenshot_%Y%m%d_%H%M%S.png")
        path = os.path.join(target_dir, filename)
        pyautogui.screenshot().save(path)
        return f"截图已保存到 {path}。"

    def change_volume(self, delta):
        """按百分比增减主音量，并返回调整后的音量值。"""
        control = self._volume_control()
        current = control.GetMasterVolumeLevelScalar()
        updated = max(0.0, min(1.0, current + delta / 100.0))
        control.SetMasterVolumeLevelScalar(updated, None)
        return f"音量已调整为百分之{round(updated * 100)}。"

    def set_volume(self, level):
        """把主音量设置为指定的百分比。"""
        control = self._volume_control()
        updated = max(0.0, min(1.0, level / 100.0))
        control.SetMasterVolumeLevelScalar(updated, None)
        return f"音量已设置为百分之{round(updated * 100)}。"

    def set_mute(self, muted):
        """设置或取消静音状态。"""
        control = self._volume_control()
        control.SetMute(muted, None)
        return "已静音。" if muted else "已取消静音。"

    def type_text(self, text):
        """通过剪贴板把指定文字输入到当前焦点窗口。"""
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
        return f"已输入文字：{text}。"

    def press_hotkey(self, name):
        """按语义名称触发快捷键组合。"""
        keys = HOTKEY_ALIASES.get(name)
        if keys is None:
            return f"我不知道快捷键“{name}”。"
        pyautogui.hotkey(*keys)
        return f"已执行{name}操作。"

    def lock_screen(self):
        """锁定当前 Windows 会话。"""
        pyautogui.hotkey("win", "l")
        return "正在锁定屏幕。"
