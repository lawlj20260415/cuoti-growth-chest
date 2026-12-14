#!/usr/bin/env python3
"""用 Windows 官方 COM 接口 IShellLinkW 创建规范的 .lnk 快捷方式。

纯 ctypes 调用 ole32/shell32，不依赖 pywin32 / PowerShell，绿色离线可用。
用法：python tools/make_shortcut_com.py
"""
from __future__ import annotations

import ctypes
import os
from ctypes import POINTER, c_void_p, c_wchar_p, c_int, c_uint, c_ushort, c_ubyte, byref
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ole32 = ctypes.windll.ole32


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", c_uint),
        ("Data2", c_ushort),
        ("Data3", c_ushort),
        ("Data4", c_ubyte * 8),
    ]


def make_guid(d1, d2, d3, d4):
    return GUID(d1, d2, d3, (c_ubyte * 8)(*d4))


CLSID_ShellLink = make_guid(0x00021401, 0, 0, [0xC0, 0, 0, 0, 0, 0, 0, 0x46])
IID_IShellLinkW = make_guid(0x000214F9, 0, 0, [0xC0, 0, 0, 0, 0, 0, 0, 0x46])
IID_IPersistFile = make_guid(0x0000010B, 0, 0, [0xC0, 0, 0, 0, 0, 0, 0, 0x46])

HRESULT = c_int
ULONG = c_uint


def call_vtable(obj, index, restype, argtypes, *args):
    """通过 COM vtable 索引调用方法。"""
    vtable = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)(vtable[index])
    return fn(obj, *args)


def find_pythonw() -> str:
    bundled = ROOT / "runtime" / "pythonw.exe"
    if bundled.exists():
        return str(bundled)
    versions = Path(os.environ.get("USERPROFILE", "")) / ".workbuddy" / "binaries" / "python" / "versions"
    if versions.exists():
        for sub in sorted((p for p in versions.iterdir() if p.is_dir()), reverse=True):
            cand = sub / "pythonw.exe"
            if cand.exists():
                return str(cand)
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        cand = Path(folder) / "pythonw.exe"
        if cand.exists() and "WindowsApps" not in str(cand):
            return str(cand)
    return ""


def desktop_path() -> Path:
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0, None, 0, buf)
    p = Path(buf.value)
    return p if p.exists() else Path.home() / "Desktop"


def create_shortcut(lnk_path: Path, target: str, args: str, workdir: str,
                    icon: str, desc: str):
    hr = ole32.CoInitialize(None)
    link = c_void_p()
    hr = ole32.CoCreateInstance(byref(CLSID_ShellLink), None, 1,
                                byref(IID_IShellLinkW), byref(link))
    if hr != 0 or not link.value:
        raise RuntimeError(f"CoCreateInstance failed, hr={hr}")
    try:
        # IShellLinkW 方法（vtable 索引）
        call_vtable(link, 7, HRESULT, [c_wchar_p], desc)             # SetDescription
        call_vtable(link, 9, HRESULT, [c_wchar_p], workdir)          # SetWorkingDirectory
        call_vtable(link, 11, HRESULT, [c_wchar_p], args)            # SetArguments
        call_vtable(link, 17, HRESULT, [c_wchar_p, c_int], icon, 0)  # SetIconLocation
        call_vtable(link, 15, HRESULT, [c_int], 1)                   # SetShowCmd(SW_SHOWNORMAL)
        call_vtable(link, 20, HRESULT, [c_wchar_p], target)          # SetPath

        # QueryInterface 获取 IPersistFile
        persist = c_void_p()
        hr = call_vtable(link, 0, HRESULT,
                         [POINTER(GUID), POINTER(c_void_p)],
                         byref(IID_IPersistFile), byref(persist))
        if hr != 0 or not persist.value:
            raise RuntimeError(f"QueryInterface(IPersistFile) failed, hr={hr}")
        try:
            # IPersistFile::Save（vtable 索引 6）
            hr = call_vtable(persist, 6, HRESULT,
                             [c_wchar_p, c_int], str(lnk_path), 1)  # fRemember=1
            if hr != 0:
                raise RuntimeError(f"IPersistFile::Save failed, hr={hr}")
        finally:
            call_vtable(persist, 2, ULONG, [])  # Release
    finally:
        call_vtable(link, 2, ULONG, [])  # Release


def main():
    pythonw = find_pythonw()
    if not pythonw:
        raise SystemExit("未找到 pythonw.exe")
    app = str(ROOT / "app.py")
    icon = str(ROOT / "app.ico")
    desc = "错题成长舱 K9 - 拍照录入错题、智能分析、组卷打印"
    args = f'"{app}"'

    targets = [desktop_path() / "错题成长舱.lnk", ROOT / "错题成长舱.lnk"]
    for lnk in targets:
        create_shortcut(lnk, pythonw, args, str(ROOT), icon, desc)
        print(f"已生成 {lnk}（{lnk.stat().st_size} 字节）")
    print("目标程序:", pythonw)


if __name__ == "__main__":
    main()
