"""指令解析模块。

本模块把用户说出的自然语言转换为结构化动作，并生成对应的播报文本。
"""

import re
from dataclasses import dataclass, field

from executor import APP_ALIASES, HOTKEY_ALIASES, WEB_ALIASES


# 中文数字到阿拉伯数字的映射，用于解析语音识别输出的中文数字。
_CN_DIGITS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}


def cn_to_int(value):
    """把中文数字或阿拉伯数字字符串转换为整数，转换失败时返回 None。"""
    text = value.strip()
    if text.isdigit():
        return int(text)
    if text == "十":
        return 10
    if "十" in text:
        parts = text.split("十")
        tens = _CN_DIGITS.get(parts[0], 1)
        ones = _CN_DIGITS.get(parts[1], 0) if len(parts) > 1 and parts[1] else 0
        return tens * 10 + ones
    return _CN_DIGITS.get(text)


@dataclass
class Command:
    """描述一条待执行的指令及其元数据。"""

    action: str
    params: dict = field(default_factory=dict)
    reply: str = ""
    dangerous: bool = False


class CommandParser:
    """基于关键词与正则表达式的规则解析器。"""

    def parse(self, text):
        """把一段文本解析为 Command 对象；无法识别时返回 unknown 动作。"""
        content = text.strip()

        # 文字输入类指令优先匹配，避免正文中的“你好”等词被误判为问候。
        type_match = re.search(r"(?:输入|打出)\s*(.+)", content)
        if type_match:
            return Command(action="type_text", params={"text": type_match.group(1).strip()}, reply="")

        # 退出与帮助类指令随后匹配，避免被其他规则截断。
        if any(word in content for word in ("退出", "再见", "拜拜", "关闭程序")):
            return Command(action="exit", reply="再见，语音控制机器人已停止。")
        if any(word in content for word in ("帮助", "你能做什么", "功能列表")):
            return Command(action="help", reply="")

        # 问候语只在整句都是问候内容时才匹配。
        if re.match(r"^(你好|您好|嗨|hi|hello)[。！!.\s]*$", content, re.IGNORECASE):
            return Command(action="greet", reply="您好，我在。请说出您想执行的操作。")

        # 打开类指令：先匹配内置程序，再匹配常用网站。
        open_match = re.search(r"打开\s*([\u4e00-\u9fa5a-zA-Z0-9]+)", content)
        if open_match:
            target = open_match.group(1)
            if target in APP_ALIASES:
                return Command(action="open_app", params={"name": target}, reply="")
            if "网站" in content or target in WEB_ALIASES:
                return Command(action="open_website", params={"name": target}, reply="")
            return Command(action="unknown", reply=f"我暂时不支持打开“{target}”。")

        # 截图类指令。
        if "截图" in content or "截屏" in content:
            return Command(action="screenshot", reply="")

        # 音量类指令。
        if "取消静音" in content:
            return Command(action="set_mute", params={"muted": False}, reply="")
        if "静音" in content:
            return Command(action="set_mute", params={"muted": True}, reply="")
        level_match = re.search(r"音量\s*(?:设为|调到|设置成)\s*([\u4e00-\u9fa50-9十两]+)", content)
        if level_match:
            level = cn_to_int(level_match.group(1))
            if level is not None:
                return Command(action="set_volume", params={"level": level}, reply="")
        if any(word in content for word in ("音量调大", "音量增大", "声音大一点", "声音调大")):
            return Command(action="change_volume", params={"delta": 10}, reply="")
        if any(word in content for word in ("音量调小", "音量减小", "声音小一点", "声音调小")):
            return Command(action="change_volume", params={"delta": -10}, reply="")

        # 快捷键类指令。
        hotkey_match = re.search(r"(?:按|按下)\s*([\u4e00-\u9fa5]+)", content)
        if hotkey_match and hotkey_match.group(1) in HOTKEY_ALIASES:
            return Command(action="press_hotkey", params={"name": hotkey_match.group(1)}, reply="")
        for name in HOTKEY_ALIASES:
            if content == name:
                return Command(action="press_hotkey", params={"name": name}, reply="")

        # 锁屏属于需要确认的操作。
        if "锁屏" in content or "锁定屏幕" in content:
            return Command(action="lock_screen", reply="", dangerous=True)

        return Command(action="unknown", reply=f"抱歉，我没有理解“{content}”这条指令。")
