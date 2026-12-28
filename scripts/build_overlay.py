# -*- coding: utf-8 -*-
"""Turn an SRT (+ optional chapter lines) into a timed transparent overlay track.

Emits one PNG per distinct on-screen state plus a concat-demuxer list that ffmpeg
overlays onto the video. This is how captions get burned in without libass -
Homebrew's ffmpeg ships without it, and PIL gives finer control anyway.

Run:
  python build_overlay.py sub.srt outdir --font <ttf> --duration 1354.351 \
      [--chapters chapters.json] [--avoid avoid.json]

A cue's first line is the Chinese; a second line is the line as it was said, in
the video's own language, and is drawn under it at --orig-size. --bottom (and an
avoid range's "bottom") is the bottom of the pair, so the Chinese line sits one
original line higher than it does in a Chinese-only SRT. Which of the two an SRT
is gets decided once, over the whole file: if any cue has an original line, every
cue is laid out as a pair, and one that happens to lack its original keeps its
Chinese at the same height as the rest. An SRT with no second lines anywhere is
drawn exactly as before.

chapters.json: [{"start":42,"end":46,"zh":"第 1 章：..."}]
   Rendered higher up (default y=742) so it sits under the video's own burned-in
   chapter card rather than on top of the dialogue line.

avoid.json:   [{"from":1334.0,"to":1e9,"bottom":820}]
   Time ranges where dialogue must move to a different vertical position because
   the video has its own text there. The outro card is the usual case: captions at
   the normal y=975 land straight on "Find me on Tiktok and Twitch".

A full build also writes build.json beside concat.txt: every setting above, as
given. splice.py reads it, so a later fix is drawn with the same font, sizes and
positions as the rest of the video without anyone retyping them, and burn_in.py
adds the encoder settings to it. See references/pipeline.md.

The micro-gap rule matters more than it looks. Cue boundaries produce intervals a
few milliseconds long. Dropping them looks harmless but silently shortens the
overlay track, so every later caption drifts EARLIER by the accumulated total -
0.55s by the end of a 22-minute video in one real case. Folding each micro-gap
into the previous segment keeps the track exactly as long as the video.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import render_sub, render_caption, ORIG_SIZE
from PIL import Image

W, H = 1920, 1080
BUILD = "build.json"


def sec(x):
    h, m, s = x.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s.replace(",", "."))


def read_srt(path):
    out = []
    for b in open(path, encoding="utf-8").read().strip().split("\n\n"):
        L = b.split("\n")
        if len(L) < 3:
            continue
        a, e = L[1].split(" --> ")
        out.append((sec(a), sec(e), "\n".join(L[2:])))
    return out


def is_bilingual(cues):
    """True if any cue carries an original line under its Chinese one."""
    return any("\n" in t for _, _, t in cues)


def active(t, items):
    for s, e, payload in items:
        if s - 1e-6 <= t < e - 1e-6:
            return payload
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("srt"); ap.add_argument("outdir")
    ap.add_argument("--font", required=True)
    ap.add_argument("--size", type=int, default=54)
    ap.add_argument("--orig-size", type=int, default=ORIG_SIZE,
                    help="size of the original line under the Chinese one")
    ap.add_argument("--orig-font", default=None,
                    help="font for the original line when --font lacks its script")
    ap.add_argument("--orig-font-index", type=int, default=0, help="face within a .ttc")
    ap.add_argument("--chapter-size", type=int, default=48)
    ap.add_argument("--variation", default=None)
    ap.add_argument("--bottom", type=int, default=975)
    ap.add_argument("--chapter-bottom", type=int, default=742)
    ap.add_argument("--chapters", default=None)
    ap.add_argument("--avoid", default=None)
    ap.add_argument("--duration", type=float, default=None,
                    help="length of the video in seconds; needed unless --end is given")
    ap.add_argument("--start", type=float, default=0.0,
                    help="build only from this time (for spliced re-encodes)")
    ap.add_argument("--end", type=float, default=None)
    a = ap.parse_args()
    if a.end is None and a.duration is None:
        ap.error("give --duration, the length of the video in seconds")

    os.makedirs(a.outdir, exist_ok=True)
    lo = a.start
    hi = a.end if a.end is not None else a.duration

    cues = read_srt(a.srt)
    bilingual = is_bilingual(cues)                # over the whole file, not the window
    dlg = [(s, e, t) for s, e, t in cues if e > lo and s < hi]
    dlg = [(max(s, lo), min(e, hi), t) for s, e, t in dlg]

    chapters = []
    if a.chapters:
        for c in json.load(open(a.chapters, encoding="utf-8")):
            s, e = float(c["start"]), float(c["end"])
            # The delivered SRT has the chapter lines merged into it. Fed back in
            # here it would draw each one twice: at its card, and as dialogue.
            if any(t.split("\n")[0] == c["zh"] and cs < e and ce > s for cs, ce, t in cues):
                sys.exit(f"{a.srt} already contains the chapter line \"{c['zh']}\" - that is "
                         f"the delivered SRT. Give the dialogue SRT that build_srt.py wrote.")
            if e > lo and s < hi:
                chapters.append((max(s, lo), min(e, hi), c["zh"]))

    avoid = json.load(open(a.avoid, encoding="utf-8")) if a.avoid else []

    def bottom_at(t):
        for r in avoid:
            if float(r["from"]) - 1e-6 <= t < float(r["to"]):
                return int(r["bottom"])
        return a.bottom

    bounds = {lo, hi}
    for s, e, _ in dlg:      bounds.update([s, e])
    for s, e, _ in chapters: bounds.update([s, e])
    for r in avoid:
        for v in (float(r["from"]), float(r["to"])):
            if lo < v < hi:
                bounds.add(v)
    bounds = sorted(bounds)

    blank = os.path.join(a.outdir, "blank.png")
    Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(blank)

    segs, cache, n = [], {}, 0
    for i in range(len(bounds) - 1):
        t0, t1 = bounds[i], bounds[i + 1]
        dur = t1 - t0
        if dur < 0.02:
            if segs:                       # never drop time - see module docstring
                segs[-1] = (segs[-1][0], segs[-1][1] + dur)
            continue
        mid = (t0 + t1) / 2
        d = active(mid, dlg)
        c = active(mid, chapters)
        b = bottom_at(t0)
        if d is None and c is None:
            segs.append((blank, dur)); continue
        key = (d, c, b)
        if key not in cache:
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            if c:
                img = Image.alpha_composite(img, render_sub(
                    [c], a.font, a.chapter_size, 0,
                    box_bottom=a.chapter_bottom, variation=a.variation))
            if d and bilingual:
                zh, _, orig = d.partition("\n")
                img = Image.alpha_composite(img, render_caption(
                    zh, orig.replace("\n", " "), a.font, a.size, a.orig_size,
                    box_bottom=b, variation=a.variation,
                    orig_font=a.orig_font, orig_index=a.orig_font_index))
            elif d:
                img = Image.alpha_composite(img, render_sub(
                    d.split("\n"), a.font, a.size, 0,
                    box_bottom=b, variation=a.variation))
            n += 1
            p = os.path.join(a.outdir, f"s{n:05d}.png")
            img.save(p); cache[key] = p
        segs.append((cache[key], dur))

    # Paths go in as bare basenames. ffmpeg's concat demuxer resolves a relative
    # `file` against the directory holding the list, not the cwd, so writing the
    # joined "<outdir>/s00001.png" sends it looking for "<outdir>/<outdir>/...".
    # The PNGs sit next to concat.txt, so the basename is what resolves - and it
    # keeps working whether --outdir was given as a relative or an absolute path.
    listfile = os.path.join(a.outdir, "concat.txt")
    with open(listfile, "w", encoding="utf-8") as f:
        for p, d in segs:
            f.write(f"file '{os.path.basename(p)}'\nduration {d:.6f}\n")
        f.write(f"file '{os.path.basename(segs[-1][0])}'\n")

    total = sum(d for _, d in segs)
    print(f"  states {n}  segments {len(segs)}  "
          f"({'Chinese + original' if bilingual else 'Chinese only'})")
    print(f"  overlay spans {total:.3f}s, window is {hi - lo:.3f}s "
          f"(drift {abs(total - (hi - lo)) * 1000:.0f} ms)")
    print(f"  {listfile}")

    # A full build records how it was made, for splice.py. A window (--start /
    # --end) is a splice's own rebuild and must not overwrite that.
    if a.start == 0 and a.end is None:
        full = lambda p: os.path.abspath(p) if p else None
        build = {
            "srt": full(a.srt), "bilingual": bilingual, "duration": a.duration,
            "font": full(a.font), "variation": a.variation, "size": a.size,
            "orig_size": a.orig_size, "orig_font": full(a.orig_font),
            "orig_font_index": a.orig_font_index, "chapter_size": a.chapter_size,
            "bottom": a.bottom, "chapter_bottom": a.chapter_bottom,
            "chapters": full(a.chapters), "avoid": full(a.avoid),
        }
        with open(os.path.join(a.outdir, BUILD), "w", encoding="utf-8") as f:
            json.dump(build, f, ensure_ascii=False, indent=1)
        print(f"  {os.path.join(a.outdir, BUILD)}  (settings, for splice.py)")


if __name__ == "__main__":
    main()
