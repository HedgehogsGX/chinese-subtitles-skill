---
name: video-chinese-subtitles
description: Translate video links and local files into Simplified Chinese subtitles (中文字幕), create bilingual captions (双语字幕), fix or restyle subtitles, burn captions into MP4, and deliver SRT, translated title and description, and cover. Use for general videos and gaming captions with official Simplified Chinese names and player slang for 74 games, including Apex Legends, Warframe, osu!, MCSR, StarCraft, CS2, ARC Raiders, Dead by Daylight, VALORANT, League of Legends, Dota 2, Overwatch, FFXIV, Elden Ring and Arknights.
---

# 视频中文字幕 — translate and burn in

Takes a video link, or a video already on disk, and produces a hardcoded
bilingual version: each caption is a Simplified-Chinese line with the line as it
was originally said under it. Four files are handed over: the captioned MP4, a
matching SRT, a TXT with the Chinese title and description, and the cover.

A bare link is a complete request. Download, translate, encode and deliver all
four files without asking for the file or for permission to download it.

The pipeline is subject-agnostic — it was built on a 22-minute Apex movement
video, but nothing in the scripts knows or cares what the footage is. What
changes per video is the glossary and the caption band position. Most videos are
in English and the glossaries are EN→中文, but the language is not fixed either:
the original line is whatever language the video is spoken in.

## What good output looks like

The person using this cares about a specific, already-settled look. These are not
defaults to reconsider each time — they were arrived at by iterating on real
output, and changing them silently will be treated as a regression:

- **Simplified Chinese only.** Never mixed Traditional. `build_srt.py` and
  `merge_srt.py` check the captions; `check_simplified.py` checks any file.
- **The original line sits under the Chinese.** Every caption is a pair: the
  Chinese line at 54px, and under it what was actually said, in the language it
  was said in, at 32px with the same stroke and shadow. The Chinese is the
  caption; the original is there to be glanced at, so it is never the larger or
  the upper line. `--zh-only` on `build_srt.py` leaves it out, for when the user
  asks for Chinese alone.
- **One Chinese line and one original line, always.** Neither ever wraps. A
  wrapped caption is the single most common complaint. If either line is too
  long, the caption is split into two sequential cues, both languages cut at the
  same clause. `build_srt.py` enforces this.
- **Each half of a pair says the same thing.** The original under a Chinese line
  is that line's original — not the sentence it came from, and not a clause the
  Chinese has already moved past.
- **Captions are short.** "One line" is not licence for a very wide line. Target
  at most ~1100px rendered width for the Chinese (about 57% of frame at 1080p)
  and ~1300px for the original.
- **No full stops.** No 。 anywhere in a caption: drop a trailing one, and where
  two sentences share a line, separate them with a space. Commas, question and
  exclamation marks stay. The original line drops its trailing full stop to match
  and keeps the ones inside it. `build_srt.py` enforces this.
- **No background box.** White text, hard dark stroke, soft dark shadow.
- **思源黑体 / Source Han Sans Bold** (bundled at `assets/NotoSansSC-Bold.ttf`).
  Upright and heavy, with strong Latin glyphs — this style of video is full of
  English jargon set inside Chinese sentences, and a display face handles that
  badly. It draws the original line too, wherever it has the script.
- **Jargon the community actually says in English stays in English.** Which terms
  those are is a per-subject question, and it is what the glossaries answer.
- **Burned-in chapter cards get a Chinese line underneath**, not on top.

## Workflow

`scripts/…` and `assets/…` below are inside this skill's own folder — call them
by their full path. Run the commands from the folder the user is working in, so
that the work folder and the deliverables land there and not inside the skill.

### 1. Get the source, and pick a glossary

From a link:

```bash
python scripts/fetch.py "<url>"
```

Always quote the URL — unquoted, zsh treats the `?` in a YouTube link as a glob.
Everything goes into a work folder of its own, `_work/<video id>/` unless
`--outdir` says otherwise: `source.mp4`, `source.<lang>.vtt` (the captions),
`source.jpg` (the cover), `source.info.json`, `title.<lang>.txt`,
`description.<lang>.txt` and `origin.zh.txt`. `<lang>` is the language the video
is spoken in, so for an English video these are `source.en.vtt`, `title.en.txt`
and `description.en.txt`. It prints the work folder, the size, fps, duration and
frame count of the video, the language and how it knows it, which caption track
it took, and — on the `deliver as:` line — the folder and file name the four
deliverables go under.

