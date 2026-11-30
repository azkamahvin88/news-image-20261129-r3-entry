#!/usr/bin/env python3
"""THE WORLD IN ONE DAY -- Sunday 29 November 2026.

A single 1024x1024 newspaper page drawn entirely from code: 36 dated
stories, 10 regions, three hero scenes, eleven pictured cards, a numbered
world map, a UTC timeline, a six-number stat strip and a DATE CHECK box.

Everything here is hand-built from the Python standard library only
(math, os, struct, sys, zlib).  No fonts are loaded, no images are read,
no network is touched and no clock is consulted, so running this file
twice produces byte-identical output.

How the page is drawn
---------------------
* A `Sheet` holds the page as one flat bytearray of RGB triples at twice
  the final resolution (2048x2048).  Every shape, line and letter is
  painted into that supersampled buffer, and `save_png` box-averages
  each 2x2 block back down to 1024x1024, which is what makes the type
  and the diagonal edges look smooth instead of blocky.
* Type comes from `GLYPHS`, a hand-drawn vector stroke alphabet.  Each
  letter is a set of polylines on a 10-wide by 14-tall grid (cap top
  y=1, baseline y=11, descenders to y=14).  A `Pen` turns a line of
  type into thick segments -- each one a filled quad with round caps
  -- and the bold weight simply uses a fatter stroke.  Advance widths
  live in `WIDTHS` (default 8 grid units, plus a 2-unit gap).
* Scenes are painted by small dedicated painters that layer sky
  gradients, ground, buildings, people and props with plain boxes,
  discs and polygons.
* A fixed-seed linear congruential generator sprinkles 9,000
  deterministic paper-grain speckles over the finished page, so the
  newsprint feels printed rather than flat.

Run it with:

    MAKEFUN_OUTPUT_DIR=out python3 main.py

which writes out/entry.png (1024x1024).
"""

import math
import os
import struct
import sys
import zlib

PAGE_W = 1024
PAGE_H = 1024

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
# Every colour on the page lives here under a short name, so a painter
# never spells a raw triple twice.
INK = {
    "paper": (247, 242, 231),      # outer page, warm newsprint
    "card": (250, 246, 238),       # inside of a story card
    "white": (255, 255, 255),
    "black": (20, 20, 20),
    "ink": (28, 28, 26),           # body text
    "navy": (20, 38, 74),          # masthead, top bar, rules
    "navy2": (35, 58, 104),        # lighter navy, OFFICIAL chip
    "red": (176, 30, 36),          # kickers, stat numbers, DATE CHECK
    "brightred": (203, 51, 44),    # hero red, badges, pins
    "reported": (200, 110, 20),    # REPORTED chip
    "gold": (201, 162, 39),        # top-bar accent
    "yellow": (240, 196, 66),      # sun, flag stripe
    "green": (46, 125, 50),        # CONFIRMED chip
    "green2": (106, 176, 76),      # lawn strip, Myanmar ground
    "maroon": (150, 60, 60),       # MIDDLE EAST chip
    "slate": (90, 90, 160),        # E. EUROPE chip
    "steelblue": (40, 110, 130),   # S. & C. ASIA chip
    "teal": (0, 130, 110),         # SE ASIA chip
    "royal": (60, 90, 160),        # N. AMERICA chip
    "umber": (140, 90, 40),        # LATIN AM. chip
    "ochre": (120, 90, 30),        # AFRICA chip
    "pine": (40, 120, 80),         # OCEANIA chip
    "grey": (110, 108, 100),       # source lines
    "rule": (180, 172, 156),       # hairline under hero captions
    "sky": (168, 203, 228),        # sky gradient bottom
    "sky2": (126, 176, 214),       # Bern sky top
    "skyhi": (205, 226, 240),      # sky gradient top
    "sea": (44, 110, 160),         # Hormuz sea top
    "sea2": (28, 84, 132),         # Hormuz sea (unused spare)
    "seadeep": (18, 64, 108),      # Hormuz sea bottom
    "sand": (232, 214, 176),       # hero ground
    "brown": (122, 82, 52),        # buildings, table
    "orange": (224, 122, 42),      # bursts, REPORTED spare
    "tan": (222, 205, 168),        # map land
    "mapsea": (214, 228, 235),     # map ocean
    "steel": (90, 100, 120),       # city buildings
    "steel2": (120, 130, 148),     # lighter steel (unused spare)
    "night": (16, 24, 48),         # night scenes
    "lawn": (70, 140, 90),         # tennis court
    "skin": (232, 190, 150),       # voter heads
    "pants": (40, 40, 40),         # voter legs
}


def rgb(name):
    """Look a palette name up; a raw triple passes straight through."""
    if isinstance(name, tuple):
        return name
    return INK[name]


