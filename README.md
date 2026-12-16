# video-chinese-subtitles

A [Claude Code](https://claude.com/claude-code) skill that takes a video link,
translates the video into Simplified Chinese and burns bilingual captions into
it: a Chinese line with the line as it was originally said under it.

Built from a real 22-minute Apex Legends burn-in, so the defaults are ones that
survived iteration rather than guesses. The pipeline itself is subject-agnostic —
nothing in the scripts knows what the footage is. What changes per video is the
glossary.

## What it does

- Downloads the video from a link (YouTube, or anything
  [yt-dlp](https://github.com/yt-dlp/yt-dlp) supports) at 1080p, along with the
  best caption track in the language the video is spoken in, the title, the
  description and the cover. English is the common case; Japanese, Korean and
  others work too. A local file works too.
- Translates against a bundled per-game EN→中文 glossary — **Apex Legends**
  (1,330 rows), **Warframe** (4,200), **osu!** (429), **Minecraft 速通/MCSR**
  (358), **StarCraft 星际争霸** (761), **Counter-Strike 反恐精英** (884, with
  callouts for every Active Duty map), **ARC Raiders** (1,226, through the 2.0
  update, with official map locations), **Dead by Daylight 黎明杀机** (1,730, every
  killer, survivor and perk through 10.2.2) — each with its own 字幕使用原则 conventions for which jargon stays
  in English and which official Simplified name to use
- Handles video with no glossary too: talks, vlogs, tutorials, other games. It
  translates against verifiable official names and hands back the list of terms
  it had to settle, which is the seed of the next glossary
- Builds a bilingual SRT with **one Chinese line and one original line per cue** —
  long captions are split into sequential cues, both languages cut at the same
  clause, never wrapped — with no full stops (。), no overlaps and nothing too
  fast or too brief to read
- Renders captions as white text with a dark stroke and soft shadow, **no
  background box**, in 思源黑体 / Source Han Sans Bold: the Chinese at 54px, what
  was said under it at 32px. `--zh-only` gives Chinese alone
- Checks the Chinese for Traditional characters, and both lines for characters
  the font cannot draw
- Finds chapter cards that are burned into the video (not YouTube chapter markers)
  and places a Chinese line underneath each
- Moves captions out of the way where the video has its own on-screen text, such
  as a HUD or an outro card
- Encodes the final file, and can re-encode **just the seconds that changed** when
  you fix a few lines later — about 15 seconds instead of 20 minutes, drawn with
  the settings the full build recorded
- Hands over four files side by side: the captioned MP4, the SRT, a TXT with the
  **preferred Chinese title** and an **exact translation of the description**,
  and the video's **cover** as a JPG

## Install

```bash
git clone https://github.com/HedgehogsGX/chinese-subtitles-skill.git \
  ~/.claude/skills/video-chinese-subtitles
```

Then paste a video link into Claude Code and ask for Chinese subtitles — the
skill triggers on its own.

## Requirements

- `ffmpeg` (any build — **libass is not required**, which is the point; captions
  are rendered in PIL because the common macOS ffmpeg builds ship without it).
  The scripts use Homebrew's `/opt/homebrew/bin/ffmpeg` when it exists, because
  miniconda's 4.3.2 lowers its own priority while encoding; `--ffmpeg` overrides
- Python with `pillow` and `numpy`
- `yt-dlp`, plus a JavaScript runtime for YouTube — Deno, or Node/Bun
  (`fetch.py` picks whichever is installed)

## Layout

```
SKILL.md                         workflow and the settled style rules
references/glossaries/
  README.md                      which glossary to read, and which of its sections
  apex.md                        Apex Legends, S29
  warframe.md                    Warframe, 国际服 update 43
  osu.md                         osu! — standard, mania, taiko, catch
  minecraft-mcsr.md              Minecraft 速通 1.16.1 RSG + MCSR Ranked
  starcraft.md                   星际争霸 — SC2 虚空之遗 ladder + Brood War
  counter-strike.md              反恐精英 — CS2, per-map callouts, 国服 differences
  arc-raiders.md                 ARC Raiders — client strings through 2.0, map locations
  dead-by-daylight.md            黎明杀机 — client strings + official patch notes, 10.2.2
references/pipeline.md           known traps: downloads, drift, splice arithmetic, term splitting
assets/NotoSansSC-Bold.ttf       思源黑体 Bold (static instance)
scripts/
  fetch.py                       link → 1080p source, captions in the spoken language, title, description, cover
  build_srt.py                   translations → timed SRT, Chinese line over original line
  render.py                      stroked caption renderer
  build_overlay.py               SRT → timed transparent overlay track, and build.json
  find_chapters.py               locate burned-in chapter cards
  burn_in.py                     composite and encode
  merge_srt.py                   dialogue + chapter lines → the SRT that is handed over
  check_simplified.py            find Traditional characters in an SRT or TXT
  splice.py                      re-encode only what changed, frame-exact, from build.json
  verify.py                      frame count, timestamps, audio at seams, legibility
```

## Adding a glossary

Drop a `<game>.md` file in `references/glossaries/` and add a row to the table in
its README. The existing ones share a shape — a `字幕使用原则` section, term tables
with **英文或缩写 | 字幕首选 | 中文社区常见说法 | 说明**, and a 最容易误译的词 list —
and that shape is what makes them usable while translating rather than only as
reading. `references/glossaries/README.md` has the full convention.

## Using the scripts directly

```bash
python scripts/fetch.py "https://www.youtube.com/watch?v=…"        # → _work/<video id>/
python scripts/build_srt.py segments.json sub.srt --font assets/NotoSansSC-Bold.ttf
python scripts/build_overlay.py sub.srt ov --font assets/NotoSansSC-Bold.ttf \
    --duration 1354.351 --chapters chapters.json --avoid avoid.json
python scripts/burn_in.py source.mp4 ov/concat.txt out.mp4
python scripts/merge_srt.py sub.srt out.srt --chapters chapters.json
python scripts/check_simplified.py out.srt out.txt
python scripts/verify.py out.mp4 --expect-frames 81258 --contact-sheet sheet.jpg --at 75 660 1340
# later, after changing a few lines in sub.srt:
python scripts/splice.py out.mp4 source.mp4 sub.srt out.mp4 --change-from 310 --change-to 316
```

`build_srt.py` prints a report; treat non-zero `overlaps`, `multiline`,
`latin_cjk_runons`, `term_split_across_cues`, `orig_over_maxw`, `orig_missing`,
`not_simplified` or `no_glyph` as bugs to fix before encoding, and read the pairs
it lists under `orig_cut_guessed`.

## Licence

The scripts and glossaries are mine. `assets/NotoSansSC-Bold.ttf` is Noto Sans SC,
redistributed under the SIL Open Font License 1.1 — see `assets/NotoSansSC-OFL.txt`.