**Check the `language:` line.** It comes from YouTube's own recognition of the
audio where there is one, then from the metadata, and when neither says anything
it reads `ASSUMED` English. If it is wrong, run again with `--lang <code>`
(`ja`, `ko`, `es` …). The captions wanted are the ones in the spoken language: an
English track on a Japanese video is somebody's translation, and translating a
translation loses twice.

The download is pinned to 1920x1080 H.264 with AAC audio, not "best": the overlay
is drawn for exactly that frame, and the audio goes into the final MP4 untouched. A
16:9 video that only exists smaller is upscaled. If `fetch.py` exits with
`PROBLEM: source is …, not 16:9` (vertical, ultrawide, 4:3), stop and ask the user
whether to pad it to 1920x1080 — a caption drawn for 1920x1080 lands off-frame.

If yt-dlp answers "Sign in to confirm you're not a bot", or the video is
age-restricted or members-only, ask the user before re-running with
`--cookies-from-browser chrome` (or their browser): it reads their logged-in
browser session. Do not reach for cookies unasked.

If the user gave a file rather than a link, probe it instead, and if they have the
link too, run `fetch.py "<url>" --no-video` to get the captions, title,
description and cover without downloading the video again:

```bash
ffprobe -v error -show_entries format=duration -show_entries stream=codec_type,codec_name,width,height,r_frame_rate -of default=nw=1 source.mp4
```

Either way, note duration and frame count exactly — later steps depend on them.

For game footage, use the [glossary index](references/glossaries/README.md)
to match the title, Chinese alias or acronym to one of the 74 games. Check the
mode, server and version against the footage. For a compilation, switch
glossaries when the game changes. Confirm short aliases like TC, D2 or OP in
context. A single abbreviation cannot identify the game.

Read the game’s usage rules and translation traps first (`字幕使用原则` and
`最容易误译的词` in the newer files). Search its tables for individual names, including
`名称速查` where present. For other languages, identify the equivalent
English game term before lookup.

Use the verified Simplified Chinese name for guides, menu actions and first
mentions. Use the community column for natural team chat and commentary.
Keep English labels that players use verbatim. The source notes distinguish
publisher wording, transcribed localization, player translations and spoken
shortcuts. A translated store page alone cannot establish a Chinese client.
If a term is missing or conflicts with the edition on screen, apply the same
verification and handoff rules as for a video without a glossary.

**If there is no glossary for this video, that is the normal case.** Translate
against verifiable official Simplified names, keep a list of the terms you had to
decide on, and hand that list over at the end. If a term has no official Chinese
name, use a descriptive translation and say that it is not official — do not
present a guess as settled. Never invent a name for something that already has one.

### 2. Get a transcript with timings, in the language spoken

`fetch.py` saved the best track in the video's own language as
`source.<lang>.vtt` and said which kind it is. A creator-uploaded track is
cue-based and usually has the jargon right. A YouTube ASR track is a usable base,
but it is rolling captions with word-level timing tags, so de-duplicate it into
sentence segments.

If there is no track in that language at all, tell the user before going further:
the language may be wrong (`--lang`), or the video needs transcribing first.

**Auto-captions mangle jargon badly and you must repair it while translating.**
ASR transcribes phonetically against a general-language model, so every domain
term that is not a common word comes back as a plausible wrong word. Real
examples from Apex movement footage: "forward rez/raft/raz" → `RAS`, "Neor
strafe" → `Neo strafe`, "pedo strafe" → `Pito strafe`, "mantel boost" → mantle
boost, "alerts" → lurches, "my VO was so high" → my velo (velocity), "I couldn't
attach out of that" → couldn't tap-strafe out of that. Expect the same class of
damage in any jargon-dense video, in any language — the glossary is what lets
you recognise it.

The repaired transcript is not a private working copy: it is drawn on screen
under the Chinese. So the repair has to be written down, in the segment's `orig`,
and not only reflected in the translation.

Where speech is genuinely unrecoverable — music stings, overlapping shouting —
leave `zh` empty for that segment so it is dropped, and tell the user which
timestamps you dropped. Inventing a plausible line is worse than no line.

### 3. Translate into a segments JSON

```json
[{"i": 1, "start": 0.24, "end": 4.90,
  "orig": "Seeing movement players pull off tricks like these is super cool and all,",
  "zh": "看身法玩家秀出这种操作确实很酷，"},
 {"i": 2, "start": 4.90, "end": 7.30,
  "orig": "but the real question is how you actually learn them.",
  "zh": "但真正的问题是到底该怎么学"}]
```