# ---------------------------------------------------------------------------
# Sheet -- the page at 2x resolution, plus the PNG writer
# ---------------------------------------------------------------------------
class Sheet:
    """One RGB page stored as a flat bytearray at 2x resolution.

    All public methods take coordinates in final (1024) space, floats
    allowed; internally everything is doubled to supersampled pixels.
    """

    SS = 2

    def __init__(self, base="paper"):
        fill = rgb(base)
        self.buf = bytearray(fill * (PAGE_W * self.SS * PAGE_H * self.SS))

    def _set(self, X, Y, colour):
        if 0 <= X < PAGE_W * self.SS and 0 <= Y < PAGE_H * self.SS:
            off = (Y * PAGE_W * self.SS + X) * 3
            r, g, b = rgb(colour)
            self.buf[off] = r
            self.buf[off + 1] = g
            self.buf[off + 2] = b

    def box(self, x, y, w, h, colour):
        """Fill a rectangle given by top-left corner, width, height."""
        X0 = max(0, int(x * self.SS))
        Y0 = max(0, int(y * self.SS))
        X1 = min(PAGE_W * self.SS, int((x + w) * self.SS))
        Y1 = min(PAGE_H * self.SS, int((y + h) * self.SS))
        if X1 <= X0 or Y1 <= Y0:
            return
        r, g, b = rgb(colour)
        span = bytes((r, g, b)) * (X1 - X0)
        for yy in range(Y0, Y1):
            off = (yy * PAGE_W * self.SS + X0) * 3
            self.buf[off:off + len(span)] = span

    def frame(self, x, y, w, h, colour, weight=1):
        """Draw a rectangular outline of the given line weight."""
        self.box(x, y, w, weight, colour)
        self.box(x, y + h - weight, w, weight, colour)
        self.box(x, y, weight, h, colour)
        self.box(x + w - weight, y, weight, h, colour)

    def disc(self, cx, cy, rad, colour):
        """Fill a disc; centre and radius may be fractional."""
        X = int(cx * self.SS)
        Y = int(cy * self.SS)
        R = int(rad * self.SS)
        for yy in range(Y - R, Y + R + 1):
            for xx in range(X - R, X + R + 1):
                if (xx - X) ** 2 + (yy - Y) ** 2 <= R * R:
                    self._set(xx, yy, colour)

    def ring(self, cx, cy, rad, colour, weight=1):
        """Draw a disc outline of the given weight."""
        X = int(cx * self.SS)
        Y = int(cy * self.SS)
        R = int(rad * self.SS)
        T = int(weight * self.SS)
        for yy in range(Y - R, Y + R + 1):
            for xx in range(X - R, X + R + 1):
                d = (xx - X) ** 2 + (yy - Y) ** 2
                if (R - T) ** 2 <= d <= R * R:
                    self._set(xx, yy, colour)

    def poly(self, points, colour):
        """Fill a polygon with a scanline fill; floats allowed."""
        pts = [(x * self.SS, y * self.SS) for x, y in points]
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(PAGE_H * self.SS, int(max(ys)) + 1)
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
                xb = min(PAGE_W * self.SS, int(xs[k + 1]) + 1)
                if xb > xa:
                    r, g, b = rgb(colour)
                    span = bytes((r, g, b)) * (xb - xa)
                    off = (yy * PAGE_W * self.SS + xa) * 3
                    self.buf[off:off + len(span)] = span

    def seg(self, x0, y0, x1, y1, colour, weight=1):
        """Draw a straight segment, `weight` pixels thick in 1024-space."""
        X0, Y0, X1, Y1 = (int(v * self.SS) for v in (x0, y0, x1, y1))
        T = int(weight * self.SS)
        dx = abs(X1 - X0)
        dy = -abs(Y1 - Y0)
        sx = 1 if X0 < X1 else -1
        sy = 1 if Y0 < Y1 else -1
        err = dx + dy
        while True:
            for a in range(T):
                for b in range(T):
                    self._set(X0 + a, Y0 + b, colour)
            if X0 == X1 and Y0 == Y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                X0 += sx
            if e2 <= dx:
                err += dx
                Y0 += sy

    def vshade(self, x, y, w, h, top, bottom):
        """Vertical linear gradient, `top` colour at the top."""
        X0 = max(0, int(x * self.SS))
        Y0 = max(0, int(y * self.SS))
        X1 = min(PAGE_W * self.SS, int((x + w) * self.SS))
        Y1 = min(PAGE_H * self.SS, int((y + h) * self.SS))
        if X1 <= X0 or Y1 <= Y0:
            return
        tr, tg, tb = rgb(top)
        br, bg, bb = rgb(bottom)
        span = max(1, Y1 - Y0 - 1)
        for yy in range(Y0, Y1):
            t = (yy - Y0) / span
            r = int(tr + (br - tr) * t)
            g = int(tg + (bg - tg) * t)
            b = int(tb + (bb - tb) * t)
            row = bytes((r, g, b)) * (X1 - X0)
            off = (yy * PAGE_W * self.SS + X0) * 3
            self.buf[off:off + len(row)] = row

    def grain(self, count=9000, seed=1234567):
        """Deterministic paper grain: fixed-seed LCG speckles.

        Each step picks one supersampled pixel and paints it barely
        darker or lighter than the paper; the same seed always yields
        the same speckles, so the render stays byte-identical.
        """
        state = seed
        dark = (236, 230, 216)
        light = (255, 252, 244)
        for _ in range(count):
            state = (state * 1103515245 + 12345) & 0x7FFFFFFF
            px = state % PAGE_W
            py = (state >> 10) % PAGE_H
            self._set(px * self.SS, py * self.SS,
                     dark if (state & 1) else light)


def _chunk(kind, payload):
    head = kind + payload
    crc = zlib.crc32(head) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + head + struct.pack(">I", crc)


