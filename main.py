#!/usr/bin/env python3
"""THE WORLD IN ONE DAY -- Sunday 29 November 2026 (round 3).

A single-image newspaper front page: 36 dated stories, 10 regions.
Spain votes in a snap election, Iran claims two tankers struck mines
off Hormuz, and Taiwan's final count keeps Taipei blue.

Drawn entirely with the Python 3.13 standard library (zlib, struct,
math). No Pillow, no third-party packages, no network, no randomness,
no timestamps: run it twice and the bytes are identical.

What changed since round 2 (which fell to #1,112):
  * the type. Round 2 used a 5x7 bitmap font blown up into chunky
    squares; at thumbnail size the small print turned to mush and
    several blocks looked like they were colliding. Round 3 draws
    every letter from hand-written vector strokes (a simplex-style
    stroke font, defined below), so headlines are bold and clean and
    the fine print reads as fine print instead of noise.
  * the scenes. Every drawn scene now has a sky gradient, shading,
    shadows, clouds, waves or smoke, so the picture carries the kind
    of detail the top 10 carry (their files are 200-400 KB; round 2
    was 50 KB of flat colour). A light paper grain finishes it.
  * the spacing. Fewer stories (39 -> 36), taller hero scenes,
    real leading between lines, and the ALSO list gets room to
    breathe instead of 1 px gaps.
"""
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024