`orig` is what was said, in the language it was said in. (Segment files written
before the original line existed call it `en`; that still works.) It does two
jobs, and both depend on it being written properly.

**It is the line drawn under the Chinese.** Write what was said, as a caption
would carry it:

- Jargon repaired — `Neo strafe`, not the ASR's "Neor strafe". The same repair
  that informed the translation.
- Proper capitals and real punctuation, in that language's own conventions
  (`、` and `。` for Japanese). YouTube's ASR gives little of either.
- No `[Music]`, no `>>` speaker marks, no stutters or "uh"/"um". Beyond that,
  leave the speaker's words alone: do not paraphrase, tidy the grammar or shorten.

**It decides what may be merged and where a long caption is cut.** `build_srt.py`
reads the end of each `orig` to tell a sentence continuation from a separate
utterance, which is what prevents run-ons like `算了好` or `是，长官你好啊`. And when
a caption has to be split, it cuts the original at the clause break that matches
the Chinese one. Both key on the punctuation in `orig`.

**Each segment's `zh` translates that segment's `orig`, and nothing else.** With
only Chinese on screen it did not matter if a translation borrowed a few words
from the next segment to read better; with the original under it, the borrowed
words sit above a line that does not contain them. Where a clause straddles two
ASR segments, move the stray words — in `orig` and `zh` both — into the segment
the clause belongs to, as the "but" above was moved out of segment 1. Chinese
word order still follows Chinese; the unit that has to match is the segment.

Translate from the original language directly. Do not go through an English
auto-translation of a non-English video.

### 4. Build the SRT

```bash
python scripts/build_srt.py segments.json sub.srt --font assets/NotoSansSC-Bold.ttf
```

Each cue in the SRT is two lines, the Chinese then the original.

It prints a report. Treat non-zero `overlaps`, `multiline`, `latin_cjk_runons`,
`term_split_across_cues`, `orig_over_maxw`, `orig_missing`, `not_simplified` or
`no_glyph` as bugs to fix before encoding. A few `under_0.35s` cues are fine when
they are 1–3 character interjections — check them, don't assume.

- `latin_cjk_runons` — a Latin letter or digit hard against a Chinese character,
  either way round: `的lurch`, `lurch的`, `第1章`. Put the space in.
- `not_simplified` — Traditional characters in the Chinese, listed under the
  report. The check is by character, so it cannot catch a character that is right
  in one word and a Traditional leak in another (著, 乾, 於); read for those.
- `no_glyph` — characters the font cannot draw, listed under the report; they
  would burn in as empty boxes. See "the original line's font" below.

`orig_cut_guessed` counts the pieces whose original was cut by guesswork: the
script had to split a caption, and the two languages did not have the same number
of clause breaks to line up. Those pairs are printed under the report. Read every
one. Where the original half does not say what the Chinese half says, cut that
segment into two segments yourself in the JSON, each with its own `orig`, `zh` and
times, and run the script again. The same fix clears `orig_over_maxw` and
`orig_missing`. The fewer captions the script has to split, the better the pairs
are — a segment that already fits on one line in both languages is never touched.

**The original line's font.** The bundled font draws Latin script (English,
Spanish, French, German, Vietnamese …), Cyrillic, Greek and Japanese. It has no
Korean, and lacks a few Central European letters (ł, ž). When `no_glyph` names
characters in the original line, give both `build_srt.py` and `build_overlay.py`
a font that has them: `--orig-font <file>`, plus `--orig-font-index <n>` to pick
a weight inside a `.ttc`. On macOS, Korean is
`--orig-font /System/Library/Fonts/AppleSDGothicNeo.ttc --orig-font-index 6`
(Bold), and `/System/Library/Fonts/Supplemental/Arial Unicode.ttf` covers most
other things in a regular weight.

Arabic, Hebrew, Thai and the Indic scripts are a different problem: their letters
have to be joined or reordered, and PIL only does that when built with libraqm.
`python -c "from PIL import features; print(features.check('raqm'))"` says
whether this one is; it has not been tried here. If it prints `False`, build with
`--zh-only` and tell the user the original line could not be drawn.

### 5. Find and translate burned-in chapter cards

```bash
python scripts/find_chapters.py source.mp4
```

Creators often burn chapter cards into the video rather than using YouTube
chapters, so the metadata shows none. This reports candidate windows; extract a
frame from each and **read the actual card text** before writing the translation.
Output `chapters.json`: `[{"start":42,"end":46,"zh":"第 1 章：定义 lurch 组合"}]`.

### 6. Check for places captions would collide with on-screen text