def save_png(path, sheet):
    """Downsample the 2x sheet to 1024x1024 and encode it as a PNG.

    Each final pixel is the plain average of its four supersampled
    pixels; scanlines are stored raw (filter byte 0) and compressed at
    zlib level 9 in a single IDAT chunk.
    """
    raw = bytearray()
    buf = sheet.buf
    stride = PAGE_W * sheet.SS
    for y in range(PAGE_H):
        raw.append(0)
        for x in range(PAGE_W):
            for ch in range(3):
                base = ((y * sheet.SS) * stride + x * sheet.SS) * 3 + ch
                total = (buf[base] + buf[base + 3]
                         + buf[base + stride * 3]
                         + buf[base + stride * 3 + 3])
                raw.append(total // 4)
    ihdr = struct.pack(">IIBBBBB", PAGE_W, PAGE_H, 8, 2, 0, 0, 0)
    blob = b"\x89PNG\r\n\x1a\n"
    blob += _chunk(b"IHDR", ihdr)
    blob += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    blob += _chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(blob)


# ---------------------------------------------------------------------------
# Stroke font -- hand-drawn vector alphabet
# ---------------------------------------------------------------------------
# Each glyph is one string.  Polylines are separated by "|", points inside
# a polyline by spaces, coordinates by commas; decimals are allowed.
# The grid is 10 wide and 14 tall: cap top y=1, baseline y=11, x-height
# top y=4, descenders reach y=14.  A glyph's advance width is looked up
# in WIDTHS (default 8 grid units, plus a 2-unit gap between letters).
GLYPHS = {
    "A": "0,11 5,1 10,11|2.8,6.5 7.2,6.5",
    "B": "1,1 1,11|1,1 7,1 9,3 7,5.5 1,5.5|1,5.5 7,5.5 9,8 7,11 1,11",
    "C": "9,3 7,1 3,1 1,3 1,9 3,11 7,11 9,9",
    "D": "1,1 1,11|1,1 7,1 10,4 10,8 7,11 1,11",
    "E": "1,1 1,11|1,1 9,1|1,6 7,6|1,11 9,11",
    "F": "1,1 1,11|1,1 9,1|1,6 7,6",
    "G": "9,3 7,1 3,1 1,3 1,9 3,11 7,11 9,9 9,6 5.5,6",
    "H": "1,1 1,11|10,1 10,11|1,6 10,6",
    "I": "2,1 8,1|5,1 5,11|2,11 8,11",
    "J": "8,1 8,10 6,11 3,11 1.5,9.5",
    "K": "1,1 1,11|9,1 1,6|4,5 9,11",
    "L": "1,1 1,11|1,11 9,11",
    "M": "1,11 1,1 5,6 9,1 9,11",
    "N": "1,11 1,1 9,11 9,1",
    "O": "3,1 7,1 10,4 10,8 7,11 3,11 1,8 1,4 3,1",
    "P": "1,11 1,1|1,1 7,1 9,3 7,6 1,6",
    "Q": "3,1 7,1 10,4 10,8 7,11 3,11 1,8 1,4 3,1|6,8 10,11",
    "R": "1,11 1,1|1,1 7,1 9,3 7,6 1,6|5,6 9,11",
    "S": "9,3.5 7,1 3,1 1,3.5 1,5 4,6.5 8,6.5 10,8 10,9.5 7,11 3,11 1,9.5",
    "T": "1,1 9,1|5,1 5,11",
    "U": "1,1 1,9 3,11 7,11 9,9 9,1",
    "V": "1,1 5,11 9,1",
    "W": "1,1 2.5,11 5,4 7.5,11 9,1",
    "X": "1,1 9,11|9,1 1,11",
    "Y": "1,1 5,6|9,1 5,6|5,6 5,11",
    "Z": "1,1 9,1|9,1 1,11|1,11 9,11",
    "a": "8.5,4.5 8.5,11|8,5 6,4 3,4 1.5,6 1.5,9 3,11 6,11 8,9.5",
    "b": "1,1 1,11|8,5 6,4 3,4 1.5,6 1.5,9 3,11 6,11 8,9.5",
    "c": "8,5 6,4 3,4 1.5,6 1.5,9 3,11 6,11 8,10",
    "d": "8.5,1 8.5,11|1.5,5 3,4 6,4 8,5 8,9 6,11 3,11 1.5,9",
    "e": "8,5 7,4 3,4 1.5,6 1.5,8 3,10 6,11 8,10|1.5,7 8,7",
    "f": "7,1 4,1 3,2.5 3,11|1.5,5 6,5",
    "g": "8,5 6,4 3,4 1.5,6 1.5,9 3,11 6,11 8,9.5|8,9.5 8,13 6,14 3,14 1.5,13",
    "h": "1,1 1,11|1,7 3,4.5 6,4 8.5,6 8.5,11",
    "i": "3.6,1.2 4.4,2|4,4 4,11",
    "j": "6.6,1.2 7.4,2|7,4 7,13 5,14 3,14",
    "k": "1,1 1,11|8,4 1,8|3.5,6.5 8,11",
    "l": "4,1 4,11",
    "m": "1,11 1,5 3,4 4.5,6 4.5,11|4.5,5 6.5,4 8.5,5 8.5,11",
    "n": "1,11 1,5 3,4 6,4 8,6 8,11",
    "o": "3,4 6,4 8,6 8,9 6,11 3,11 1.5,9 1.5,6 3,4",
    "p": "1,4 1,14|8,5 6,4 3,4 1.5,6 1.5,9 3,11 6,11 8,9.5",
    "q": "8.5,4 8.5,14|1.5,5 3,4 6,4 8,5 8,9 6,11 3,11 1.5,9",
    "r": "1,11 1,4.5|1,6 3,4.5 6,4.5 7.5,5.5",
    "s": "8,5.5 6,4 3,4 1.5,5.5 1.5,7 3.5,8 6.5,8 8,9.5 8,10 6,11 3,11 1.5,9.5",
    "t": "4,1 4,11|2,5 7,5|4,11 6.5,10",
    "u": "1,4 1,9 3,11 6,11 8,9 8,4",
    "v": "1,4 4.5,11 8,4",
    "w": "1,4 2.5,11 4.5,6 6.5,11 8,4",
    "x": "1,4 8,11|8,4 1,11",
    "y": "1,4 4.5,11 8,4|5,10.5 6,13 3.5,14",
    "z": "1,4 8,4|8,4 1,11|1,11 8,11",
    "0": "3,1 7,1 9,3 9,9 7,11 3,11 1,9 1,3 3,1",
    "1": "2,3.5 5.5,1 5.5,11|2,11 9,11",
    "2": "2,3 3,1 7,1 9,3 9,5 5,8 1,11 9,11",
    "3": "2,2 4,1 7,1 9,3 8,5.5 6,6|6,6 8,6.5 9,8 7,11 3,11 1.5,10",
    "4": "0.5,8 6.5,1|0.5,8 8,8|6.5,1 6.5,11",
    "5": "9,1 2,1 1.5,5.5 5,5.5 8,6.5 9,8.5 7,11 3,11 1.5,9.5",
    "6": "9,3 7,1 3,1 1,4 1,9 3,11 7,11 9,9 9,7 7,5.5 3,5.5 1.5,7.5",
    "7": "1,1 9,1|9,1 4,11",
    "8": "3,1 7,1 9,3 7,5.5 3,5.5 1,3 3,1|3,5.5 7,5.5 9,7.5 7,11 3,11 1,9 1,7.5 3,5.5",
    "9": "1,9 3,11 7,11 9,9 9,3 7,1 3,1 1,3 1,5.5 3,6.5 7,6.5 9,5",
    " ": "",
    ".": "4.5,10.5 5.5,11.5",
    ",": "4.5,10.5 5.5,11.5|5,11.5 4,13.5",
    ":": "4.5,3.5 5.5,4.5|4.5,9.5 5.5,10.5",
    ";": "4.5,3.5 5.5,4.5|4.5,9.5 5.5,10.5|5,10.5 4,13",
    "'": "4,1 4.5,4",
    '"': "2.5,1 3,4|6.5,1 7,4",
    "!": "5,1 5,8|4.5,10 5.5,11",
    "?": "2,3 3,1 7,1 9,3 9,5 5,7.5 5,8.5|4.5,10.5 5.5,11.5",
    "-": "1,6 9,6",
    "(": "5,1 3,3 2,6 3,9 5,11",
    ")": "1,1 3,3 4,6 3,9 1,11",
    "/": "8,1 2,11",
    "&": "7,1 4,1 2,3 2,5 5,7 8,10 9,11|8,4 6,4 3,6 2,8 3,10 6,10 8,8",
    "%": "2,1 2,4|8,7 8,11|8,1 2,11",
    "+": "5,3 5,9|2,6 8,6",
    "=": "1,4 9,4|1,8 9,8",
    "*": "5,1 5,9|1,3 9,7|9,3 1,7",
    "#": "3,1 3,11|7,1 7,11|1,4 9,4|1,8 9,8",
    "@": "8,2 5,1 2,3 2,9 4,11 8,11 9,8 9,5 6,5 5,7 5,11",
    "$": "8,3 6,1 3,1 1.5,3 1.5,5 4,6.5 7,6.5 8.5,8 8.5,10 6,11 3,11 1,9.5|5,0.5 5,12.5",
    "_": "1,12.5 9,12.5",
    "<": "8,1 2,6 8,11",
    ">": "2,1 8,6 2,11",
    "[": "8,1 2,1 2,11 8,11",
    "]": "2,1 8,1 8,11 2,11",
    "·": "4.5,5.5 5.5,6.5",
    "•": "3.5,5 6.5,5 6.5,8 3.5,8 3.5,5",
    "~": "1,6 3,4 5,6 7,8 9,6",
}

# Advance widths in grid units, grouped by value (default 8).  Narrow
# letters and punctuation take less room; m, w and the wide symbols
# take more.  The gap between letters is always width + 2.
WIDTHS = {
    " ": 4, "'": 3, ".": 4, ",": 4, ":": 4, ";": 4, "!": 4,
    "(": 5, ")": 5, "[": 5, "]": 5, "t": 5, "f": 5, "j": 5,
    "r": 5, "i": 4, "l": 4, "I": 4, "-": 6, "/": 6, '"': 6,
    "·": 4, "•": 5, "m": 9, "w": 9, "M": 9, "W": 9, "@": 9,
    "%": 9, "#": 9, "&": 9,
}


def _parse_glyph(spec):
    """Turn one compact glyph string into a list of polylines."""
    if not spec:
        return []
    out = []
    for part in spec.split("|"):
        pts = []
        for tok in part.split():
            xs, ys = tok.split(",")
            pts.append((float(xs), float(ys)))
        if len(pts) >= 2:
            out.append(pts)
        elif len(pts) == 1:
            out.append([pts[0], pts[0]])
    return out


# Parse every glyph once at import time; the compact strings above stay
# the single source of truth.
STROKES = {ch: _parse_glyph(spec) for ch, spec in GLYPHS.items()}


def _advance(ch):
    return WIDTHS.get(ch, 8)


class Pen:
    """Typesets text with the stroke alphabet, straight onto a Sheet.

    A glyph is drawn at cap height `size`: grid units scale by
    size / 10, grid point (1, 1) lands on the cap-top-left corner, and
    each stroke becomes a thick segment -- a filled quad with round
    caps.  The bold weight uses a 1.45x fatter stroke.  Unknown
    characters fall back to the "?" glyph; a space draws nothing but
    still advances.
    """

    def width(self, text, size, bold=False):
        """Pixel width of `text` at the given cap-height `size`."""
        return sum((_advance(ch) + 2) * size / 10.0 for ch in text)

    def wrap(self, text, size, max_width):
        """Greedy word wrap; returns a list of lines that fit."""
        words = text.split(" ")
        lines = []
        cur = ""
        for word in words:
            trial = word if not cur else cur + " " + word
            if self.width(trial, size) <= max_width:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines

    def draw(self, sheet, x, y, text, size, colour, bold=False,
             align="left"):
        """Draw `text` with its cap top at (x, y); returns the end x."""
        if not text:
            return x
        if align == "center":
            x = x - self.width(text, size, bold) / 2
        elif align == "right":
            x = x - self.width(text, size, bold)
        cx = x
        for ch in text:
            cx += self._glyph(sheet, cx, y, ch, size, colour, bold)
        return cx

    def _glyph(self, sheet, x, y, ch, size, colour, bold):
        strokes = STROKES.get(ch)
        if strokes is None:
            strokes = STROKES["?"]
        sc = size / 10.0
        wsub = max(2, int(round(size * 0.17 * 2 * (1.45 if bold else 1.0))))
        for stroke in strokes:
            pts = [(x + (px - 1) * sc, y + (py - 1) * sc)
                   for px, py in stroke]
            for a, b in zip(pts, pts[1:]):
                self._segment(sheet, a[0], a[1], b[0], b[1], wsub, colour)
            if len(pts) == 1:
                sheet.disc(pts[0][0], pts[0][1], wsub / 4 + 0.3, colour)
        return (_advance(ch) + 2) * sc

    def _segment(self, sheet, x0, y0, x1, y1, wsub, colour):
        """One thick segment: a quad plus a round cap at each end."""
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 0.01:
            sheet.disc(x0, y0, wsub / 4 + 0.4, colour)
            return
        nx = -dy / ln * wsub / 4
        ny = dx / ln * wsub / 4
        sheet.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                    (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], colour)
        r = wsub / 4
        sheet.disc(x0, y0, r, colour)
        sheet.disc(x1, y1, r, colour)


