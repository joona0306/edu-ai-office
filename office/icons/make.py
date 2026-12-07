# -*- coding: utf-8 -*-
"""사무실 홈 화면 아이콘 — 어두운 책상 바탕(#252320)에 부서 색 책상 셋(평가 파랑·영상 노랑·교재 초록). 그림 라이브러리 없이 PNG 를 직접 쓴다.
maskable(바탕이 꽉 참, 그림은 가운데 지름 80% 안 — MDN·web.dev 안전 영역), any(둥근 네모, 모서리 투명), apple-touch(꽉 찬 네모, iOS 가 둥글린다)
실행: python office/icons/make.py"""
import os
import struct
import zlib

BG = (0x25, 0x23, 0x20)
# 512 기준 책상 셋 (x0, y0, x1, y1, 색) — 모두 256±150 안 (안전 원 반지름 205 안)
DESKS = [((126, 176, 206, 336), (0x72, 0xa6, 0xf2)),
         ((216, 136, 296, 376), (0xe3, 0xb4, 0x52)),
         ((306, 196, 386, 336), (0x4f, 0xc4, 0x8c))]


def inside_round(x, y, x0, y0, x1, y1, r):
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def color_at(x, y, rounded):
    if rounded and not inside_round(x, y, 0, 0, 512, 512, 96):
        return None
    for (x0, y0, x1, y1), c in DESKS:
        if inside_round(x, y, x0, y0, x1, y1, 16):
            return c
    return BG


def render(size, rounded, ss=4):
    k = 512 / size
    rows = []
    for py in range(size):
        row = bytearray([0])
        for px in range(size):
            acc = [0, 0, 0, 0]
            for sy in range(ss):
                for sx in range(ss):
                    c = color_at((px + (sx + .5) / ss) * k, (py + (sy + .5) / ss) * k, rounded)
                    if c:
                        acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2]; acc[3] += 1
            n = acc[3]
            row += bytes([round(acc[0] / n), round(acc[1] / n), round(acc[2] / n), round(255 * n / ss / ss)]) if n else bytes(4)
        rows.append(bytes(row))
    return png(size, b"".join(rows))


def png(size, raw):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    for name, size, rounded in (("icon-192.png", 192, True), ("icon-512.png", 512, True), ("icon-maskable-512.png", 512, False),
                                ("apple-touch-icon.png", 180, False), ("favicon.png", 32, True)):
        with open(os.path.join(here, name), "wb") as f:
            f.write(render(size, rounded))
        print(name)