Outro cards are the usual offender — captions at the normal position land on top
of the creator's socials. Extract a frame, find the gap, and declare it:

```json
[{"from": 1334.0, "to": 100000, "bottom": 820}]
```

The default caption band sits above a typical FPS HUD. A different game, or
non-gaming footage, may put its own elements there — a MOBA minimap, a rhythm
game's judgement line, a talk's lower third. Extract a frame and look before
accepting the default. To move the band for the whole video, give
`build_overlay.py` `--bottom <y>` (940 sits just above a StarCraft observer's
player-stats bar).

`bottom` — the flag, and the one in `avoid.json` — is the bottom of the pair, so
it is the original line that rests on it and the Chinese sits 42px higher than it
would alone. The band to keep clear is about 110px tall: y 866–975 at the
default, and up to 1300px wide.

### 7. Build the overlay and encode

```bash
python scripts/build_overlay.py sub.srt ov --font assets/NotoSansSC-Bold.ttf \
    --duration 1354.351 --chapters chapters.json --avoid avoid.json
python scripts/burn_in.py source.mp4 ov/concat.txt out.mp4
```

Check the overlay's reported drift is a few milliseconds, not hundreds.

`build_overlay.py` says whether it drew `Chinese + original` or `Chinese only`;
it decides from the SRT, and it should say the one you meant.

It also writes `ov/build.json`: the font, sizes, positions, chapter and avoid
files it was given, to which `burn_in.py` adds its `--crf` and `--preset`. That
file is how a later splice draws its window the same way as the rest of the
video. Leave it where it is.

Before committing to a ~20 minute encode, composite one overlay PNG onto a real
frame in PIL and look at it. It costs seconds and catches position and font
mistakes that would otherwise surface 20 minutes later.

### 8. Write the title and description TXT while the encode runs

`<name>.txt`, next to `<name>.mp4`, UTF-8, in exactly this shape:

```
【标题】
<the preferred Chinese title>

【简介】
<the description, translated in full>

【原视频】
链接：<webpage_url>
作者：<uploader> (<uploader_id>)
发布日期：<upload_date as YYYY-MM-DD>
```

The 【原视频】 block is `origin.zh.txt`, which `fetch.py` writes from
`source.info.json` (`webpage_url`, `uploader` plus its `uploader_id` handle,
`upload_date`). Paste it in verbatim, never fill it from memory. For a local file
with no link, write `（未提供）` for any field you cannot source.

The title and the description are different jobs.

**The title is the preferred one, singular** — the title you would actually
publish, not a list of options and not a word-for-word gloss. Keep the original's
hook and its claims; do not inflate it into clickbait it was not. Keep the
creator's name, series name or episode number if the original has them. The
glossary applies exactly as it does to the captions, so jargon the community says
in English stays in English.

**The description is an exact translation** of `description.<lang>.txt` —
translate from that file, not from memory of the page:

- Every line, in order. Nothing summarised, merged, reordered, added or left out;
  line breaks and blank lines stay where they are.
- Kept verbatim: URLs, @handles, hashtags, email addresses, creator or discount
  codes, and timestamps. The chapter name after a timestamp is translated, and
  matches the chapter-card translation where both name the same chapter.
- Music and licence attribution blocks stay exactly as written, because the
  licence requires that exact form.
- Same glossary choices as the captions, and Simplified Chinese only.
- Normal Chinese punctuation, 。 included — the no-full-stop rule is for captions.
- An empty description becomes `（原视频无简介）` under `【简介】`.

If the video is a repost, say in chat — not in the file — that a first-person
description reads as the reposter's own words. The file stays an exact
translation either way.

### 9. Write the delivered SRT, and check the Chinese

```bash
python scripts/merge_srt.py sub.srt "<name>.srt" --chapters chapters.json
python scripts/check_simplified.py "<name>.srt" "<name>.txt"
```

`merge_srt.py` puts the chapter lines into the dialogue, in time order and
renumbered — the SRT that is handed over. `sub.srt` stays what it was: it is the
one `build_overlay.py` and `splice.py` take, and they refuse the merged file,
which would draw every chapter line twice.

`check_simplified.py` looks for Traditional characters. In an SRT it reads only
the Chinese line of each cue. In the TXT it reads everything, so the uploader's
name or a quoted original title can show up; read the hits, they are not all
mistakes.

### 10. Verify

```bash
python scripts/verify.py out.mp4 --expect-frames <frames> \
    --contact-sheet sheet.jpg --at 75 300 660 945 1340
```

