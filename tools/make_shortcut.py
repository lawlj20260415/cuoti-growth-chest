#!/usr/bin/env python3
"""用纯标准库生成 Windows .lnk 快捷方式（不依赖 COM / pywin32）。

默认在桌面和项目目录各生成一个「错题成长舱.lnk」，
指向无黑窗口启动器 启动.vbs，并使用 app.ico 图标。

用法：python tools/make_shortcut.py
"""
from __future__ import annotations

import ctypes
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# LinkFlags
HAS_LINK_TARGET_IDLIST = 0x00000001
HAS_LINK_INFO = 0x00000002
HAS_NAME_STRING = 0x00000004
HAS_RELATIVE_PATH = 0x00000008
HAS_WORKING_DIR = 0x00000010
HAS_ARGUMENTS = 0x00000020
HAS_ICON_LOCATION = 0x00000040
IS_UNICODE = 0x00000080

CLSID = bytes.fromhex("0114020000000000c000000000000046")


def ansi(s: str) -> bytes:
    return s.encode("mbcs", errors="replace")


def utf16(s: str) -> bytes:
    return s.encode("utf-16-le")


def build_lnk(target: str, arguments: str = "", working_dir: str = "",
              icon: str = "", description: str = "", show_cmd: int = 7) -> bytes:
    """构造 Shell Link 二进制内容。"""
    flags = (HAS_LINK_INFO | HAS_NAME_STRING | HAS_ARGUMENTS |
             HAS_ICON_LOCATION | IS_UNICODE)
    if working_dir:
        flags |= HAS_WORKING_DIR

    # ---- ShellLinkHeader (76 bytes) ----
    header = bytearray()
    header += struct.pack("<I", 0x4C)          # HeaderSize
    header += CLSID                             # LinkCLSID
    header += struct.pack("<I", flags)          # LinkFlags
    header += struct.pack("<I", 0)              # FileAttributes
    header += b"\x00" * 24                      # Creation/Access/WriteTime
    header += struct.pack("<I", 0)              # FileSize
    header += struct.pack("<I", 0)              # IconIndex
    header += struct.pack("<I", show_cmd)       # ShowCommand (7=minimized, hidden-ish)
    header += struct.pack("<H", 0)              # HotKey
    header += struct.pack("<H", 0)              # Reserved1
    header += struct.pack("<I", 0)              # Reserved2
    header += struct.pack("<I", 0)              # Reserved3
    assert len(header) == 76, len(header)

    # ---- LinkInfo ----
    drive, tail = _split_drive(target)
    local_base = ansi(target) + b"\x00"
    common_suffix = b"\x00"
    volume_id = bytearray()
    volume_id += struct.pack("<I", 16)          # VolumeIDSize
    volume_id += struct.pack("<I", 3)           # DriveType = DRIVE_FIXED
    volume_id += struct.pack("<I", 0)           # DriveSerialNumber
    volume_id += struct.pack("<I", 16)          # VolumeLabelOffset
    volume_id = bytes(volume_id)

    header_size = 28
    volume_offset = header_size
    local_base_offset = volume_offset + len(volume_id)
    suffix_offset = local_base_offset + len(local_base)
    link_info_size = suffix_offset + len(common_suffix)

    link_info = bytearray()
    link_info += struct.pack("<I", link_info_size)
    link_info += struct.pack("<I", header_size)
    link_info += struct.pack("<I", 0x00000001)  # VolumeIDAndLocalBasePath
    link_info += struct.pack("<I", volume_offset)
    link_info += struct.pack("<I", local_base_offset)
    link_info += struct.pack("<I", 0)           # CommonNetworkRelativeLinkOffset
    link_info += struct.pack("<I", suffix_offset)
    link_info += volume_id
    link_info += local_base
    link_info += common_suffix
    assert len(link_info) == link_info_size

    # ---- StringData ----
    strings = bytearray()

    def add_string(s: str):
        data = utf16(s)
        strings.extend(struct.pack("<H", len(s)))
        strings.extend(data)

    add_string(description or "错题成长舱")
    if working_dir:
        add_string(working_dir)
    add_string(arguments)
    add_string(icon)

    # ---- ExtraData terminal block ----
    terminal = struct.pack("<I", 0)

    return bytes(header) + bytes(link_info) + bytes(strings) + terminal


def _split_drive(path: str) -> tuple[str, str]:
    if len(path) >= 2 and path[1] == ":":
        return path[:2], path[2:]
    return "", path


def desktop_path() -> Path:
    # 通过 Shell API 获取真实桌面路径
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0, None, 0, buf)
    p = Path(buf.value)
    return p if p.exists() else Path.home() / "Desktop"


def find_pythonw() -> str:
    """探测无控制台的 pythonw.exe：优先 WorkBuddy 内置，其次 PATH。"""
    import os
    # 1) WorkBuddy 内置版本（取最后一个，通常为最新）
    versions = Path(os.environ.get("USERPROFILE", "")) / ".workbuddy" / "binaries" / "python" / "versions"
    if versions.exists():
        subs = sorted(p for p in versions.iterdir() if p.is_dir())
        for sub in reversed(subs):
            candidate = sub / "pythonw.exe"
            if candidate.exists():
                return str(candidate)
    # 2) PATH 中查找，排除微软商店占位符
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(folder) / "pythonw.exe"
        if candidate.exists() and "WindowsApps" not in str(candidate):
            return str(candidate)
    return ""


def main():
    pythonw = find_pythonw()
    if not pythonw:
        raise SystemExit("未找到 pythonw.exe，无法生成快捷方式")
    app = str(ROOT / "app.py")
    icon = str(ROOT / "app.ico")
    args = f'"{app}"'
    desc = "错题成长舱 K9 - 拍照录入错题、智能分析、组卷打印"

    targets = [
        desktop_path() / "错题成长舱.lnk",
        ROOT / "错题成长舱.lnk",
    ]
    for lnk in targets:
        data = build_lnk(
            target=pythonw, arguments=args, working_dir=str(ROOT),
            icon=icon, description=desc, show_cmd=1,
        )
        lnk.write_bytes(data)
        print(f"已生成 {lnk}（{len(data)} 字节）")
    print("目标程序:", pythonw)


if __name__ == "__main__":
    main()
