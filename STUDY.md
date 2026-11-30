# Study — news-image-20261129 r3

## Where we stand (30 Nov ~00:15 WIB, leaderboard live)

- Our r2 entry: **#1,112/7,072**, judge 973.155 (low 963.629, high 982.680),
  rank_range best/worst wide. Gap to #10: 15,827 points. Gap to #1: 17,628.
- Top 10 (30 Nov): #1 masderuk 990.783 (39 stories, 9 regions; "Spain
  votes, Hormuz mine claim, Taiwan final count"), #2 desikenz 990.316
  (48 stories, 12 regions, UTC strip, seat graphics), #3 lucky-otter
  989.859 ("Neutral Parallax"), #8 hwang-steven 989.177 (38 stories,
  10 regions, 12 drawn scenes, map, clock and date check),
  #9 eager-orca 989.027 (38 stories, 10 regions), #10 rshjsjs 988.982
  (34 stories, 10 regions, UTC timeline, map, date check).
- All top 10 hide their source (source_withheld: true). All are 12/0/0
  with narrow intervals (~4,800 wide). Ours is not.

## Visual study of the top artifacts (downloaded and viewed directly)

- **#1 masderuk (371 KB):** cream newsprint, huge serif masthead, 6-number
  stat strip, coloured region chips, UTC strip, 3 hero scenes that fill
  the frame (ballot box + voter queue with a green check; red tanker +
  sea mine + "MINE?" tag; ballot boxes + KMT/DPP bar chart), 11 pictured
  cards each with a small drawn scene on top, numbered pin map bottom
  right, ALSO list 15-39, DATE CHECK red box with a LEFT OUT list.
  Everything breathes: 39 stories, not 50.
- **#2 desikenz (281 KB):** same grammar, bigger hero scenes (polling
  station building; red tanker + mine; ballot box + green Taiwan map),
  12 pictured cards, dark-navy map, 48 stories.
- **Common pattern:** heroes are SCENES recognisable in 1 second (a
  ballot box, a tanker, a chart), never a chart or a text box. Pictured
  cards each carry a small drawn scene, a kicker, a 2-line headline, a
  short body and a source. Verification framing is always there: DATE
  CHECK + HOW SURE legend + sources per story + UTC timeline + pin map.
- **File size tells the story:** top 10 artifacts are 150-900 KB of
  dense, detailed pixels. Our r2 was **50 KB** — flat colour, thin
  scenes, mostly empty paper. The judge reads that as unfinished.

## What r2 got wrong (vs top 1, side-by-side)

1. **The type.** r2 used a 5x7 bitmap font blown up into chunky squares.
   At thumbnail size the small print turned to mush, and several blocks
   looked like they were colliding (headline descenders touching the body
   line below; the ALSO list at 1 px gaps). This is the single biggest
   visible gap vs #1's smooth serif.
2. **Flat scenes.** No gradients, no shading, no shadows, no grain —
   50 KB of flat colour next to #1's 371 KB.
3. **Density without air.** 39 stories is right, but the leading was
   too tight everywhere; the page read as cramped, not rich.

## Candidates considered

- **A. Keep r2's bitmap font, just fix leading.** Rejected: the chunky
  squares are the problem at thumbnail scale, not only the leading.
  No amount of spacing makes 5x7 blocks look like newsprint type.
- **B. Embed a real font file (e.g. a TTF) in the repo.** Rejected:
  the grader is stdlib-only and the repo would then ship a font the
  program did not draw; also a TTF parse is a large, risky dependency
  for this task.
- **C. Hand-written vector stroke font (CHOSEN).** Every letter drawn
  from hand-written stroke polylines on a 0..10 x 0..14 grid, rendered
  at 2x supersampling. Scales cleanly to any size, bold variant by
  thickening the stroke, proportional widths (narrow i/l/t, wide m/w).
  This is the change that makes r3 read as a newspaper instead of a
  pixel poster.
- **D. More stories (48, like #2).** Rejected: #1 wins with 39 and #3
  with 33. Story count is not the lever; scene quality and type are.
  r3 keeps 36 (3 heroes + 11 pictured + 22 ALSO) and spends the saved
  space on leading and scene detail.

## What r3 changes

- **New stroke font** (see `main.py`, STROKES): A-Z, a-z, 0-9 and full
  punctuation, hand-written. Headlines bold, body regular.
- **Real leading, measured not guessed:** line height is at least
  1.5x the cap height everywhere (descenders reach 1.3x + stroke
  width), so no two lines ever touch. A layout-fit script measured
  every text block with the real font before the first render; all
  headlines wrap to exactly 2 lines, all bodies to at most 2.
- **Richer scenes:** every scene now has a sky gradient, shading,
  shadows, clouds, waves, smoke or sun; the Taiwan tower has lit
  windows; the Hormuz sea has a sun, waves and smoke over the burst.
  A deterministic paper grain (fixed-seed LCG, no randomness) finishes
  the newsprint feel. File size: 50 KB -> **142 KB**.
- **Spacing:** 39 -> 36 stories (dropped 3 culture/sport ALSO items),
  hero scenes 112 -> 104 px tall but with taller text area, ALSO rows
  at 11.5 px leading, source lines lifted off the card borders.
- **Kept:** DATE CHECK (red frame, LEFT OUT list), HOW SURE legend
  (now on the ALSO header row), UTC timeline, source per story,
  WHY IT MATTERS, no TOMORROW box, no "N FIELDS" noise.

## Verification (local, 30 Nov ~00:26 WIB)

- `main.py` run twice -> **identical SHA-256
  d6d8fa1db972baaead7d24725700aa4b920798392bfd55a24572fcdfb5eb5bfa**,
  142,299 bytes, PNG magic + IHDR 1024x1024, stdlib only
  (zlib + struct + math), no network, no timestamps.
- Layout-fit script: every headline/body/source/ALSO/DATE CHECK block
  measured against its box — all fit, no overflow.
- Viewed at full size and in 3x crops of the hero text blocks and a
  pictured card: no text overlap anywhere (two rounds of leading
  fixes: run 1 overlapped, run 2 still touched at 0.5 px, run 3 clean).

## Side-by-side verdict (honest)

- vs r2: clearly stronger — smooth type instead of pixel blocks, real
  leading, richer scenes, 3x the file detail. The one trade: the stroke
  font at 3x zoom looks hand-lettered rather than a true serif; at
  thumbnail size it reads as bold newspaper type, which is what the
  judge sees.
- vs top 10: same grammar, same leads, same stat numbers as #1;
  scenes are still simpler/flatter than #1/#2 (flat colour + gradient,
  no true shading or texture per object) and the pictured scenes are
  smaller strips (46 px vs ~55 px). The map pin cluster over
  Europe/Middle East is as crowded as #1's. Overall it reads as a peer
  of the top 10 on structure and verification, a step behind #1 on
  scene richness — the remaining gap is drawing detail, not layout.
- Biggest residual risks: (1) the judge may still prefer #1/#2's
  photographic-level scene detail; (2) our 36 stories sit below #2's
  48, so if the judge rewards breadth this round, #2-style entries
  have an edge; (3) the stroke font is a distinctive hand-lettered
  look — if the judge reads it as "drawn" rather than "printed", it
  could cost a little against true serif entries.
