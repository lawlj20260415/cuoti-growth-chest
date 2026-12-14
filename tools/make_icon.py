#!/usr/bin/env python3
"""用纯标准库绘制「错题成长舱」图标并生成多尺寸 ICO。

不依赖 Pillow / ImageGen，保证绿色离线可用。
用法：python tools/make_icon.py
输出：app.ico（含 16/32/48/64/128/256 六种尺寸）
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 配色（RGB）
BG_TOP = (59, 130, 246)      # 渐变上：明亮蓝
BG_BOTTOM = (37, 99, 235)    # 渐变下：深蓝
BOOK = (255, 255, 255)       # 书页白
BOOK_LINE = (147, 197, 253)  # 书页线条
CHECK = (34, 197, 94)        # 对勾绿
CHECK_DARK = (22, 163, 74)   # 对勾描边


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make_pixels(size: int) -> bytes:
    """生成 RGBA 像素数据（自顶向下逐行）。"""
    px = bytearray(size * size * 4)
    s = size
    # 圆角矩形半径
    r = s * 0.22
    # 书本区域（相对坐标）
    book_l, book_r = s * 0.20, s * 0.80
    book_t, book_b = s * 0.30, s * 0.74
    mid = s * 0.50

    for y in range(s):
        for x in range(s):
            idx = (y * s + x) * 4
            fx, fy = x + 0.5, y + 0.5
            color = None

            # 圆角矩形背景判定
            in_round = True
            cx = r if fx < r else (s - r if fx > s - r else fx)
            cy = r if fy < r else (s - r if fy > s - r else fy)
            if (fx < r or fx > s - r) and (fy < r or fy > s - r):
                if (fx - cx) ** 2 + (fy - cy) ** 2 > r * r:
                    in_round = False

            if in_round:
                # 渐变背景
                t = fy / s
                color = lerp(BG_TOP, BG_BOTTOM, t)

                # 打开的书：左右两页（白色）
                if book_t <= fy <= book_b:
                    # 页边缘略微倾斜，制造立体感
                    if book_l <= fx <= mid:
                        color = BOOK
                    elif mid <= fx <= book_r:
                        color = BOOK

                # 书页上的横线
                if book_t <= fy <= book_b and book_l + s*0.04 <= fx <= book_r - s*0.04:
                    for k in range(3):
                        ly = book_t + s * (0.11 + k * 0.12)
                        if abs(fy - ly) < s * 0.012:
                            # 中缝附近不画线
                            if abs(fx - mid) > s * 0.04:
                                color = BOOK_LINE

                # 书脊中缝
                if book_t <= fy <= book_b and abs(fx - mid) <= s * 0.012:
                    color = BG_TOP

                # 对勾：右下角绿色圆形徽章 + 白色对勾
                ccx, ccy, crad = s * 0.72, s * 0.70, s * 0.20
                dist2 = (fx - ccx) ** 2 + (fy - ccy) ** 2
                if dist2 <= crad * crad:
                    # 徽章描边
                    if dist2 >= (crad - s * 0.02) ** 2:
                        color = CHECK_DARK
                    else:
                        color = CHECK
                    # 白色对勾（两段粗线）
                    # 段1: (0.63,0.70)->(0.69,0.76)
                    if point_near_segment(fx, fy, s*0.635, s*0.705, s*0.695, s*0.765, s*0.035):
                        color = (255, 255, 255)
                    # 段2: (0.69,0.76)->(0.81,0.63)
                    if point_near_segment(fx, fy, s*0.695, s*0.765, s*0.815, s*0.635, s*0.035):
                        color = (255, 255, 255)

            if color is None:
                # 透明
                px[idx:idx+4] = bytes((0, 0, 0, 0))
            else:
                px[idx:idx+3] = bytes(color)
                px[idx+3] = 255
    return bytes(px)


def point_near_segment(px, py, x1, y1, x2, y2, width):
    """判断点是否落在有宽度的线段上。"""
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy
    if length2 == 0:
        return (px - x1) ** 2 + (py - y1) ** 2 <= width * width
    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / length2))
    projx, projy = x1 + t * dx, y1 + t * dy
    return (px - projx) ** 2 + (py - projy) ** 2 <= width * width


def png_chunk(tag: bytes, data: bytes) -> bytes:
    c = struct.pack(">I", len(data)) + tag + data
    c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return c


def make_png(size: int, pixels: bytes) -> bytes:
    """把 RGBA 像素编码为 PNG。"""
    raw = bytearray()
    for y in range(size):
        raw.append(0)  # filter type: None
        raw.extend(pixels[y * size * 4:(y + 1) * size * 4])
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8bit RGBA
    return (b"\x89PNG\r\n\x1a\n"
            + png_chunk(b"IHDR", ihdr)
            + png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + png_chunk(b"IEND", b""))


def main():
    sizes = [16, 32, 48, 64, 128, 256]
    images = []
    for s in sizes:
        png = make_png(s, make_pixels(s))
        images.append((s, png))

    # ICO 头
    out = bytearray()
    out.extend(struct.pack("<HHH", 0, 1, len(images)))
    offset = 6 + 16 * len(images)
    for s, png in images:
        w = 0 if s == 256 else s
        h = 0 if s == 256 else s
        entry = struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(png), offset)
        out.extend(entry)
        offset += len(png)
    for _, png in images:
        out.extend(png)

    ico_path = ROOT / "app.ico"
    ico_path.write_bytes(bytes(out))
    print(f"已生成 {ico_path}（{len(images)} 种尺寸，{len(out)} 字节）")


if __name__ == "__main__":
    main()
