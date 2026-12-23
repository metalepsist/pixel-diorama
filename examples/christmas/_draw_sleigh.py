#!/usr/bin/env python3
"""썰매 스프라이트 그리기: 손으로 찍은 픽셀 지도 → examples/christmas/santa-sleigh.png

장면(scene.js)은 이 그림을 40×30 칸으로 읽고 왼쪽 18칸을 루돌프, 나머지 22칸을 썰매로 자른다.
행렬은 왼쪽으로 달린다(머리·썰매 앞코가 왼쪽). 한 칸을 SCALE px 로 키워 저장하고 빈 칸은 투명.
표준 라이브러리만 쓴다.

    python3 examples/christmas/_draw_sleigh.py
"""
from __future__ import annotations
import struct
import zlib
from pathlib import Path

SCALE = 8
COLS, ROWS, SPLIT = 40, 30, 18

PALETTE = {
    "B": (150, 92, 52),    # 루돌프 몸
    "b": (96, 58, 36),     # 짙은 갈색(발굽·등)
    "L": (222, 184, 136),  # 밝은 배·주둥이
    "A": (128, 86, 54),    # 뿔
    "K": (64, 32, 32),     # 눈
    "R": (236, 36, 36),    # 빨간 코
    "G": (46, 146, 70),    # 초록 마구·선물 상자
    "Y": (244, 196, 64),   # 금색 방울·썰매 테·날
    "W": (246, 246, 246),  # 흰 털·눈
    "S": (250, 206, 172),  # 산타 얼굴·손
    "r": (214, 34, 44),    # 산타 옷·썰매 몸
    "d": (150, 22, 32),    # 짙은 빨강(썰매 가장자리)
}

RUDOLPH = [
    "", "", "", "",
    "....A...A",
    "....AA.AA",
    ".....AAA",
    "......A",
    ".....bBBb",
    "....BBBKB",
    "..RBBBBBB",
    "..RRLLBBB",
    "....LLBBB",
    "......BBG",
    "......BBGBBBBBBBb",
    "......BBGBBBBBBBBb",
    "......LBGYGGGGBBBW",
    "......LLBBBBBBBBB",
    ".......LLBBBBBBBB",
    ".......LLLLLLBBB",
    ".......BB....BB",
    ".......BB....BB",
    "......BB.....B.B",
    "......B......B..B",
    ".....bb.....bb...b",
]

SLEIGH = [
    "", "", "", "",
    "...........rrr.W",
    "..........rrrrrW",
    ".........WWWWWW",
    ".........SSKSS",
    "........SSSSSS",
    "........WWWWWW...rGr",
    ".........WWWW...GGrGG",
    "........rrrrrr..GGrGG",
    ".......SrrYYrrr.GGrGG",
    "...Y...rrrrrrrr.GGrGG",
    ".YdY..ddddddddddddddd",
    ".YrrrrrrrrrrrrrrrrrrrY",
    "..YrrrrrWrrrrrWrrrrrY",
    "...rrrrWWWrrrWWWrrrr",
    "....rrrrWrrrrrWrrrr",
    ".....YYYYYYYYYYYYYY",
    ".......Y.......Y",
    ".......Y.......Y",
    "YY..YYYYYYYYYYYYYYYYY",
    ".YYYY",
]


def grid() -> list:
    g = [[None] * COLS for _ in range(ROWS)]
    for part, x0, w in ((RUDOLPH, 0, SPLIT), (SLEIGH, SPLIT, COLS - SPLIT)):
        assert len(part) <= ROWS
        for y, row in enumerate(part):
            assert len(row) <= w, (y, row)
            for x, ch in enumerate(row):
                if ch != ".":
                    g[y][x0 + x] = PALETTE[ch]
    return g


def png(g, path: Path) -> None:
    w, h = COLS * SCALE, ROWS * SCALE
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            c = g[y // SCALE][x // SCALE]
            raw += bytes((*c, 255)) if c else b"\0\0\0\0"
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "santa-sleigh.png"
    png(grid(), out)
    print(out)