PEN = Pen()


def text_block(sheet, x, y, lines, size, colour, bold=False, leading=None):
    """Draw several lines starting at cap-top `y`; returns the next y."""
    if leading is None:
        leading = size * 1.45
    for line in lines:
        PEN.draw(sheet, x, y, line, size, colour, bold=bold)
        y += leading
    return y


# ---------------------------------------------------------------------------
# Story data
# ---------------------------------------------------------------------------
# One pipe-delimited line per story.  Fields:
#   heroes: kicker | status | status-ink | headline | body
#           | why-it-matters (with its own lead-in) | source | caption
#   cards:  number | kicker | status | status-ink | headline | body | source
#   also:   number | full line, source in parentheses included
# Keeping the copy in plain strings makes the whole newsroom easy to
# proofread against the day's wires.
HEROES = [
    "MADRID - ELECTION|REPORTED|reported|Spain votes in a snap election"
    "|38.7m voters choose 350 seats; 176 is a majority."
    "|WHY IT MATTERS  First far-right Vox in government since Franco."
    "|EL PAIS - REUTERS|350 SEATS - POLLS TO 20:00",
    "STRAIT OF HORMUZ - WAR|CLAIM|red|Two tankers hit mines off Hormuz"
    "|A supertanker hit a mine north of Khasab."
    "|WHY IT MATTERS  The Gulf's oil route is shut by war until a hull is named."
    "|IRGC - REUTERS|TWO TANKERS - CLAIM",
    "TAIPEI - ELECTION|CONFIRMED|green|KMT keeps Taipei; DPP doubles map"
    "|KMT 11 of 22, DPP 10; YES votes 7,434,677."
    "|WHY IT MATTERS  The DPP's best local night in a decade."
    "|CEC FINAL TALLY - TAIPEI TIMES|KMT 11 - DPP 10",
]

CARDS = [
    "4|MELBOURNE - ELECTION|CONFIRMED|green|Coalition wins big in Victoria"
    "|Wilson, 36, to be premier.|ABC - AAP",
    "5|JERUSALEM - POLITICS|REPORTED|reported|Netanyahu offers Eisenkot first turn"
    "|Rotation talks open in Herzliya.|REUTERS - BBC",
    "6|ASADABAD - DISASTER|CONFIRMED|green|School blast toll: 10 dead, 110 hurt"
    "|Depot blast blamed on negligence.|AP - BBC",
    "7|MOE BYE - WAR|REPORTED|reported|Strikes kill 21 at a wedding"
    "|60 dead in three days of raids.|AFP - BBC",
    "8|GAZA CITY - WAR|REPORTED|reported|Funerals for two MSF watchmen"
    "|MSF's staff toll reaches 17.|MSF - REUTERS",
    "9|KYIV - WAR|OFFICIAL|navy2|Ukraine counts 162 drones overnight"
    "|141 downed; 7 killed in Nizhyn.|AP - UKRAINE AF",
    "10|LOS ANGELES - QUAKE|CONFIRMED|green|M5.0 quake rattles Los Angeles"
    "|40 aftershocks; no major damage.|USGS - CNN",
    "11|BERN - REFERENDUM|CONFIRMED|green|Swiss vote on four questions"
    "|VAT, fireworks, tax, arms.|SWI - REUTERS",
    "12|TIRANA - UNREST|REPORTED|reported|Tear gas at Tirana protest"
    "|Rama quit demanded; 30 hurt.|REUTERS - AFP",
    "13|BOLOGNA - TENNIS|CONFIRMED|green|Spain face Italy in Davis Cup final"
    "|Alcaraz led Spain past Britain 2-0.|ATP - DAVIS CUP",
    "14|LUSAIL - MOTOR RACING|CONFIRMED|green|Russell on pole for Qatar Grand Prix"
    "|Russell 1:21.695, by 0.128s.|FIA - FORMULA 1",
]

ALSO = [
    "15|Piura: floods hit city; toll 34 (Al Jazeera)",
    "16|Geneva: Gukesh-Sindarov game 5 (Chess.com)",
    "17|Cape Canaveral: Cygnus lifts off (NASA)",
    "18|Kamchatka: M6.7 quake strikes at 01:15 (USGS)",
    "19|London: UK net migration lowest since 1997 (ONS)",
    "20|Paris: far-right vigilantes inflamed unrest (NYT)",
    "21|Sao Paulo: men duped to fight for Russia (NYT)",
    "22|New Delhi: 97 seats change (NDTV)",
    "23|Beijing: Taiwan landing drills tested (Wire)",
    "24|Krasnodar: Kyiv drones hit a refinery (Reuters)",
    "25|Moscow: 1,246 drones downed (Reuters)",
    "26|Riyadh: Saudi stops 3 Houthi missiles (SPA)",
    "27|Tbilisi: thousands rally for Europe (Euronews)",
    "28|Beijing: \"reunification\" line (Al Jazeera)",
    "29|New Delhi: WHO flags measles gap (WHO)",
    "30|US East Coast: storm floods, 160k dark (AP)",
    "31|Manchester: Brentford thrash United 4-0 (BBC)",
    "32|Nizhyn: rescue ends - 7 dead, 1 alive (AP)",
    "33|New York: Macy's 100th parade sets off (AP)",
    "34|Dhaka: Mushfiqur Rahim to retire in Feb (myKhel)",
    "35|Lagos: Senator Adebutu dies at 56 (Wire)",
    "36|Honduras: bus plunges into ravine, 9 killed (AP)",
]

