#!/usr/bin/env python3
"""生成本地绿色版所需的精简 Python 运行时（仅 Windows）。

用法：
    python tools/bundle_runtime.py [源 Python 目录]

未提供源目录时，依次尝试：
    1) 环境变量 CUOTI_PYTHON_HOME
    2) ~/.workbuddy/binaries/python/versions/ 下最新的 Python
    3) 当前解释器的 sys.base_prefix
    4) PATH 中的 python

生成结果位于程序目录的 runtime/，与源码一起复制即可实现免安装运行。
本脚本只使用 Python 标准库。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "runtime"

ROOT_FILES = ("python.exe", "pythonw.exe", "python3.dll", "LICENSE.txt", "LICENSE")
IGNORE_DIRS = {"site-packages", "__pycache__", "ensurepip", "idlelib", "lib2to3", "turtledemo"}
IGNORE_PATTERNS = ("*.pyc", "*.pyo")
SOURCE_DIRS = ("DLLs", "libs", "Lib")


def candidate_dirs(explicit: str | None) -> list[Path]:
    found: list[Path] = []
    if explicit:
        found.append(Path(explicit))
    if os.environ.get("CUOTI_PYTHON_HOME"):
        found.append(Path(os.environ["CUOTI_PYTHON_HOME"]))
    workbuddy = Path(os.environ.get("USERPROFILE", "")) / ".workbuddy" / "binaries" / "python" / "versions"
    if workbuddy.is_dir():
        found.extend(sorted((p for p in workbuddy.iterdir() if p.is_dir()), reverse=True))
    found.append(Path(sys.base_prefix))
    which = shutil.which("python.exe") or shutil.which("python")
    if which:
        found.append(Path(which).parent)
    return found


def usable(directory: Path) -> bool:
    return (directory / "python.exe").is_file() and (directory / "pythonw.exe").is_file()


def main() -> int:
    explicit = sys.argv[1] if len(sys.argv) > 1 else None
    source = next((p for p in candidate_dirs(explicit) if usable(p)), None)
    if source is None:
        print("[ERROR] 未找到同时包含 python.exe 与 pythonw.exe 的 Python 安装目录。")
        print("        可用命令: python tools/bundle_runtime.py C:/path/to/python")
        return 1

    print(f"[INFO] 源运行时: {source}")
    if TARGET.exists():
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)

    copied = 0
    for name in ROOT_FILES:
        src = source / name
        if src.is_file():
            shutil.copy2(src, TARGET / name)
            copied += 1
    # 主 DLL（python313.dll 等）与 VC 运行库
    for pattern in ("python3*.dll", "vcruntime*.dll"):
        for src in source.glob(pattern):
            if src.is_file():
                shutil.copy2(src, TARGET / src.name)
                copied += 1
    for name in SOURCE_DIRS:
        src = source / name
        if src.is_dir():
            shutil.copytree(
                src,
                TARGET / name,
                ignore=shutil.ignore_patterns(*IGNORE_PATTERNS, *IGNORE_DIRS),
            )
            copied += sum(1 for f in (TARGET / name).rglob("*") if f.is_file())

    size = sum(f.stat().st_size for f in TARGET.rglob("*") if f.is_file())
    print(f"[OK] 已生成 runtime/：{copied} 个文件，{size / 1024 / 1024:.1f} MB")
    probe = subprocess.run(
        [str(TARGET / "python.exe"), "-c", "import sqlite3, http.server, email, urllib.request; print('runtime ok')"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    print("[OK] 运行验证:", probe.stdout.strip() or probe.stderr.strip())
    return 0 if probe.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