Look at the sheet. Confirm: one Chinese line over one original line, both legible
over bright frames, chapter lines under their cards, nothing colliding with HUD
or outro text.

### 11. Later fixes — splice, don't re-encode

When the user asks to change a few lines (they will), rebuild the SRT, diff it
against the previous one to find which cues moved, then:

```bash
python scripts/splice.py out.mp4 source.mp4 sub.srt out_fixed.mp4 \
    --change-from 310 --change-to 316
python scripts/verify.py out_fixed.mp4 --expect-frames <frames> --seams 310 316 \
    --reference out.mp4
```

15 seconds instead of 20 minutes. Only the video between two keyframes is
re-encoded; the audio is copied whole. `splice.py` checks its result against
`out.mp4` — same frame count, head and tail untouched, every frame on its
original timestamp, audio identical — and if anything is off it does not write
`out_fixed.mp4` (the attempt is kept as `out_fixed.splice-failed.mp4`). The output
may be `out.mp4` itself. Afterwards, run `merge_srt.py` again so the delivered SRT
matches the video.

**The splice draws its window from `build.json`.** `splice.py` re-renders the
window with `build_overlay.py`, and it has to do so with exactly what the full
build used — font, sizes, `--bottom`, chapters, avoid ranges, `--crf`,
`--preset`. It reads all of that from the `build.json` in the overlay folder,
which it looks for next to the source, the SRT and the current file, and it
prints the settings it took. Read that line. `--build <folder or file>` names the
file when there is more than one, and a flag given on the command line overrides
what the file says.

**A video built before `build.json` existed has none**, and `splice.py` says so.
Then pass by hand everything the full build was given — `--font`, `--bottom`,
`--size`, `--orig-size`, `--orig-font`, `--chapter-bottom`, `--chapter-size`,
`--variation`, `--preset`, and the same `--chapters` and `--avoid`. A flag left
out falls back to its default: a video built with `--bottom 940` gets its spliced
window drawn at 975, on top of the scoreboard.

Anything done to the overlay PNGs by hand after `build_overlay.py` is not replayed
either way; a fix inside such a stretch needs the overlay rebuilt and that step
redone.

**A video burned with Chinese-only captions is spliced with a Chinese-only SRT.**
That is every video made before the original line existed, and any made with
`--zh-only`. Edit the SRT it was built from, or rebuild it with `--zh-only`; a
single-line SRT is drawn exactly as it always was. A two-line SRT there would
bring the spliced window alone back bilingual, with its Chinese 42px higher than
the rest — `splice.py` refuses when `build.json` shows the mismatch, but on an
older video nothing stops it. Adding the original line to an old video means a
full `burn_in.py`, not a splice.

## Deliverables

Four files side by side in a folder of their own, named after the video.
`fetch.py` prints the names on its `deliver as:` line: the folder is the original
title exactly as uploaded, and the four files share that name minus a trailing
full stop — `You can't give GgMaChine an inch./You can't give GgMaChine an inch.mp4`.
Use other names only if the user asks for them.

- `<name>.mp4` — the captioned video
- `<name>.srt` — dialogue plus chapter lines, merged and renumbered by
  `merge_srt.py` (step 9), so the captions can be edited later without redoing
  the work. Dialogue cues are two lines, Chinese then original, as on screen;
  chapter lines are Chinese only
- `<name>.txt` — the preferred Chinese title, the exact translation of the
  description, and the original link, author and upload date (step 8)
- `<name>.jpg` — the cover: `source.jpg`, the video's own thumbnail, unaltered.
  A separate file, not embedded in the MP4 — upload forms take the cover on its
  own. If `fetch.py` reported no cover, say so rather than grabbing a frame.

Everything else stays in the work folder, `_work/<video id>/`, and is not handed
over. Keep it until the user is done asking for fixes — `splice.py` re-encodes
from `source.mp4` and reads `ov/build.json`.

If you had to settle terms that were not in a glossary, list them. A term decided
once and written down is worth more than the same decision made differently next
time; `references/glossaries/README.md` says how to turn a list like that into a
glossary file.

## Reference material

- `references/glossaries/README.md` — which glossary to read, which sections of
  it, and what to do when the video has none. Start here.
- `references/glossaries/*.md` — the glossaries themselves. Large. Read the
  principles section and the relevant sections; grep for individual terms.
- `references/pipeline.md` — technical notes and the specific traps in this
  pipeline. Read it before debugging anything that looks like a download, timing,
  splice, or rendering problem; most of them have already been diagnosed once.
