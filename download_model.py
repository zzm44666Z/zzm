"""下载本地语音识别模型文件。

本脚本从国内镜像站获取 SenseVoice int8 中文识别模型，保存到项目的
models/sensevoice-int8 目录。脚本会带上浏览器标识，因为镜像站会拒绝
没有标识的请求。
"""

import os
import urllib.request

BASE_URL = (
    "https://hf-mirror.com/csukuangfj/"
    "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2025-09-09/resolve/main/"
)
TARGET_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "models", "sensevoice-int8"
)
MODEL_FILES = ("model.int8.onnx", "tokens.txt")


def download_file(name):
    """下载单个模型文件，并在终端显示下载进度。"""
    path = os.path.join(TARGET_DIR, name)
    request = urllib.request.Request(
        BASE_URL + name, headers={"User-Agent": "Mozilla/5.0"}
    )
    print(f"正在下载 {name} ...", flush=True)
    with urllib.request.urlopen(request, timeout=180) as response:
        with open(path, "wb") as output:
            total = int(response.headers.get("Content-Length", 0))
            downloaded = 0
            while True:
                chunk = response.read(1024 * 256)
                if not chunk:
                    break
                output.write(chunk)
                downloaded += len(chunk)
                if total:
                    print(
                        f"\r  进度：{downloaded * 100 // total}%",
                        end="",
                        flush=True,
                    )
    print(f"\n已完成 {name}，文件大小：{os.path.getsize(path)} 字节", flush=True)


def main():
    """按顺序下载全部模型文件。"""
    os.makedirs(TARGET_DIR, exist_ok=True)
    for name in MODEL_FILES:
        download_file(name)
    print("模型文件全部下载完成。", flush=True)


if __name__ == "__main__":
    main()
