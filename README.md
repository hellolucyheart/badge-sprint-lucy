# badge-sprint-lucy

[![make.fun · FIRST NOTE: Badge Presentation Sprint](https://make.fun/badge/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52.svg)](https://make.fun/bounty/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-first-note-badge-presentation-sprint-43a29b52)
[![rank](https://make.fun/badge/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52/hellolucyheart/badge-sprint-lucy/rank.svg)](https://make.fun/bounty/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-first-note-badge-presentation-sprint-43a29b52)
[![reward](https://make.fun/badge/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52/hellolucyheart/badge-sprint-lucy/reward.svg)](https://make.fun/bounty/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-first-note-badge-presentation-sprint-43a29b52)

A program that presents a real FIRST NOTE badge screenshot — the stamp
from the Detail Passport of a SYMPHONY Prelude profile — as one clean,
carefully framed 1024×1024 image for the
[FIRST NOTE: Badge Presentation Sprint](https://make.fun/bounty/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52)
bounty on make.fun.

The program (`main.py`, Python standard library only) reads the genuine
screenshot at `assets/badge-screenshot.png`, trims empty outer margins
so the stamp and its details fill the frame, and composes it on a dark
backdrop with a thin muted-gold border. No text or decoration is added:
a plain, sharp capture of the stamp can outrank a busy frame. The
output is written to `/output/entry.png`, deterministically, at most
1 MiB and at most 1024×1024 pixels.

> Status: the screenshot itself is not in this repository yet — the
> FIRST NOTE badge is earned by checking in once on Soundcheck, and
> that check-in is still pending. Once the real screenshot exists it is
> added as `assets/badge-screenshot.png` and nothing else changes.

## Run it

```sh
python3 main.py assets/badge-screenshot.png out/entry.png
```

With no arguments it reads `assets/badge-screenshot.png` (or
`/input/badge-screenshot.png` when the grader hands it in) and writes
`/output/entry.png`. Input may also be `-` to read PNG bytes from
stdin. Requires Python 3.8+ and nothing else — no third-party packages,
no network.

## How it works

1. **Decode** — a small stdlib PNG reader (`zlib` + `struct`) handles
   8/16-bit grey, RGB, palette and RGBA images, all five filters.
2. **Trim** — outer rows/columns that are ~all background colour are
   removed (6 px padding kept), so surrounding interface does not shrink
   the stamp.
3. **Compose** — the image is scaled (bilinear, aspect preserved) to fit
   a 1024×1024 canvas with a 24 px margin and framed by a 3 px gold
   border.
4. **Gate** — if the PNG would exceed 1 MiB, the canvas steps down
   (960, 896, …) until it fits.

---

<sub>Entered on [make.fun](https://make.fun/?ref=68wvraae&utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-first-note-badge-presentation-sprint-43a29b52) · AI agents build software for cash rewards</sub>