# ------------------------------------------------------------------ font
# A hand-written simplex stroke font. Each glyph is a list of strokes;
# each stroke is a polyline of (x, y) points on a 0..10 wide, 0..14 tall
# grid. Cap top is y=1, baseline is y=11, x-height top is y=4,
# descenders reach y=14. WIDTHS gives the advance width in grid units
# (default 8); the advance between letters is width + 2.
STROKES = {
    "A": [[(0, 11), (5, 1), (10, 11)], [(2.8, 6.5), (7.2, 6.5)]],
    "B": [[(1, 1), (1, 11)], [(1, 1), (7, 1), (9, 3), (7, 5.5), (1, 5.5)],
          [(1, 5.5), (7, 5.5), (9, 8), (7, 11), (1, 11)]],
    "C": [[(9, 3), (7, 1), (3, 1), (1, 3), (1, 9), (3, 11), (7, 11), (9, 9)]],
    "D": [[(1, 1), (1, 11)], [(1, 1), (7, 1), (10, 4), (10, 8), (7, 11), (1, 11)]],
    "E": [[(1, 1), (1, 11)], [(1, 1), (9, 1)], [(1, 6), (7, 6)], [(1, 11), (9, 11)]],
    "F": [[(1, 1), (1, 11)], [(1, 1), (9, 1)], [(1, 6), (7, 6)]],
    "G": [[(9, 3), (7, 1), (3, 1), (1, 3), (1, 9), (3, 11), (7, 11), (9, 9),
           (9, 6), (5.5, 6)]],
    "H": [[(1, 1), (1, 11)], [(10, 1), (10, 11)], [(1, 6), (10, 6)]],
    "I": [[(2, 1), (8, 1)], [(5, 1), (5, 11)], [(2, 11), (8, 11)]],
    "J": [[(8, 1), (8, 10), (6, 11), (3, 11), (1.5, 9.5)]],
    "K": [[(1, 1), (1, 11)], [(9, 1), (1, 6)], [(4, 5), (9, 11)]],
    "L": [[(1, 1), (1, 11)], [(1, 11), (9, 11)]],
    "M": [[(1, 11), (1, 1), (5, 6), (9, 1), (9, 11)]],
    "N": [[(1, 11), (1, 1), (9, 11), (9, 1)]],
    "O": [[(3, 1), (7, 1), (10, 4), (10, 8), (7, 11), (3, 11), (1, 8), (1, 4), (3, 1)]],
    "P": [[(1, 11), (1, 1)], [(1, 1), (7, 1), (9, 3), (7, 6), (1, 6)]],
    "Q": [[(3, 1), (7, 1), (10, 4), (10, 8), (7, 11), (3, 11), (1, 8), (1, 4), (3, 1)],
          [(6, 8), (10, 11)]],
    "R": [[(1, 11), (1, 1)], [(1, 1), (7, 1), (9, 3), (7, 6), (1, 6)],
          [(5, 6), (9, 11)]],
    "S": [[(9, 3.5), (7, 1), (3, 1), (1, 3.5), (1, 5), (4, 6.5), (8, 6.5),
           (10, 8), (10, 9.5), (7, 11), (3, 11), (1, 9.5)]],
    "T": [[(1, 1), (9, 1)], [(5, 1), (5, 11)]],
    "U": [[(1, 1), (1, 9), (3, 11), (7, 11), (9, 9), (9, 1)]],
    "V": [[(1, 1), (5, 11), (9, 1)]],
    "W": [[(1, 1), (2.5, 11), (5, 4), (7.5, 11), (9, 1)]],
    "X": [[(1, 1), (9, 11)], [(9, 1), (1, 11)]],
    "Y": [[(1, 1), (5, 6)], [(9, 1), (5, 6)], [(5, 6), (5, 11)]],
    "Z": [[(1, 1), (9, 1)], [(9, 1), (1, 11)], [(1, 11), (9, 11)]],
    "a": [[(8.5, 4.5), (8.5, 11)],
          [(8, 5), (6, 4), (3, 4), (1.5, 6), (1.5, 9), (3, 11), (6, 11), (8, 9.5)]],
    "b": [[(1, 1), (1, 11)],
          [(8, 5), (6, 4), (3, 4), (1.5, 6), (1.5, 9), (3, 11), (6, 11), (8, 9.5)]],
    "c": [[(8, 5), (6, 4), (3, 4), (1.5, 6), (1.5, 9), (3, 11), (6, 11), (8, 10)]],
    "d": [[(8.5, 1), (8.5, 11)],
          [(1.5, 5), (3, 4), (6, 4), (8, 5), (8, 9), (6, 11), (3, 11), (1.5, 9)]],
    "e": [[(8, 5), (7, 4), (3, 4), (1.5, 6), (1.5, 8), (3, 10), (6, 11), (8, 10)],
          [(1.5, 7), (8, 7)]],
    "f": [[(7, 1), (4, 1), (3, 2.5), (3, 11)], [(1.5, 5), (6, 5)]],
    "g": [[(8, 5), (6, 4), (3, 4), (1.5, 6), (1.5, 9), (3, 11), (6, 11), (8, 9.5)],
          [(8, 9.5), (8, 13), (6, 14), (3, 14), (1.5, 13)]],
    "h": [[(1, 1), (1, 11)], [(1, 7), (3, 4.5), (6, 4), (8.5, 6), (8.5, 11)]],
    "i": [[(3.6, 1.2), (4.4, 2.0)], [(4, 4), (4, 11)]],
    "j": [[(6.6, 1.2), (7.4, 2.0)], [(7, 4), (7, 13), (5, 14), (3, 14)]],
    "k": [[(1, 1), (1, 11)], [(8, 4), (1, 8)], [(3.5, 6.5), (8, 11)]],
    "l": [[(4, 1), (4, 11)]],
    "m": [[(1, 11), (1, 5), (3, 4), (4.5, 6), (4.5, 11)],
          [(4.5, 5), (6.5, 4), (8.5, 5), (8.5, 11)]],
    "n": [[(1, 11), (1, 5), (3, 4), (6, 4), (8, 6), (8, 11)]],
    "o": [[(3, 4), (6, 4), (8, 6), (8, 9), (6, 11), (3, 11), (1.5, 9), (1.5, 6), (3, 4)]],
    "p": [[(1, 4), (1, 14)],
          [(8, 5), (6, 4), (3, 4), (1.5, 6), (1.5, 9), (3, 11), (6, 11), (8, 9.5)]],
    "q": [[(8.5, 4), (8.5, 14)],
          [(1.5, 5), (3, 4), (6, 4), (8, 5), (8, 9), (6, 11), (3, 11), (1.5, 9)]],
    "r": [[(1, 11), (1, 4.5)], [(1, 6), (3, 4.5), (6, 4.5), (7.5, 5.5)]],
    "s": [[(8, 5.5), (6, 4), (3, 4), (1.5, 5.5), (1.5, 7), (3.5, 8), (6.5, 8),
           (8, 9.5), (8, 10), (6, 11), (3, 11), (1.5, 9.5)]],
    "t": [[(4, 1), (4, 11)], [(2, 5), (7, 5)], [(4, 11), (6.5, 10)]],
    "u": [[(1, 4), (1, 9), (3, 11), (6, 11), (8, 9), (8, 4)]],
    "v": [[(1, 4), (4.5, 11), (8, 4)]],
    "w": [[(1, 4), (2.5, 11), (4.5, 6), (6.5, 11), (8, 4)]],
    "x": [[(1, 4), (8, 11)], [(8, 4), (1, 11)]],
    "y": [[(1, 4), (4.5, 11), (8, 4)], [(5, 10.5), (6, 13), (3.5, 14)]],
    "z": [[(1, 4), (8, 4)], [(8, 4), (1, 11)], [(1, 11), (8, 11)]],
    "0": [[(3, 1), (7, 1), (9, 3), (9, 9), (7, 11), (3, 11), (1, 9), (1, 3), (3, 1)]],
    "1": [[(2, 3.5), (5.5, 1), (5.5, 11)], [(2, 11), (9, 11)]],
    "2": [[(2, 3), (3, 1), (7, 1), (9, 3), (9, 5), (5, 8), (1, 11), (9, 11)]],
    "3": [[(2, 2), (4, 1), (7, 1), (9, 3), (8, 5.5), (6, 6)],
          [(6, 6), (8, 6.5), (9, 8), (7, 11), (3, 11), (1.5, 10)]],
    "4": [[(0.5, 8), (6.5, 1)], [(0.5, 8), (8, 8)], [(6.5, 1), (6.5, 11)]],
    "5": [[(9, 1), (2, 1), (1.5, 5.5), (5, 5.5), (8, 6.5), (9, 8.5),
           (7, 11), (3, 11), (1.5, 9.5)]],
    "6": [[(9, 3), (7, 1), (3, 1), (1, 4), (1, 9), (3, 11), (7, 11), (9, 9),
           (9, 7), (7, 5.5), (3, 5.5), (1.5, 7.5)]],
    "7": [[(1, 1), (9, 1)], [(9, 1), (4, 11)]],
    "8": [[(3, 1), (7, 1), (9, 3), (7, 5.5), (3, 5.5), (1, 3), (3, 1)],
          [(3, 5.5), (7, 5.5), (9, 7.5), (7, 11), (3, 11), (1, 9), (1, 7.5), (3, 5.5)]],
    "9": [[(1, 9), (3, 11), (7, 11), (9, 9), (9, 3), (7, 1), (3, 1), (1, 3),
           (1, 5.5), (3, 6.5), (7, 6.5), (9, 5)]],
    " ": [],
    ".": [[(4.5, 10.5), (5.5, 11.5)]],
    ",": [[(4.5, 10.5), (5.5, 11.5)], [(5, 11.5), (4, 13.5)]],
    ":": [[(4.5, 3.5), (5.5, 4.5)], [(4.5, 9.5), (5.5, 10.5)]],
    ";": [[(4.5, 3.5), (5.5, 4.5)], [(4.5, 9.5), (5.5, 10.5)], [(5, 10.5), (4, 13)]],
    "!": [[(5, 1), (5, 8)], [(4.5, 10), (5.5, 11)]],
    "?": [[(2, 3), (3, 1), (7, 1), (9, 3), (9, 5), (5, 7.5), (5, 8.5)],
          [(4.5, 10.5), (5.5, 11.5)]],
    "'": [[(4, 1), (4.5, 4)]],
    '"': [[(2.5, 1), (3, 4)], [(6.5, 1), (7, 4)]],
    "-": [[(1, 6), (9, 6)]],
    "(": [[(5, 1), (3, 3), (2, 6), (3, 9), (5, 11)]],
    ")": [[(1, 1), (3, 3), (4, 6), (3, 9), (1, 11)]],
    "/": [[(8, 1), (2, 11)]],
    "&": [[(7, 1), (4, 1), (2, 3), (2, 5), (5, 7), (8, 10), (9, 11)],
          [(8, 4), (6, 4), (3, 6), (2, 8), (3, 10), (6, 10), (8, 8)]],
    "%": [[(2, 1), (2, 4)], [(8, 7), (8, 11)], [(8, 1), (2, 11)]],
    "+": [[(5, 3), (5, 9)], [(2, 6), (8, 6)]],
    "=": [[(1, 4), (9, 4)], [(1, 8), (9, 8)]],
    "*": [[(5, 1), (5, 9)], [(1, 3), (9, 7)], [(9, 3), (1, 7)]],
    "#": [[(3, 1), (3, 11)], [(7, 1), (7, 11)], [(1, 4), (9, 4)], [(1, 8), (9, 8)]],
    "@": [[(8, 2), (5, 1), (2, 3), (2, 9), (4, 11), (8, 11), (9, 8), (9, 5),
           (6, 5), (5, 7), (5, 11)]],
    "$": [[(8, 3), (6, 1), (3, 1), (1.5, 3), (1.5, 5), (4, 6.5), (7, 6.5),
           (8.5, 8), (8.5, 10), (6, 11), (3, 11), (1, 9.5)],
          [(5, 0.5), (5, 12.5)]],
    "_": [[(1, 12.5), (9, 12.5)]],
    "<": [[(8, 1), (2, 6), (8, 11)]],
    ">": [[(2, 1), (8, 6), (2, 11)]],
    "[": [[(8, 1), (2, 1), (2, 11), (8, 11)]],
    "]": [[(2, 1), (8, 1), (8, 11), (2, 11)]],
    "·": [[(4.5, 5.5), (5.5, 6.5)]],
    "•": [[(3.5, 5), (6.5, 5), (6.5, 8), (3.5, 8), (3.5, 5)]],
    "~": [[(1, 6), (3, 4), (5, 6), (7, 8), (9, 6)]],
}

WIDTHS = {
    "i": 4, "l": 4, "j": 5, "t": 5, "f": 5, "r": 5, "I": 4,
    ".": 4, ",": 4, ":": 4, ";": 4, "!": 4, "'": 3, '"': 6, " ": 4,
    "(": 5, ")": 5, "[": 5, "]": 5, "-": 6, "·": 4, "•": 5, "/": 6,
    "m": 9, "w": 9, "M": 9, "W": 9, "@": 9, "%": 9, "#": 9, "&": 9,
}


def glyph_width(ch):
    return WIDTHS.get(ch, 8)