STATS = [
    "38.7M|Spaniards vote today",
    "7,434,677|yes votes, Taiwan",
    "11 of 22|posts won by KMT",
    "10 - 110|dead, hurt in Kunar",
    "21|killed at the wedding",
    "5.0|magnitude, LA quake",
]

REGIONS = [
    "EUROPE 7|brightred",
    "MIDDLE EAST 5|maroon",
    "E. EUROPE 7|slate",
    "EAST ASIA 3|navy2",
    "S. & C. ASIA 4|steelblue",
    "SE ASIA 1|teal",
    "N. AMERICA 4|royal",
    "LATIN AM. 3|umber",
    "AFRICA 1|ochre",
    "OCEANIA 1|pine",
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

# Rough continent outlines as (longitude, latitude) points, and the
# numbered pins as (story, longitude, latitude).
LAND = [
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

MAP_PINS = [
    (1, -3.7, 40.4), (2, 56.5, 26.6), (3, 121.5, 25.0),
    (4, 145.0, -37.8), (5, 35.2, 31.8), (6, 71.1, 34.9),
    (7, 97.1, 19.6), (8, 34.5, 31.5), (9, 30.5, 50.5),
    (10, -118.2, 34.0), (11, 7.4, 46.9), (12, 19.8, 41.3),
    (13, 11.3, 44.5), (14, 51.5, 25.4),
]


# ---------------------------------------------------------------------------
# Scene helpers
# ---------------------------------------------------------------------------
def cloud(sheet, x, y, w, colour="white"):
    """A puffy cloud: three discs on a flat base."""
    sheet.disc(x + w * 0.25, y + w * 0.12, w * 0.16, colour)
    sheet.disc(x + w * 0.5, y, w * 0.2, colour)
    sheet.disc(x + w * 0.75, y + w * 0.12, w * 0.16, colour)
    sheet.box(x, y + w * 0.08, w, w * 0.14, colour)


def sun(sheet, x, y, r, colour="yellow"):
    """A disc sun with a pale halo ring."""
    sheet.disc(x, y, r, colour)
    sheet.ring(x, y, r + 2, (240, 210, 110), 1)


def waves(sheet, x, y, w, h, colour="white"):
    """Three staggered rows of short white dashes on the sea."""
    for row in range(3):
        yy = y + row * h // 3 + h // 6
        for k in range(4):
            xx = x + k * w // 4 + (w // 8 if row % 2 else 0)
            sheet.seg(xx, yy, xx + w // 8, yy, colour, 1)


def person(sheet, x, base, h, shirt, pants="pants", skin="skin"):
    """A standing figure: round head, shirt, dark legs."""
    head = max(3, h // 5)
    sheet.disc(x, base - h + head, head, skin)
    sheet.box(x - h // 6, base - h + 2 * head, h // 3, h - 2 * head, shirt)
    sheet.box(x - h // 6, base - h // 5, h // 3, h // 5, pants)


def ballot_box(sheet, x, y, w, h, colour="navy", label=None):
    """A ballot box: shadow, body, lid, slot and a half-in paper."""
    sheet.box(x + 2, y + h + 2, w, 3, (200, 192, 172))
    sheet.box(x, y + h // 5, w, h - h // 5, colour)
    sheet.box(x - w // 12, y, w + w // 6, h // 5, colour)
    sheet.box(x + w // 4, y + h // 10, w // 2, max(2, h // 14), "paper")
    sheet.box(x + w // 3, y - h // 4, w // 5, h // 4, "white")
    sheet.frame(x + w // 3, y - h // 4, w // 5, h // 4, "navy", 1)
    sheet.seg(x + w // 3 + 2, y - h // 8, x + w // 2, y - h // 20, "red", 2)
    sheet.seg(x + w // 2, y - h // 20, x + w // 3 + w // 5 - 2,
              y - h // 4 + 2, "red", 2)
    if label and w >= 50:
        PEN.draw(sheet, x + w // 2, y + h // 2 - 4, label, 8, "white",
                 align="center")


def check_mark(sheet, x, y, s, colour):
    """A bold tick: short arm down-right, long arm up-right."""
    sheet.seg(x, y + s // 2, x + s // 3, y + s, colour, 3)
    sheet.seg(x + s // 3, y + s, x + s, y, colour, 3)


def flag_spain(sheet, x, y, w, h):
    """Red-yellow-red horizontal stripes, 1:2:1."""
    sheet.box(x, y, w, h // 4, "brightred")
    sheet.box(x, y + h // 4, w, h // 2, "yellow")
    sheet.box(x, y + 3 * h // 4, w, h // 4, "brightred")


def tanker(sheet, x, y, w, h):
    """A container ship: red hull, dark keel, bridge, coloured boxes."""
    hull = h * 2 // 3
    sheet.poly([(x, y + h - hull), (x + w, y + h - hull),
                (x + w - w // 10, y + h), (x + w // 10, y + h)],
               "brightred")
    sheet.poly([(x + w // 10, y + h), (x + w - w // 10, y + h),
                (x + w - w // 8, y + h - 4), (x + w // 8, y + h - 4)],
               (150, 30, 26))
    sheet.box(x + w // 12, y + h - hull - h // 6, w * 5 // 6, h // 6,
              (90, 30, 28))
    sheet.box(x + w * 2 // 3, y + h - hull - h // 3, w // 6, h // 3, "white")
    sheet.box(x + w * 2 // 3, y + h - hull - h // 3, w // 6, h // 12, "navy")
    for i in range(4):
        cx = x + w // 8 + i * w // 5
        sheet.box(cx, y + h - hull - h // 4, w // 7, h // 4,
                  ("gold", "green2", (70, 130, 180), "orange")[i % 4])
    sheet.box(x + w // 8, y + h - hull - h // 5, w // 10, h // 5,
              (60, 60, 60))


def mine(sheet, cx, cy, r):
    """A sea mine: eight spikes, black disc, grey glint."""
    for a in range(8):
        ang = a * 3.14159 / 4
        sheet.seg(cx, cy, int(cx + (r + 5) * math.cos(ang)),
                  int(cy + (r + 5) * math.sin(ang)), "black", 2)
    sheet.disc(cx, cy, r, "black")
    sheet.disc(cx - r // 3, cy - r // 3, max(1, r // 4), (90, 90, 90))


def burst(sheet, cx, cy, r):
    """An eight-point starburst with a yellow heart."""
    pts = []
    for i in range(16):
        ang = i * 3.14159 / 8
        rr = r if i % 2 == 0 else r // 2
        pts.append((int(cx + rr * math.cos(ang)),
                    int(cy + rr * math.sin(ang))))
    sheet.poly(pts, "orange")
    sheet.disc(cx, cy, max(2, r // 3), "yellow")


def smoke(sheet, cx, cy, r, colour=(150, 150, 150)):
    """Three grey puffs drifting up and right."""
    sheet.disc(cx, cy, r, colour)
    sheet.disc(cx + r, cy - r // 2, int(r * 0.8), (170, 170, 170))
    sheet.disc(cx - r, cy - r // 3, int(r * 0.7), (130, 130, 130))


def building(sheet, x, y, w, h, colour, lit="white"):
    """A block with a pale edge and a grid of lit windows."""
    sheet.box(x, y, w, h, colour)
    sheet.box(x, y, 2, h, (255, 255, 255))
    for wy in range(y + 4, y + h - 4, 8):
        for wx in range(x + 4, x + w - 4, 8):
            sheet.box(wx, wy, 3, 4, lit)


def bars(sheet, x, y, w, h, vals, cols):
    """A tiny two-bar chart with white caps."""
    n = len(vals)
    bw = w // (n * 2)
    mx = max(vals)
    for i, v in enumerate(vals):
        bh = int(h * v / mx)
        sheet.box(x + i * 2 * bw + bw // 2, y + h - bh, bw, bh, cols[i])
        sheet.box(x + i * 2 * bw + bw // 2, y + h - bh, bw, 2, "white")


def f1car(sheet, x, y, w):
    """A low red formula car, nose to the right."""
    h = w // 4
    sheet.box(x, y + h // 3, w, h // 3, "brightred")
    sheet.poly([(x + w // 4, y + h // 3), (x + w // 2, y),
                (x + w * 3 // 5, y), (x + w // 2, y + h // 3)], "brightred")
    sheet.box(x + w - w // 8, y, w // 10, h, "navy")
    sheet.disc(x + w // 5, y + h, max(3, h // 2), "black")
    sheet.disc(x + w * 4 // 5, y + h, max(3, h // 2), "black")
    sheet.disc(x + w // 2, y + h // 6, max(2, h // 4), "white")


def crack(sheet, x, y, w, colour="ink"):
    """A zigzag crack across the ground."""
    pts = [(x, y), (x + w // 5, y + 5), (x + w * 2 // 5, y - 3),
           (x + w * 3 // 5, y + 6), (x + w * 4 // 5, y - 2), (x + w, y + 4)]
    for i in range(len(pts) - 1):
        sheet.seg(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                  colour, 2)


# ---------------------------------------------------------------------------
# Hero scenes (104 px tall)
# ---------------------------------------------------------------------------
def scene_spain(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h * 3 // 4, "skyhi", "sky")
    flag_spain(sheet, x, y, w, h // 3)
    cloud(sheet, x + w * 2 // 3, y + h // 10, w // 5)
    sheet.box(x, y + h * 3 // 4, w, h // 4, "sand")
    sheet.box(x, y + h * 3 // 4, w, 2, (200, 180, 140))
    ballot_box(sheet, x + w // 12, y + h * 2 // 5, w // 5, h // 2,
               label="VOTA")
    cols = ["brightred", "navy2", "green", "gold", (120, 60, 120)]
    for i in range(5):
        person(sheet, x + w * (45 + i * 10) // 100, y + h * 3 // 4 + 2,
               h // 2, cols[i])
    check_mark(sheet, x + w * 3 // 4, y + h // 8, h // 4, "green")


def scene_hormuz(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h * 2 // 5, "skyhi", "sky")
    sun(sheet, x + w // 8, y + h // 8, h // 10)
    cloud(sheet, x + w * 3 // 5, y + h // 12, w // 5)
    sheet.vshade(x, y + h * 2 // 5, w, h * 3 // 5, "sea", "seadeep")
    sheet.box(x, y + h * 2 // 5, w, 3, "white")
    tanker(sheet, x + w // 8, y + h // 4, w * 3 // 5, h // 3)
    mine(sheet, x + w * 5 // 6, y + h * 2 // 3, max(6, h // 12))
    burst(sheet, x + w * 3 // 4, y + h // 3, max(8, h // 8))
    smoke(sheet, x + w * 3 // 4, y + h // 4, h // 10)
    waves(sheet, x + w // 20, y + h * 4 // 5, w // 5, h // 8)
    waves(sheet, x + w // 2, y + h * 7 // 8, w // 4, h // 8)


def scene_taiwan(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h * 3 // 4, "skyhi", "sky")
    cloud(sheet, x + w // 8, y + h // 10, w // 5)
    sheet.box(x, y + h * 3 // 4, w, h // 4, "sand")
    tx = x + w * 3 // 5
    for i in range(5):
        bw = w // 10 - i * w // 70
        by = y + h // 5 + i * h // 12
        sheet.box(tx - bw // 2, by, bw, h // 12, "navy2")
        sheet.box(tx - bw // 4, by + 2, max(2, bw // 6), 3, (200, 220, 240))
        sheet.box(tx + bw // 8, by + 2, max(2, bw // 6), 3, (200, 220, 240))
    sheet.box(tx - 2, y + h // 12, 4, h // 10, "navy2")
    building(sheet, x + w // 20, y + h // 2, w // 5, h // 4, "steel")
    building(sheet, x + w * 4 // 5, y + h * 3 // 5, w // 6, h // 5, "steel")
    ballot_box(sheet, x + w // 8, y + h * 3 // 5, w // 5, h // 3)
    bars(sheet, x + w * 3 // 8, y + h // 3, w // 4, h // 2, (11, 10),
         ("navy2", "green"))
    check_mark(sheet, x + w * 7 // 8, y + h // 8, h // 5, "green")


# ---------------------------------------------------------------------------
# Pictured-card scenes (46 px tall)
# ---------------------------------------------------------------------------
def scene_melbourne(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h, "skyhi", "sky")
    cloud(sheet, x + w // 2, y + 4, w // 4)
    building(sheet, x + w // 10, y + h // 3, w // 5, h * 2 // 3, "navy2")
    building(sheet, x + w * 2 // 5, y + h // 5, w // 4, h * 4 // 5, "steel")
    building(sheet, x + w * 3 // 4, y + h // 2, w // 6, h // 2, "brown")
    sheet.box(x, y + h * 5 // 6, w, h // 6, "green2")
    sheet.box(x + w // 2, y + 4, w // 3, h // 5, "brightred")
    sheet.box(x + w // 2, y + 4 + h // 10, w // 3, h // 10, "white")


def scene_jerusalem(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h * 2 // 3, (250, 235, 200), "sand")
    sun(sheet, x + w * 5 // 6, y + h // 6, h // 8)
    building(sheet, x + w // 8, y + h // 4, w // 5, h * 3 // 4,
             (200, 180, 140))
    sheet.box(x + w // 3, y + h * 3 // 5, w // 3, h // 8, "brown")
    person(sheet, x + w * 2 // 5, y + h * 3 // 5, h // 3, "navy2")
    person(sheet, x + w * 3 // 5, y + h * 3 // 5, h // 3, (60, 60, 60))
    sheet.box(x, y + h * 5 // 6, w, h // 6, (210, 190, 160))


def scene_kunar(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h, "skyhi", "sky")
    sheet.box(x, y + h // 2, w // 2, h // 2, (210, 190, 160))
    sheet.box(x + w // 2, y + h * 3 // 5, w // 3, h * 2 // 5,
              (180, 160, 130))
    smoke(sheet, x + w * 3 // 4, y + h // 4, h // 5)
    smoke(sheet, x + w * 2 // 3, y + h // 3, h // 6)
    sheet.box(x, y + h * 5 // 6, w, h // 6, (140, 120, 100))


def scene_myanmar(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h, "skyhi", "sky")
    sheet.box(x + w // 8, y + h // 2, w // 3, h // 3, "brown")
    sheet.poly([(x + w // 12, y + h // 2), (x + w // 4, y + h // 4),
                (x + w * 5 // 12, y + h // 2)], "brightred")
    burst(sheet, x + w * 2 // 3, y + h // 3, h // 5)
    smoke(sheet, x + w * 3 // 4, y + h // 5, h // 7)
    sheet.box(x, y + h * 5 // 6, w, h // 6, "green2")


def scene_gaza(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h, (60, 70, 100), "night")
    building(sheet, x + w // 10, y + h // 3, w // 4, h * 2 // 3,
             (40, 45, 70))
    building(sheet, x + w // 2, y + h // 2, w // 3, h // 2, (50, 55, 80))
    sheet.box(x + w * 4 // 5, y + h // 4, 3, h // 2, (200, 200, 200))
    sheet.box(x + w * 4 // 5, y + h // 4, w // 8, h // 6, "white")
    sheet.disc(x + w // 4, y + h // 6, 3, "yellow")
    sheet.disc(x + w * 3 // 5, y + h // 8, 2, "yellow")
    sheet.box(x, y + h * 5 // 6, w, h // 6, (30, 32, 48))


def scene_kyiv(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h, "night", (30, 36, 64))
    for sx, sy in ((w // 6, h // 5), (w // 2, h // 8), (w * 5 // 6, h // 4),
                   (w // 3, h // 3), (w * 2 // 3, h // 6)):
        sheet.disc(x + sx, y + sy, 2, "white")
    for dx in range(3):
        cx = x + w * (2 + dx * 3) // 10
        cy = y + h // 2 + dx * 4
        sheet.seg(cx - 4, cy - 4, cx + 4, cy + 4, "white", 1)
        sheet.seg(cx + 4, cy - 4, cx - 4, cy + 4, "white", 1)
        sheet.seg(cx, cy, cx + 10, cy + 6, "gold", 1)
    burst(sheet, x + w * 3 // 4, y + h * 3 // 4, h // 6)
    sheet.box(x, y + h * 5 // 6, w, h // 6, (30, 30, 40))


def scene_la(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h, "skyhi", "sky")
    cloud(sheet, x + w // 2, y + 4, w // 4)
    sheet.box(x + w // 10, y + h // 3, w // 5, h * 2 // 3, "steel")
    sheet.box(x + w // 2, y + h // 4, w // 4, h * 3 // 4, "navy2")
    sheet.seg(x + w // 2, y + h // 4, x + w // 2 + 8, y + h, "navy2", 2)
    sheet.box(x, y + h * 3 // 4, w, h // 4, "sand")
    crack(sheet, x + w // 10, y + h * 3 // 4 + 4, w * 4 // 5)


def scene_bern(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h, "sky2", "sky")
    sheet.box(x, y + h * 3 // 4, w, h // 4, "green2")
    ballot_box(sheet, x + w // 10, y + h // 3, w // 4, h // 2)
    for i in range(4):
        bx = x + w * (45 + i * 12) // 100
        sheet.box(bx, y + h // 2, w // 10, h // 4, "white")
        sheet.frame(bx, y + h // 2, w // 10, h // 4, "navy", 1)
        sheet.box(bx + 2, y + h // 2 + 3, w // 10 - 4, 2,
                  "brightred" if i % 2 else "navy2")
    sheet.disc(x + w * 5 // 6, y + h // 4, h // 8, "brightred")
    sheet.box(x + w * 5 // 6 - 4, y + h // 4 - 2, 8, 3, "white")
    sheet.box(x + w * 5 // 6 - 1, y + h // 4 - 5, 3, 8, "white")


def scene_tirana(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h, "skyhi", "sky")
    building(sheet, x + w // 10, y + h // 3, w // 4, h * 2 // 3,
             (120, 110, 100))
    building(sheet, x + w // 2, y + h // 5, w // 3, h * 4 // 5, "brown")
    smoke(sheet, x + w * 3 // 4, y + h // 3, h // 5)
    smoke(sheet, x + w * 2 // 3, y + h // 2, h // 6)
    for i in range(6):
        person(sheet, x + w * (15 + i * 12) // 100, y + h - 2, h // 4,
               ("brightred", "navy2", "green", "gold", (120, 60, 120),
                (60, 60, 60))[i])


def scene_bologna(sheet, x, y, w, h):
    sheet.box(x, y, w, h, "lawn")
    sheet.box(x, y + h // 2, w, 3, "white")
    sheet.seg(x + w // 2, y + h // 2, x + w // 2, y + h, "white", 1)
    person(sheet, x + w // 4, y + h * 3 // 4, h // 2, "brightred")
    sheet.seg(x + w // 4, y + h // 3, x + w // 4 + 14, y + h // 4, "brown", 2)
    sheet.disc(x + w * 3 // 4, y + h // 4, 4, "yellow")
    sheet.box(x, y, w, h // 6, (200, 220, 240))


def scene_lusail(sheet, x, y, w, h):
    sheet.vshade(x, y, w, h, "night", (36, 40, 66))
    for lx in (w // 8, w * 7 // 8):
        sheet.box(x + lx, y + 4, 3, h // 3, (150, 150, 150))
        sheet.disc(x + lx + 1, y + 6, 5, "yellow")
    sheet.box(x, y + h * 2 // 3, w, h // 3, (50, 50, 60))
    f1car(sheet, x + w // 4, y + h // 4, w // 3)
    sheet.disc(x + w * 3 // 4, y + h // 5, 3, "white")
    sheet.disc(x + w // 5, y + h // 6, 2, "white")


SCENE_MAP = {
    "spain": scene_spain, "hormuz": scene_hormuz, "taiwan": scene_taiwan,
    "melbourne": scene_melbourne, "jerusalem": scene_jerusalem,
    "kunar": scene_kunar, "myanmar": scene_myanmar, "gaza": scene_gaza,
    "kyiv": scene_kyiv, "la": scene_la, "bern": scene_bern,
    "tirana": scene_tirana, "bologna": scene_bologna, "lusail": scene_lusail,
}

CARD_SCENE = {
    4: "melbourne", 5: "jerusalem", 6: "kunar", 7: "myanmar",
    8: "gaza", 9: "kyiv", 10: "la", 11: "bern",
    12: "tirana", 13: "bologna", 14: "lusail",
}


# ---------------------------------------------------------------------------
# World map
# ---------------------------------------------------------------------------
def paint_map(sheet, x, y, w, h):
    """The WHERE IT HAPPENED panel: sea, land, numbered pins."""
    sheet.box(x, y, w, h, "mapsea")
    sheet.frame(x, y, w, h, "navy", 1)

    def proj(lon, lat):
        px = x + int((lon + 170) / 360 * w)
        py = y + int((76 - lat) / 132 * h)
        return (px, py)

    for cont in LAND:
        sheet.poly([proj(lon, lat) for lon, lat in cont], "tan")
    for num, lon, lat in MAP_PINS:
        px, py = proj(lon, lat)
        sheet.disc(px, py, 7, "red")
        sheet.ring(px, py, 7, "white", 1)
        s = str(num)
        PEN.draw(sheet, px - PEN.width(s, 7) / 2, py - 4, s, 7, "white")


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
def draw_chip(sheet, x_right, y, label, colour):
    """A small coloured status chip, right-aligned at `x_right`."""
    w = PEN.width(label, 7) + 8
    x0 = x_right - w
    sheet.box(x0, y, w, 12, colour)
    PEN.draw(sheet, x0 + 4, y + 2, label, 7, "white")
    return w


def paint_top(sheet):
    """Top bar, masthead, subhead, stat strip, region chips, UTC strip."""
    sheet.box(0, 0, PAGE_W, 24, "navy")
    PEN.draw(sheet, 16, 8, "THE WORLD IN ONE DAY", 9, "white", bold=True)
    right = "36 DATED STORIES - 10 REGIONS - ALL FROM SUNDAY 29 NOVEMBER 2026"
    PEN.draw(sheet, PAGE_W - 16 - PEN.width(right, 9), 8, right, 9, "gold")
    PEN.draw(sheet, 16, 30, "Sunday 29 November 2026", 40, "navy", bold=True)
    PEN.draw(sheet, 16, 86,
             "Spain votes - Iran claims two tankers mined off Hormuz "
             "- Taiwan final count",
             12, "red")
    sheet.seg(16, 106, PAGE_W - 16, 106, "navy", 2)
    # Stat strip: six boxes, number on top, label underneath.
    for i, spec in enumerate(STATS):
        num, label = spec.split("|")
        x = 17 + i * 166
        sheet.box(x, 110, 160, 46, "card")
        sheet.frame(x, 110, 160, 46, "navy", 1)
        PEN.draw(sheet, x + 80, 116, num, 15, "red", bold=True,
                 align="center")
        PEN.draw(sheet, x + 80, 138, label, 7.5, "ink", align="center")
    # Region chips, centred as one row.
    parsed = [spec.split("|") for spec in REGIONS]
    total = sum(PEN.width(t, 8) + 12 for t, _ in parsed) + 9 * 5
    cx = (PAGE_W - total) // 2
    for t, col in parsed:
        w = PEN.width(t, 8) + 12
        sheet.box(cx, 160, w, 14, col)
        PEN.draw(sheet, cx + 6, 163, t, 8, "white")
        cx += w + 5
    # UTC strip: one centred line.
    sheet.box(0, 178, PAGE_W, 22, "navy")
    PEN.draw(sheet, PAGE_W // 2, 184, UTC_STRIP, 8, "white", align="center")


def paint_hero(sheet, x, y, spec, scene_name):
    """One hero column: scene, caption, kicker, headline, body, why."""
    kicker, status, status_ink, headline, body, why, source, caption = \
        spec.split("|")
    sheet.box(x, y, 330, 250, "card")
    sheet.frame(x, y, 330, 250, "navy", 1)
    SCENE_MAP[scene_name](sheet, x + 1, y + 1, 328, 104)
    sheet.box(x + 1, y + 104, 328, 14, "white")
    sheet.seg(x + 1, y + 118, x + 329, y + 118, "rule", 1)
    PEN.draw(sheet, x + 165, y + 107, caption, 8, "navy", bold=True,
             align="center")
    PEN.draw(sheet, x + 8, y + 123, kicker, 8, "red")
    draw_chip(sheet, x + 330 - 8, y + 122, status, status_ink)
    yy = y + 136
    for line in PEN.wrap(headline, 14.5, 314)[:2]:
        PEN.draw(sheet, x + 8, yy, line, 14.5, "ink", bold=True)
        yy += 22.5
    yy = y + 183
    for line in PEN.wrap(body, 10.5, 314)[:2]:
        PEN.draw(sheet, x + 8, yy, line, 10.5, "ink")
        yy += 15.75
    yy = y + 216
    for line in PEN.wrap(why, 8, 314)[:2]:
        PEN.draw(sheet, x + 8, yy, line, 8, "ink")
        yy += 11.5
    PEN.draw(sheet, x + 8, y + 241, source, 7.5, "grey")


def paint_card(sheet, x, y, spec):
    """One pictured card: numbered scene, kicker, headline, body, source."""
    num, kicker, status, status_ink, headline, body, source = \
        spec.split("|")
    num = int(num)
    sheet.box(x, y, 244, 138, "card")
    sheet.frame(x, y, 244, 138, "navy", 1)
    SCENE_MAP[CARD_SCENE[num]](sheet, x + 1, y + 1, 242, 46)
    sheet.disc(x + 11, y + 11, 9, "red")
    sheet.ring(x + 11, y + 11, 9, "white", 1)
    s = str(num)
    PEN.draw(sheet, x + 11 - PEN.width(s, 7) / 2, y + 8, s, 7, "white")
    PEN.draw(sheet, x + 6, y + 51, kicker, 7.5, "red")
    draw_chip(sheet, x + 244 - 6, y + 50, status, status_ink)
    yy = y + 63
    for line in PEN.wrap(headline, 11, 232)[:2]:
        PEN.draw(sheet, x + 6, yy, line, 11, "ink", bold=True)
        yy += 17
    yy = y + 98
    for line in PEN.wrap(body, 10, 232)[:2]:
        PEN.draw(sheet, x + 6, yy, line, 10, "ink")
        yy += 15
    PEN.draw(sheet, x + 6, y + 128, source, 7.5, "grey")


def paint_also(sheet):
    """ALSO header + 22 more dated stories in three columns."""
    PEN.draw(sheet, 16, 880,
             "ALSO ON SUNDAY 29 NOVEMBER - 22 MORE DATED STORIES",
             8.5, "navy", bold=True)
    # HOW SURE legend, built right-to-left from the page edge.
    lx = PAGE_W - 16
    for label, col in (("CLAIM", "red"), ("REPORTED", "reported"),
                       ("OFFICIAL", "navy2"), ("CONFIRMED", "green")):
        lx -= PEN.width(label, 7)
        PEN.draw(sheet, lx, 881, label, 7, "ink")
        lx -= 11
        sheet.box(lx, 881, 8, 7, col)
        lx -= 8
    PEN.draw(sheet, lx - PEN.width("HOW SURE:", 7), 881, "HOW SURE:", 7,
             "navy", bold=True)
    sheet.seg(16, 890, PAGE_W - 16, 890, "navy", 1)
    for col in range(3):
        items = ALSO[col * 8:(col + 1) * 8]
        xx = 16 + col * 334
        yy = 894
        for spec in items:
            num, txt = spec.split("|", 1)
            PEN.draw(sheet, xx, yy, num, 7, "red")
            PEN.draw(sheet, xx + 18, yy, txt, 7, "ink")
            yy += 11.5


def paint_datecheck(sheet):
    """Red DATE CHECK label + the verification paragraph."""
    sheet.box(16, 986, 70, 36, "red")
    PEN.draw(sheet, 25, 991, "DATE", 8, "white", bold=True)
    PEN.draw(sheet, 21, 1002, "CHECK", 8, "white", bold=True)
    yy = 989
    for line in PEN.wrap(DATE_CHECK, 7.5, 906)[:3]:
        PEN.draw(sheet, 102, yy, line, 7.5, "ink")
        yy += 11


def build_page():
    """Assemble the whole newspaper page and return the Sheet."""
    sheet = Sheet("paper")
    paint_top(sheet)
    for i, spec in enumerate(HEROES):
        paint_hero(sheet, 16 + i * 338, 204, spec,
                   ("spain", "hormuz", "taiwan")[i])
    for r in range(2):
        for c in range(4):
            paint_card(sheet, 16 + c * 252, 458 + r * 140, CARDS[r * 4 + c])
    for c in range(3):
        paint_card(sheet, 16 + c * 252, 738, CARDS[8 + c])
    mx = 16 + 3 * 252
    sheet.box(mx, 738, 244, 138, "card")
    sheet.frame(mx, 738, 244, 138, "navy", 1)
    PEN.draw(sheet, mx + 6, 742, "WHERE IT HAPPENED", 8, "navy", bold=True)
    PEN.draw(sheet, mx + 6, 754, "pins = pictured stories 1-14", 7, "grey")
    paint_map(sheet, mx + 4, 766, 236, 104)
    paint_also(sheet)
    paint_datecheck(sheet)
    sheet.grain()
    return sheet


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    sheet = build_page()
    path = os.path.join(outdir, "entry.png")
    save_png(path, sheet)
    print("wrote", path)


if __name__ == "__main__":
    sys.exit(main())
