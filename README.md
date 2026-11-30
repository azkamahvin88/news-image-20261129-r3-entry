# THE WORLD IN ONE DAY — Sunday 29 November 2026

[![make.fun · news-image-20261129](https://make.fun/badge/news-image-20261129.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![rank](https://make.fun/badge/news-image-20261129/azkamahvin88/news-image-20261129-r3-entry/rank.svg)](https://make.fun/bounty/news-image-20261129/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![reward](https://make.fun/badge/news-image-20261129/azkamahvin88/news-image-20261129-r3-entry/reward.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/downloads/release/python-3130/)

## About

One image that sums up Sunday 29 November 2026: **36 stories, 10 regions**
— Spain votes in a snap general election, Iran claims two tankers struck
mines off Hormuz, and Taiwan's final count keeps Taipei blue lead a
broadsheet of the day's news, with three big drawn hero scenes, 11 pictured
stories, a numbered world map, a UTC timeline, a six-number stat strip, a
DATE CHECK box that names the stories left out because they happened on
another day, and a HOW SURE legend.

Round 3 rebuilds round 2 from scratch around one change: the type. Round 2
used a 5x7 bitmap font blown up into chunky squares; round 3 draws every
letter from a hand-written vector stroke font, with real leading, gradient
skies, shading and paper grain — 142 KB of detail instead of 50 KB of flat
colour.

Every story was verified against a named source on 29 November 2026. No
result is invented for any event after the day ended — Spain's result, the
Davis Cup winner and the Qatar winner are all framed as happening *today*,
never as decided.

## How it is built

- `main.py` is the entrypoint the grader runs (Python 3.13, standard
  library only — `zlib` + `struct` + `math`, no Pillow, no third-party
  packages). It draws `entry.png` (1024×1024, < 1 MiB) itself with a
  hand-written stroke font, rasterised at 2x and downsampled for smooth
  type, and writes it to `MAKEFUN_OUTPUT_DIR` (default `/output`). Run it
  twice and the bytes are identical — no timestamps, no randomness, no
  network.
- `entry.png` in this repo is the reference render from that program.
- `STUDY.md` records the top-10 study, the candidates considered, and the
  side-by-side verdict against the live entry.

## Run it

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
# writes out/entry.png (1024x1024, ~142 KB)
```