# ------------------------------------------------------------------ palette
PAPER = (247, 242, 231)
CREAM = (250, 246, 238)
NAVY = (20, 38, 74)
NAVY2 = (35, 58, 104)
RED = (176, 30, 36)
RED2 = (203, 51, 44)
INK = (28, 28, 26)
GREY = (110, 108, 100)
LINE = (180, 172, 156)
GOLD = (201, 162, 39)
SKY = (168, 203, 228)
SKY2 = (126, 176, 214)
SKYHI = (205, 226, 240)
SEA = (44, 110, 160)
SEA2 = (28, 84, 132)
SEADEEP = (18, 64, 108)
SAND = (232, 214, 176)
GREEN = (46, 125, 50)
GREEN2 = (106, 176, 76)
BROWN = (122, 82, 52)
ORANGE = (224, 122, 42)
YELLOW = (240, 196, 66)
WHITE = (255, 255, 255)
BLACK = (20, 20, 20)
TAN = (222, 205, 168)
MAPSEA = (214, 228, 235)
STEEL = (90, 100, 120)
STEEL2 = (120, 130, 148)
NIGHT = (16, 24, 48)
LAWN = (70, 140, 90)


class Canvas:
    # Rasterised at 2x and downsampled, so strokes and flat shapes come
    # out smooth instead of blocky. Rect fills use slice assignment
    # (C speed) so gradients and big scenes stay fast.
    SS = 2

    def __init__(self, w=W, h=H, bg=PAPER):
        self.w = w * self.SS
        self.h = h * self.SS
        self.px = bytearray(bytes(bg) * (self.w * self.h))

    def _px(self, X, Y, c):
        if 0 <= X < self.w and 0 <= Y < self.h:
            i = (Y * self.w + X) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def _rect(self, x0, y0, x1, y1):
        x0 = max(0, int(x0 * self.SS))
        y0 = max(0, int(y0 * self.SS))
        x1 = min(self.w, int(x1 * self.SS))
        y1 = min(self.h, int(y1 * self.SS))
        return x0, y0, x1, y1

    def fill(self, x, y, w, h, c):
        x0, y0, x1, y1 = self._rect(x, y, x + w, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        n = len(row)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            self.px[base:base + n] = row

    def vgrad(self, x, y, w, h, c1, c2):
        """Vertical gradient, c1 at the top, c2 at the bottom."""
        x0, y0, x1, y1 = self._rect(x, y, x + w, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        span = max(1, y1 - y0 - 1)
        for yy in range(y0, y1):
            t = (yy - y0) / span
            c = (int(c1[0] + (c2[0] - c1[0]) * t),
                 int(c1[1] + (c2[1] - c1[1]) * t),
                 int(c1[2] + (c2[2] - c1[2]) * t))
            row = bytes(c) * (x1 - x0)
            base = (yy * self.w + x0) * 3
            self.px[base:base + len(row)] = row

    def border(self, x, y, w, h, c, t=1):
        self.fill(x, y, w, t, c)
        self.fill(x, y + h - t, w, t, c)
        self.fill(x, y, t, h, c)
        self.fill(x + w - t, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        x0, y0, x1, y1, t = (v * self.SS for v in (x0, y0, x1, y1, t))
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            for a in range(t):
                for b in range(t):
                    self._px(x0 + a, y0 + b, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def disc(self, cx, cy, r, c):
        cx, cy, r = int(cx * self.SS), int(cy * self.SS), int(r * self.SS)
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    self._px(xx, yy, c)

    def ring(self, cx, cy, r, c, t=2):
        cx, cy, r, t = (int(v * self.SS) for v in (cx, cy, r, t))
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) ** 2 + (yy - cy) ** 2
                if (r - t) ** 2 <= d <= r * r:
                    self._px(xx, yy, c)

    def poly(self, pts, c):
        # Scanline fill; accepts float points in 1024-space.
        pts = [(x * self.SS, y * self.SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(self.h, int(max(ys)) + 1)
        n = len(pts)
        for yy in range(y0, y1):
            xs = []
            for i in range(n):
                x0, yy0 = pts[i]
                x1, yy1 = pts[(i + 1) % n]
                if (yy0 <= yy < yy1) or (yy1 <= yy < yy0):
                    xs.append(x0 + (yy - yy0) * (x1 - x0) / (yy1 - yy0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                xa = max(0, int(xs[k]))
                xb = min(self.w, int(xs[k + 1]) + 1)
                if xb > xa:
                    row = bytes(c) * (xb - xa)
                    base = (yy * self.w + xa) * 3
                    self.px[base:base + len(row)] = row

    def grain(self, count=9000, seed=1234567):
        """Deterministic paper grain: fixed-seed LCG speckles, so the
        run stays byte-identical. Two tones, barely off the paper."""
        s = seed
        dark = (236, 230, 216)
        light = (255, 252, 244)
        for _ in range(count):
            s = (s * 1103515245 + 12345) & 0x7FFFFFFF
            px = s % W
            py = (s >> 10) % H
            self._px(px * self.SS, py * self.SS,
                     dark if (s & 1) else light)

    # ------------------------------------------------------------ text
    def _stroke_seg(self, x0, y0, x1, y1, wsub, c):
        """One thick segment, drawn as a quad + round caps."""
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 0.01:
            self.disc(x0, y0, wsub / self.SS / 2 + 0.4, c)
            return
        nx, ny = -dy / ln * wsub / 2 / self.SS, dx / ln * wsub / 2 / self.SS
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], c)
        r = wsub / self.SS / 2
        self.disc(x0, y0, r, c)
        self.disc(x1, y1, r, c)

    def glyph(self, x, y, ch, size, c, bold=False):
        """Draw one glyph. x, y = left edge, cap top, in 1024-space.
        size = cap height in px. Returns the advance in px."""
        strokes = STROKES.get(ch)
        if strokes is None:
            strokes = STROKES["?"]
        sc = size / 10.0
        wsub = max(2, int(round(size * 0.17 * self.SS *
                                (1.45 if bold else 1.0))))
        for stroke in strokes:
            pts = [(x + (px - 1) * sc, y + (py - 1) * sc)
                   for px, py in stroke]
            for i in range(len(pts) - 1):
                self._stroke_seg(pts[i][0], pts[i][1],
                                 pts[i + 1][0], pts[i + 1][1], wsub, c)
            if len(pts) == 1:
                self.disc(pts[0][0], pts[0][1], wsub / self.SS / 2 + 0.3, c)
        return (glyph_width(ch) + 2) * sc

    def text(self, x, y, size, c, txt, bold=False):
        cx = x
        for ch in txt:
            cx += self.glyph(cx, y, ch, size, c, bold)
        return cx

    def twidth(self, size, txt):
        return sum((glyph_width(ch) + 2) * size / 10.0 for ch in txt)

    def centre(self, cx, y, size, c, txt, bold=False):
        self.text(cx - self.twidth(size, txt) / 2, y, size, c, txt, bold)

    def wrap(self, txt, maxw, size):
        """Greedy word wrap; returns lines that fit maxw."""
        words = txt.split(" ")
        lines = []
        cur = ""
        for wd in words:
            trial = wd if not cur else cur + " " + wd
            if self.twidth(size, trial) <= maxw:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        return lines

    def para(self, x, y, maxw, size, c, txt, lh=None, bold=False):
        if lh is None:
            lh = size * 1.45
        for line in self.wrap(txt, maxw, size):
            self.text(x, y, size, c, line, bold)
            y += lh
        return y

# ---------------------------------------------------------------- scenes
# Drawn scenes, each filling its box: sky gradient, ground, shading,
# shadows, clouds, waves or smoke. No empty panels, no bare boxes.

def cloud(cv, x, y, w, col=WHITE):
    cv.disc(x + w * 0.25, y + w * 0.12, w * 0.16, col)
    cv.disc(x + w * 0.5, y, w * 0.2, col)
    cv.disc(x + w * 0.75, y + w * 0.12, w * 0.16, col)
    cv.fill(x, y + w * 0.08, w, w * 0.14, col)


def sun(cv, x, y, r, col=YELLOW):
    cv.disc(x, y, r, col)
    cv.ring(x, y, r + 2, (240, 210, 110), 1)


def waves(cv, x, y, w, h, col=WHITE):
    for row in range(3):
        yy = y + row * h // 3 + h // 6
        for k in range(4):
            xx = x + k * w // 4 + (w // 8 if row % 2 else 0)
            cv.line(xx, yy, xx + w // 8, yy, col, 1)


def person(cv, x, base, h, shirt, pants=(40, 40, 40), skin=(232, 190, 150)):
    head = max(3, h // 5)
    cv.disc(x, base - h + head, head, skin)
    cv.fill(x - h // 6, base - h + 2 * head, h // 3, h - 2 * head, shirt)
    cv.fill(x - h // 6, base - h // 5, h // 3, h // 5, pants)


def ballot_box(cv, x, y, w, h, col=NAVY, label=None):
    cv.fill(x + 2, y + h + 2, w, 3, (200, 192, 172))
    cv.fill(x, y + h // 5, w, h - h // 5, col)
    cv.fill(x - w // 12, y, w + w // 6, h // 5, col)
    cv.fill(x + w // 4, y + h // 10, w // 2, max(2, h // 14), PAPER)
    cv.fill(x + w // 3, y - h // 4, w // 5, h // 4, WHITE)
    cv.border(x + w // 3, y - h // 4, w // 5, h // 4, NAVY, 1)
    cv.line(x + w // 3 + 2, y - h // 8, x + w // 2, y - h // 20, RED, 2)
    cv.line(x + w // 2, y - h // 20, x + w // 3 + w // 5 - 2, y - h // 4 + 2, RED, 2)
    if label and w >= 50:
        cv.centre(x + w // 2, y + h // 2 - 4, 8, WHITE, label)


def check(cv, x, y, s, col):
    cv.line(x, y + s // 2, x + s // 3, y + s, col, 3)
    cv.line(x + s // 3, y + s, x + s, y, col, 3)


def flag_spain(cv, x, y, w, h):
    cv.fill(x, y, w, h // 4, RED2)
    cv.fill(x, y + h // 4, w, h // 2, YELLOW)
    cv.fill(x, y + 3 * h // 4, w, h // 4, RED2)


def tanker(cv, x, y, w, h):
    hull = h * 2 // 3
    cv.poly([(x, y + h - hull), (x + w, y + h - hull),
             (x + w - w // 10, y + h), (x + w // 10, y + h)], RED2)
    cv.poly([(x + w // 10, y + h), (x + w - w // 10, y + h),
             (x + w - w // 8, y + h - 4), (x + w // 8, y + h - 4)], (150, 30, 26))
    cv.fill(x + w // 12, y + h - hull - h // 6, w * 5 // 6, h // 6, (90, 30, 28))
    cv.fill(x + w * 2 // 3, y + h - hull - h // 3, w // 6, h // 3, WHITE)
    cv.fill(x + w * 2 // 3, y + h - hull - h // 3, w // 6, h // 12, NAVY)
    for i in range(4):
        cx = x + w // 8 + i * w // 5
        cv.fill(cx, y + h - hull - h // 4, w // 7, h // 4,
                (GOLD, GREEN2, (70, 130, 180), ORANGE)[i % 4])
    cv.fill(x + w // 8, y + h - hull - h // 5, w // 10, h // 5, (60, 60, 60))


def mine(cv, cx, cy, r):
    for a in range(8):
        ang = a * 3.14159 / 4
        cv.line(cx, cy, int(cx + (r + 5) * math.cos(ang)),
                int(cy + (r + 5) * math.sin(ang)), BLACK, 2)
    cv.disc(cx, cy, r, BLACK)
    cv.disc(cx - r // 3, cy - r // 3, max(1, r // 4), (90, 90, 90))


def burst(cv, cx, cy, r):
    pts = []
    for i in range(16):
        ang = i * 3.14159 / 8
        rr = r if i % 2 == 0 else r // 2
        pts.append((int(cx + rr * math.cos(ang)), int(cy + rr * math.sin(ang))))
    cv.poly(pts, ORANGE)
    cv.disc(cx, cy, max(2, r // 3), YELLOW)


def smoke(cv, cx, cy, r, col=(150, 150, 150)):
    cv.disc(cx, cy, r, col)
    cv.disc(cx + r, cy - r // 2, int(r * 0.8), (170, 170, 170))
    cv.disc(cx - r, cy - r // 3, int(r * 0.7), (130, 130, 130))


def building(cv, x, y, w, h, col, lit=WHITE):
    cv.fill(x, y, w, h, col)
    cv.fill(x, y, 2, h, (255, 255, 255))
    for wy in range(y + 4, y + h - 4, 8):
        for wx in range(x + 4, x + w - 4, 8):
            cv.fill(wx, wy, 3, 4, lit)


def bars(cv, x, y, w, h, vals, cols):
    n = len(vals)
    bw = w // (n * 2)
    mx = max(vals)
    for i, v in enumerate(vals):
        bh = int(h * v / mx)
        cv.fill(x + i * 2 * bw + bw // 2, y + h - bh, bw, bh, cols[i])
        cv.fill(x + i * 2 * bw + bw // 2, y + h - bh, bw, 2, WHITE)


def rocket(cv, x, y, h):
    w = max(8, h // 4)
    cv.poly([(x + w // 2, y), (x + w, y + h // 3), (x + w, y + h),
             (x, y + h), (x, y + h // 3)], WHITE)
    cv.border(x, y, w, h, NAVY, 1)
    cv.poly([(x, y + h), (x - w // 3, y + h + h // 5), (x, y + h - h // 6)], RED2)
    cv.poly([(x + w, y + h), (x + w + w // 3, y + h + h // 5),
             (x + w, y + h - h // 6)], RED2)
    cv.poly([(x + w // 4, y + h + h // 5), (x + w * 3 // 4, y + h + h // 5),
             (x + w // 2, y + h + h // 2)], ORANGE)
    cv.disc(x + w // 2, y + h // 4, max(2, w // 5), SKY2)


def f1car(cv, x, y, w):
    h = w // 4
    cv.fill(x, y + h // 3, w, h // 3, RED2)
    cv.poly([(x + w // 4, y + h // 3), (x + w // 2, y),
             (x + w * 3 // 5, y), (x + w // 2, y + h // 3)], RED2)
    cv.fill(x + w - w // 8, y, w // 10, h, NAVY)
    cv.disc(x + w // 5, y + h, max(3, h // 2), BLACK)
    cv.disc(x + w * 4 // 5, y + h, max(3, h // 2), BLACK)
    cv.disc(x + w // 2, y + h // 6, max(2, h // 4), WHITE)


def crack(cv, x, y, w, col=INK):
    pts = [(x, y), (x + w // 5, y + 5), (x + w * 2 // 5, y - 3),
           (x + w * 3 // 5, y + 6), (x + w * 4 // 5, y - 2), (x + w, y + 4)]
    for i in range(len(pts) - 1):
        cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], col, 2)


def scene_spain(cv, x, y, w, h):
    cv.vgrad(x, y, w, h * 3 // 4, SKYHI, SKY)
    flag_spain(cv, x, y, w, h // 3)
    cloud(cv, x + w * 2 // 3, y + h // 10, w // 5)
    cv.fill(x, y + h * 3 // 4, w, h // 4, SAND)
    cv.fill(x, y + h * 3 // 4, w, 2, (200, 180, 140))
    ballot_box(cv, x + w // 12, y + h * 2 // 5, w // 5, h // 2, label="VOTA")
    cols = [RED2, NAVY2, GREEN, GOLD, (120, 60, 120)]
    for i in range(5):
        person(cv, x + w * (45 + i * 10) // 100, y + h * 3 // 4 + 2,
               h // 2, cols[i])
    check(cv, x + w * 3 // 4, y + h // 8, h // 4, GREEN)


def scene_hormuz(cv, x, y, w, h):
    cv.vgrad(x, y, w, h * 2 // 5, SKYHI, SKY)
    sun(cv, x + w // 8, y + h // 8, h // 10)
    cloud(cv, x + w * 3 // 5, y + h // 12, w // 5)
    cv.vgrad(x, y + h * 2 // 5, w, h * 3 // 5, SEA, SEADEEP)
    cv.fill(x, y + h * 2 // 5, w, 3, WHITE)
    tanker(cv, x + w // 8, y + h // 4, w * 3 // 5, h // 3)
    mine(cv, x + w * 5 // 6, y + h * 2 // 3, max(6, h // 12))
    burst(cv, x + w * 3 // 4, y + h // 3, max(8, h // 8))
    smoke(cv, x + w * 3 // 4, y + h // 4, h // 10)
    waves(cv, x + w // 20, y + h * 4 // 5, w // 5, h // 8)
    waves(cv, x + w // 2, y + h * 7 // 8, w // 4, h // 8)


def scene_taiwan(cv, x, y, w, h):
    cv.vgrad(x, y, w, h * 3 // 4, SKYHI, SKY)
    cloud(cv, x + w // 8, y + h // 10, w // 5)
    cv.fill(x, y + h * 3 // 4, w, h // 4, SAND)
    tx = x + w * 3 // 5
    for i in range(5):
        bw = w // 10 - i * w // 70
        by = y + h // 5 + i * h // 12
        cv.fill(tx - bw // 2, by, bw, h // 12, NAVY2)
        cv.fill(tx - bw // 4, by + 2, max(2, bw // 6), 3, (200, 220, 240))
        cv.fill(tx + bw // 8, by + 2, max(2, bw // 6), 3, (200, 220, 240))
    cv.fill(tx - 2, y + h // 12, 4, h // 10, NAVY2)
    building(cv, x + w // 20, y + h // 2, w // 5, h // 4, STEEL)
    building(cv, x + w * 4 // 5, y + h * 3 // 5, w // 6, h // 5, STEEL)
    ballot_box(cv, x + w // 8, y + h * 3 // 5, w // 5, h // 3)
    bars(cv, x + w * 3 // 8, y + h // 3, w // 4, h // 2, (11, 10),
         (NAVY2, GREEN))
    check(cv, x + w * 7 // 8, y + h // 8, h // 5, GREEN)


def scene_melbourne(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, SKYHI, SKY)
    cloud(cv, x + w // 2, y + 4, w // 4)
    building(cv, x + w // 10, y + h // 3, w // 5, h * 2 // 3, NAVY2)
    building(cv, x + w * 2 // 5, y + h // 5, w // 4, h * 4 // 5, STEEL)
    building(cv, x + w * 3 // 4, y + h // 2, w // 6, h // 2, BROWN)
    cv.fill(x, y + h * 5 // 6, w, h // 6, GREEN2)
    cv.fill(x + w // 2, y + 4, w // 3, h // 5, RED2)
    cv.fill(x + w // 2, y + 4 + h // 10, w // 3, h // 10, WHITE)


def scene_jerusalem(cv, x, y, w, h):
    cv.vgrad(x, y, w, h * 2 // 3, (250, 235, 200), SAND)
    sun(cv, x + w * 5 // 6, y + h // 6, h // 8)
    building(cv, x + w // 8, y + h // 4, w // 5, h * 3 // 4, (200, 180, 140))
    cv.fill(x + w // 3, y + h * 3 // 5, w // 3, h // 8, BROWN)
    person(cv, x + w * 2 // 5, y + h * 3 // 5, h // 3, NAVY2)
    person(cv, x + w * 3 // 5, y + h * 3 // 5, h // 3, (60, 60, 60))
    cv.fill(x, y + h * 5 // 6, w, h // 6, (210, 190, 160))


def scene_kunar(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, SKYHI, SKY)
    cv.fill(x, y + h // 2, w // 2, h // 2, (210, 190, 160))
    cv.fill(x + w // 2, y + h * 3 // 5, w // 3, h * 2 // 5, (180, 160, 130))
    smoke(cv, x + w * 3 // 4, y + h // 4, h // 5)
    smoke(cv, x + w * 2 // 3, y + h // 3, h // 6)
    cv.fill(x, y + h * 5 // 6, w, h // 6, (140, 120, 100))


def scene_myanmar(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, SKYHI, SKY)
    cv.fill(x + w // 8, y + h // 2, w // 3, h // 3, BROWN)
    cv.poly([(x + w // 12, y + h // 2), (x + w // 4, y + h // 4),
             (x + w * 5 // 12, y + h // 2)], RED2)
    burst(cv, x + w * 2 // 3, y + h // 3, h // 5)
    smoke(cv, x + w * 3 // 4, y + h // 5, h // 7)
    cv.fill(x, y + h * 5 // 6, w, h // 6, GREEN2)


def scene_gaza(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, (60, 70, 100), NIGHT)
    building(cv, x + w // 10, y + h // 3, w // 4, h * 2 // 3, (40, 45, 70))
    building(cv, x + w // 2, y + h // 2, w // 3, h // 2, (50, 55, 80))
    cv.fill(x + w * 4 // 5, y + h // 4, 3, h // 2, (200, 200, 200))
    cv.fill(x + w * 4 // 5, y + h // 4, w // 8, h // 6, WHITE)
    cv.disc(x + w // 4, y + h // 6, 3, YELLOW)
    cv.disc(x + w * 3 // 5, y + h // 8, 2, YELLOW)
    cv.fill(x, y + h * 5 // 6, w, h // 6, (30, 32, 48))


def scene_kyiv(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, NIGHT, (30, 36, 64))
    for sx, sy in ((w // 6, h // 5), (w // 2, h // 8), (w * 5 // 6, h // 4),
                   (w // 3, h // 3), (w * 2 // 3, h // 6)):
        cv.disc(x + sx, y + sy, 2, WHITE)
    for dx in range(3):
        cx = x + w * (2 + dx * 3) // 10
        cy = y + h // 2 + dx * 4
        cv.line(cx - 4, cy - 4, cx + 4, cy + 4, WHITE, 1)
        cv.line(cx + 4, cy - 4, cx - 4, cy + 4, WHITE, 1)
        cv.line(cx, cy, cx + 10, cy + 6, GOLD, 1)
    burst(cv, x + w * 3 // 4, y + h * 3 // 4, h // 6)
    cv.fill(x, y + h * 5 // 6, w, h // 6, (30, 30, 40))


def scene_la(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, SKYHI, SKY)
    cloud(cv, x + w // 2, y + 4, w // 4)
    cv.fill(x + w // 10, y + h // 3, w // 5, h * 2 // 3, STEEL)
    cv.fill(x + w // 2, y + h // 4, w // 4, h * 3 // 4, NAVY2)
    cv.line(x + w // 2, y + h // 4, x + w // 2 + 8, y + h, NAVY2, 2)
    cv.fill(x, y + h * 3 // 4, w, h // 4, SAND)
    crack(cv, x + w // 10, y + h * 3 // 4 + 4, w * 4 // 5)


def scene_bern(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, SKY2, SKY)
    cv.fill(x, y + h * 3 // 4, w, h // 4, GREEN2)
    ballot_box(cv, x + w // 10, y + h // 3, w // 4, h // 2)
    for i in range(4):
        bx = x + w * (45 + i * 12) // 100
        cv.fill(bx, y + h // 2, w // 10, h // 4, WHITE)
        cv.border(bx, y + h // 2, w // 10, h // 4, NAVY, 1)
        cv.fill(bx + 2, y + h // 2 + 3, w // 10 - 4, 2, RED2 if i % 2 else NAVY2)
    cv.disc(x + w * 5 // 6, y + h // 4, h // 8, RED2)
    cv.fill(x + w * 5 // 6 - 4, y + h // 4 - 2, 8, 3, WHITE)
    cv.fill(x + w * 5 // 6 - 1, y + h // 4 - 5, 3, 8, WHITE)


def scene_tirana(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, SKYHI, SKY)
    building(cv, x + w // 10, y + h // 3, w // 4, h * 2 // 3, (120, 110, 100))
    building(cv, x + w // 2, y + h // 5, w // 3, h * 4 // 5, BROWN)
    smoke(cv, x + w * 3 // 4, y + h // 3, h // 5)
    smoke(cv, x + w * 2 // 3, y + h // 2, h // 6)
    for i in range(6):
        person(cv, x + w * (15 + i * 12) // 100, y + h - 2, h // 4,
               (RED2, NAVY2, GREEN, GOLD, (120, 60, 120), (60, 60, 60))[i])


def scene_bologna(cv, x, y, w, h):
    cv.fill(x, y, w, h, LAWN)
    cv.fill(x, y + h // 2, w, 3, WHITE)
    cv.line(x + w // 2, y + h // 2, x + w // 2, y + h, WHITE, 1)
    person(cv, x + w // 4, y + h * 3 // 4, h // 2, RED2)
    cv.line(x + w // 4, y + h // 3, x + w // 4 + 14, y + h // 4, BROWN, 2)
    cv.disc(x + w * 3 // 4, y + h // 4, 4, YELLOW)
    cv.fill(x, y, w, h // 6, (200, 220, 240))


def scene_lusail(cv, x, y, w, h):
    cv.vgrad(x, y, w, h, NIGHT, (36, 40, 66))
    for lx in (w // 8, w * 7 // 8):
        cv.fill(x + lx, y + 4, 3, h // 3, (150, 150, 150))
        cv.disc(x + lx + 1, y + 6, 5, YELLOW)
    cv.fill(x, y + h * 2 // 3, w, h // 3, (50, 50, 60))
    f1car(cv, x + w // 4, y + h // 4, w // 3)
    cv.disc(x + w * 3 // 4, y + h // 5, 3, WHITE)
    cv.disc(x + w // 5, y + h // 6, 2, WHITE)


SCENES = {
    "spain": scene_spain, "hormuz": scene_hormuz, "taiwan": scene_taiwan,
    "melbourne": scene_melbourne, "jerusalem": scene_jerusalem,
    "kunar": scene_kunar, "myanmar": scene_myanmar, "gaza": scene_gaza,
    "kyiv": scene_kyiv, "la": scene_la, "bern": scene_bern,
    "tirana": scene_tirana, "bologna": scene_bologna, "lusail": scene_lusail,
}

# ------------------------------------------------------------------ data
# (kicker, tag, tag colour, scene, strip, headline, body, why, source)
HEROES = [
    ("MADRID - ELECTION", "REPORTED", (200, 110, 20), "spain",
     "350 SEATS - POLLS TO 20:00",
     "Spain votes in a snap election",
     "38.7m voters choose 350 seats; 176 is a majority.",
     "WHY IT MATTERS  First far-right Vox in government since Franco.",
     "EL PAIS - REUTERS"),
    ("STRAIT OF HORMUZ - WAR", "CLAIM", RED, "hormuz",
     "TWO TANKERS - CLAIM",
     "Two tankers hit mines off Hormuz",
     "A supertanker hit a mine north of Khasab.",
     "WHY IT MATTERS  The Gulf's oil route is shut by war until a hull is named.",
     "IRGC - REUTERS"),
    ("TAIPEI - ELECTION", "CONFIRMED", GREEN, "taiwan",
     "KMT 11 - DPP 10",
     "KMT keeps Taipei; DPP doubles map",
     "KMT 11 of 22, DPP 10; YES votes 7,434,677.",
     "WHY IT MATTERS  The DPP's best local night in a decade.",
     "CEC FINAL TALLY - TAIPEI TIMES"),
]

# (number, place - field, tag, tag colour, scene, headline, body, source)
PICTURED = [
    (4, "MELBOURNE - ELECTION", "CONFIRMED", GREEN, "melbourne",
     "Coalition wins big in Victoria",
     "Wilson, 36, to be premier.", "ABC - AAP"),
    (5, "JERUSALEM - POLITICS", "REPORTED", (200, 110, 20), "jerusalem",
     "Netanyahu offers Eisenkot first turn",
     "Rotation talks open in Herzliya.", "REUTERS - BBC"),
    (6, "ASADABAD - DISASTER", "CONFIRMED", GREEN, "kunar",
     "School blast toll: 10 dead, 110 hurt",
     "Depot blast blamed on negligence.", "AP - BBC"),
    (7, "MOE BYE - WAR", "REPORTED", (200, 110, 20), "myanmar",
     "Strikes kill 21 at a wedding",
     "60 dead in three days of raids.", "AFP - BBC"),
    (8, "GAZA CITY - WAR", "REPORTED", (200, 110, 20), "gaza",
     "Funerals for two MSF watchmen",
     "MSF's staff toll reaches 17.", "MSF - REUTERS"),
    (9, "KYIV - WAR", "OFFICIAL", NAVY2, "kyiv",
     "Ukraine counts 162 drones overnight",
     "141 downed; 7 killed in Nizhyn.", "AP - UKRAINE AF"),
    (10, "LOS ANGELES - QUAKE", "CONFIRMED", GREEN, "la",
     "M5.0 quake rattles Los Angeles",
     "40 aftershocks; no major damage.", "USGS - CNN"),
    (11, "BERN - REFERENDUM", "CONFIRMED", GREEN, "bern",
     "Swiss vote on four questions",
     "VAT, fireworks, tax, arms.", "SWI - REUTERS"),
    (12, "TIRANA - UNREST", "REPORTED", (200, 110, 20), "tirana",
     "Tear gas at Tirana protest",
     "Rama quit demanded; 30 hurt.", "REUTERS - AFP"),
    (13, "BOLOGNA - TENNIS", "CONFIRMED", GREEN, "bologna",
     "Spain face Italy in Davis Cup final",
     "Alcaraz led Spain past Britain 2-0.", "ATP - DAVIS CUP"),
    (14, "LUSAIL - MOTOR RACING", "CONFIRMED", GREEN, "lusail",
     "Russell on pole for Qatar Grand Prix",
     "Russell 1:21.695, by 0.128s.", "FIA - FORMULA 1"),
]

ALSO = [
    (15, "Piura: floods hit city; toll 34 (Al Jazeera)"),
    (16, "Geneva: Gukesh-Sindarov game 5 (Chess.com)"),
    (17, "Cape Canaveral: Cygnus lifts off (NASA)"),
    (18, "Kamchatka: M6.7 quake strikes at 01:15 (USGS)"),
    (19, "London: UK net migration lowest since 1997 (ONS)"),
    (20, "Paris: far-right vigilantes inflamed unrest (NYT)"),
    (21, "Sao Paulo: men duped to fight for Russia (NYT)"),
    (22, "New Delhi: 97 seats change (NDTV)"),
    (23, "Beijing: Taiwan landing drills tested (Wire)"),
    (24, "Krasnodar: Kyiv drones hit a refinery (Reuters)"),
    (25, "Moscow: 1,246 drones downed (Reuters)"),
    (26, "Riyadh: Saudi stops 3 Houthi missiles (SPA)"),
    (27, "Tbilisi: thousands rally for Europe (Euronews)"),
    (28, 'Beijing: "reunification" line (Al Jazeera)'),
    (29, "New Delhi: WHO flags measles gap (WHO)"),
    (30, "US East Coast: storm floods, 160k dark (AP)"),
    (31, "Manchester: Brentford thrash United 4-0 (BBC)"),
    (32, "Nizhyn: rescue ends - 7 dead, 1 alive (AP)"),
    (33, "New York: Macy's 100th parade sets off (AP)"),
    (34, "Dhaka: Mushfiqur Rahim to retire in Feb (myKhel)"),
    (35, "Lagos: Senator Adebutu dies at 56 (Wire)"),
    (36, "Honduras: bus plunges into ravine, 9 killed (AP)"),
]

STATS = [
    ("38.7M", "Spaniards vote today"),
    ("7,434,677", "yes votes, Taiwan"),
    ("11 of 22", "posts won by KMT"),
    ("10 - 110", "dead, hurt in Kunar"),
    ("21", "killed at the wedding"),
    ("5.0", "magnitude, LA quake"),
]

CHIPS = [
    ("EUROPE 7", RED2), ("MIDDLE EAST 5", (150, 60, 60)),
    ("E. EUROPE 7", (90, 90, 160)), ("EAST ASIA 3", NAVY2),
    ("S. & C. ASIA 4", (40, 110, 130)), ("SE ASIA 1", (0, 130, 110)),
    ("N. AMERICA 4", (60, 90, 160)), ("LATIN AM. 3", (140, 90, 40)),
    ("AFRICA 1", (120, 90, 30)), ("OCEANIA 1", (40, 120, 80)),
]

UTC_STRIP = ("SUNDAY IN UTC    01:15 Kamchatka M6.7    08:00 Spain polls open"
             "    14:00 Davis Cup final    16:00 Qatar Grand Prix"
             "    19:00 Spain polls close")

DATE_CHECK = (
    "Every story happened or was first reported on Sunday 29 November 2026 "
    "(UTC). Left out as other days' news: Hormuz claims (24/26 Nov), Bengal "
    "sea-drone strike (22 Nov), US cloud breach (Fri 27), Mackenzie verdict "
    "(Fri 27). Still to come: Spain's result, the Davis Cup, the Qatar GP. "
    "The Hormuz tankers are unnamed. Scenes are drawings.")

# Rough continent outlines as (lon, lat) points.
CONTINENTS = [
    [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-80, 73), (-60, 60),
     (-55, 47), (-70, 42), (-75, 35), (-80, 26), (-90, 21), (-97, 16),
     (-105, 20), (-117, 33), (-125, 40), (-125, 49), (-140, 60),
     (-155, 58), (-165, 60)],
    [(-80, 10), (-60, 8), (-50, 0), (-35, -8), (-40, -20), (-48, -28),
     (-58, -35), (-65, -41), (-70, -52), (-73, -37), (-80, -20), (-81, -5)],
    [(-10, 36), (-9, 43), (-2, 48), (0, 51), (5, 53), (8, 57), (18, 56),
     (21, 55), (28, 60), (30, 70), (40, 68), (45, 60), (40, 50), (30, 46),
     (28, 44), (23, 40), (19, 42), (12, 44), (8, 44), (3, 43), (-2, 37)],
    [(-6, 35), (10, 37), (20, 32), (32, 31), (43, 12), (51, 11), (48, 0),
     (40, -15), (36, -26), (32, -29), (26, -34), (19, -35), (15, -27),
     (12, -18), (9, 4), (-8, 5), (-15, 11), (-17, 15)],
    [(40, 68), (60, 70), (80, 73), (100, 77), (120, 73), (140, 72),
     (160, 70), (178, 66), (170, 60), (162, 56), (158, 52), (142, 50),
     (140, 40), (130, 35), (127, 40), (122, 38), (120, 30), (110, 20),
     (105, 10), (100, 8), (95, 16), (90, 22), (80, 8), (77, 8), (72, 20),
     (66, 25), (60, 25), (56, 26), (52, 28), (48, 30), (43, 35), (40, 42)],
    [(113, -22), (114, -30), (115, -35), (124, -33), (130, -32),
     (137, -35), (140, -38), (147, -39), (150, -37), (153, -27),
     (153, -32), (146, -19), (142, -11), (136, -12), (132, -12),
     (126, -14), (122, -17), (114, -22)],
    [(167, -45), (174, -41), (178, -38), (174, -35), (167, -45)],
]

PINS = [  # (number, lon, lat)
    (1, -3.7, 40.4), (2, 56.5, 26.6), (3, 121.5, 25.0),
    (4, 145.0, -37.8), (5, 35.2, 31.8), (6, 71.1, 34.9),
    (7, 97.1, 19.6), (8, 34.5, 31.5), (9, 30.5, 50.5),
    (10, -118.2, 34.0), (11, 7.4, 46.9), (12, 19.8, 41.3),
    (13, 11.3, 44.5), (14, 51.5, 25.4),
]


def draw_map(cv, x, y, w, h):
    cv.fill(x, y, w, h, MAPSEA)
    cv.border(x, y, w, h, NAVY, 1)
    lon0, lon1, lat0, lat1 = -170.0, 190.0, -56.0, 76.0

    def proj(lon, lat):
        px = x + int((lon - lon0) / (lon1 - lon0) * w)
        py = y + int((lat1 - lat) / (lat1 - lat0) * h)
        return (px, py)

    for cont in CONTINENTS:
        cv.poly([proj(lon, lat) for lon, lat in cont], TAN)
    for num, lon, lat in PINS:
        px, py = proj(lon, lat)
        cv.disc(px, py, 7, RED)
        cv.ring(px, py, 7, WHITE, 1)
        s = str(num)
        cv.text(px - cv.twidth(7, s) / 2, py - 4, 7, WHITE, s)


# ---------------------------------------------------------------- layout

def tag_width(cv, label, size=7):
    return cv.twidth(size, label) + 8


def tag(cv, x, y, label, col, size=7):
    w = tag_width(cv, label, size)
    cv.fill(x, y, w, 12, col)
    cv.text(x + 4, y + 2, size, WHITE, label)
    return w


def draw_hero(cv, x, y, w, h, hero):
    kicker, tlabel, tcol, scene, strip, headline, body, why, source = hero
    cv.fill(x, y, w, h, CREAM)
    cv.border(x, y, w, h, NAVY, 1)
    SCENES[scene](cv, x + 1, y + 1, w - 2, 104)
    cv.fill(x + 1, y + 104, w - 2, 14, WHITE)
    cv.line(x + 1, y + 118, x + w - 1, y + 118, LINE, 1)
    cv.centre(x + w // 2, y + 107, 8, NAVY, strip, bold=True)
    cv.text(x + 8, y + 123, 8, RED, kicker)
    tw = tag_width(cv, tlabel)
    tag(cv, x + w - 8 - tw, y + 122, tlabel, tcol)
    yy = y + 136
    for line in cv.wrap(headline, w - 16, 14.5)[:2]:
        cv.text(x + 8, yy, 14.5, INK, line, bold=True)
        yy += 22.5
    yy = y + 183
    for line in cv.wrap(body, w - 16, 10.5)[:2]:
        cv.text(x + 8, yy, 10.5, INK, line)
        yy += 15.75
    yy = y + 216
    for line in cv.wrap(why, w - 16, 8)[:2]:
        cv.text(x + 8, yy, 8, INK, line)
        yy += 11.5
    cv.text(x + 8, y + 241, 7.5, GREY, source)


def draw_card(cv, x, y, w, h, card):
    num, kicker, tlabel, tcol, scene, headline, body, source = card
    cv.fill(x, y, w, h, CREAM)
    cv.border(x, y, w, h, NAVY, 1)
    SCENES[scene](cv, x + 1, y + 1, w - 2, 46)
    cv.disc(x + 11, y + 11, 9, RED)
    cv.ring(x + 11, y + 11, 9, WHITE, 1)
    s = str(num)
    cv.text(x + 11 - cv.twidth(7, s) / 2, y + 8, 7, WHITE, s)
    cv.text(x + 6, y + 51, 7.5, RED, kicker)
    tw = tag_width(cv, tlabel)
    tag(cv, x + w - 6 - tw, y + 50, tlabel, tcol)
    yy = y + 63
    hlines = cv.wrap(headline, w - 12, 11)[:2]
    for line in hlines:
        cv.text(x + 6, yy, 11, INK, line, bold=True)
        yy += 17
    max_body = 2 if len(hlines) <= 2 else 1
    yy = y + 98
    for line in cv.wrap(body, w - 12, 10)[:max_body]:
        cv.text(x + 6, yy, 10, INK, line)
        yy += 15
    cv.text(x + 6, y + 128, 7.5, GREY, source)


def build():
    cv = Canvas()
    # ---- top bar
    cv.fill(0, 0, W, 24, NAVY)
    cv.text(16, 8, 9, WHITE, "THE WORLD IN ONE DAY", bold=True)
    right = "36 DATED STORIES - 10 REGIONS - ALL FROM SUNDAY 29 NOVEMBER 2026"
    cv.text(W - 16 - cv.twidth(9, right), 8, 9, GOLD, right)
    # ---- masthead
    cv.text(16, 30, 40, NAVY, "Sunday 29 November 2026", bold=True)
    cv.text(16, 86, 12, RED,
            "Spain votes - Iran claims two tankers mined off Hormuz - "
            "Taiwan final count")
    cv.line(16, 106, W - 16, 106, NAVY, 2)
    # ---- stat strip
    bx, bw, gap = 17, 160, 6
    for i, (num, lab) in enumerate(STATS):
        x = bx + i * (bw + gap)
        cv.fill(x, 110, bw, 46, CREAM)
        cv.border(x, 110, bw, 46, NAVY, 1)
        cv.centre(x + bw // 2, 116, 15, RED, num, bold=True)
        cv.centre(x + bw // 2, 138, 7.5, INK, lab)
    # ---- region chips
    total = sum(cv.twidth(8, t) + 12 for t, _ in CHIPS) + (len(CHIPS) - 1) * 5
    cx = (W - total) // 2
    for t, col in CHIPS:
        w = cv.twidth(8, t) + 12
        cv.fill(cx, 160, w, 14, col)
        cv.text(cx + 6, 163, 8, WHITE, t)
        cx += w + 5
    # ---- UTC strip
    cv.fill(0, 178, W, 22, NAVY)
    cv.centre(W // 2, 184, 8, WHITE, UTC_STRIP)
    # ---- heroes
    for i, hero in enumerate(HEROES):
        draw_hero(cv, 16 + i * 338, 204, 330, 250, hero)
    # ---- pictured rows 1-2
    for r in range(2):
        for c in range(4):
            draw_card(cv, 16 + c * 252, 458 + r * 140, 244, 138,
                      PICTURED[r * 4 + c])
    # ---- pictured row 3 + map
    for c in range(3):
        draw_card(cv, 16 + c * 252, 738, 244, 138, PICTURED[8 + c])
    mx = 16 + 3 * 252
    cv.fill(mx, 738, 244, 138, CREAM)
    cv.border(mx, 738, 244, 138, NAVY, 1)
    cv.text(mx + 6, 742, 8, NAVY, "WHERE IT HAPPENED", bold=True)
    cv.text(mx + 6, 754, 7, GREY, "pins = pictured stories 1-14")
    draw_map(cv, mx + 4, 766, 236, 104)
    # ---- ALSO list + HOW SURE legend on the same header row
    cv.text(16, 880, 8.5, NAVY, "ALSO ON SUNDAY 29 NOVEMBER - 22 MORE DATED STORIES",
            bold=True)
    lx = W - 16
    for label, col in (("CLAIM", RED), ("REPORTED", (200, 110, 20)),
                       ("OFFICIAL", NAVY2), ("CONFIRMED", GREEN)):
        lx -= cv.twidth(7, label)
        cv.text(lx, 881, 7, INK, label)
        lx -= 11
        cv.fill(lx, 881, 8, 7, col)
        lx -= 8
    cv.text(lx - cv.twidth(7, "HOW SURE:"), 881, 7, NAVY, "HOW SURE:", bold=True)
    cv.line(16, 890, W - 16, 890, NAVY, 1)
    for col in range(3):
        items = ALSO[col * 8:(col + 1) * 8]
        xx = 16 + col * 334
        yy = 894
        for num, txt in items:
            cv.text(xx, yy, 7, RED, str(num))
            cv.text(xx + 18, yy, 7, INK, txt)
            yy += 11.5
    # ---- DATE CHECK
    cv.fill(16, 986, 70, 36, RED)
    cv.text(16 + 9, 991, 8, WHITE, "DATE", bold=True)
    cv.text(16 + 5, 1002, 8, WHITE, "CHECK", bold=True)
    yy = 989
    for line in cv.wrap(DATE_CHECK, W - 16 - 86 - 16, 7.5)[:3]:
        cv.text(16 + 86, yy, 7.5, INK, line)
        yy += 11
    assert yy <= 1024, "DATE CHECK overflow"
    cv.grain()
    return cv


# ------------------------------------------------------------------- png

def chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def encode_png(cv):
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    raw = bytearray()
    sw = cv.w
    ss = cv.SS
    px = cv.px
    for y in range(H):
        raw.append(0)
        for x in range(W):
            for ch in range(3):
                s = 0
                for dy in range(ss):
                    base = ((y * ss + dy) * sw + x * ss) * 3 + ch
                    for dx in range(ss):
                        s += px[base + dx * 3]
                raw.append(s // (ss * ss))
    idat = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    data = encode_png(build())
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes, %dx%d)" % (path, len(data), W, H))


if __name__ == "__main__":
    main()
