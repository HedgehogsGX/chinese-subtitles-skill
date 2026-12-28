# -*- coding: utf-8 -*-
"""Turn per-segment translations into a clean bilingual SRT: one Chinese line,
with the line as it was said - in the video's own language - under it.

Input: JSON list of segments, each {"i", "start", "end", "orig", "zh"}.
       "orig" is what was said in that segment, in the language it was said in.
       ("en" is read as "orig" when "orig" is absent - older segment files.)
       It is load-bearing twice over: it decides which cues may be merged (see
       below), and it is drawn on screen under the Chinese - so it has to be the
       line as spoken, with the ASR's mangled jargon repaired, and punctuated.
       Segments with no "zh" (or empty) are dropped, which is how you skip
       music stings and irreparably garbled ASR.

Output: an SRT where every cue is one Chinese line plus one original line, no
        overlaps, nothing too fast or too brief to read. --zh-only leaves the
        original line out and gives the old single-line SRT.

Run:  python build_srt.py segments.json out.srt --font <ttf> [--maxw 1100]
          [--orig-maxw 1300] [--orig-size 32] [--orig-font <ttf>] [--zh-only]

Why each pass exists - these are failure modes that actually happened, not theory:

1. MERGE. YouTube's ASR chops sentences mid-clause, sometimes leaving a fragment
   with a 0.24s window - unreadable at 35 chars/sec. Merging fixes it, but naive
   merging concatenates two *separate* utterances into a run-on ("算了好",
   "是，长官你好啊"). The original tells you which is which: if the previous
   segment's original did not end a sentence, the next one continues it and the
   join is safe. If it did, they are different utterances - leave them apart even
   though one is brief. A 1-3 character interjection at 0.3s reads fine anyway.

2. HYGIENE. Cap overlong cues, give short ones room where the gap allows, then
   remove overlaps. Order matters: capping before extending before de-overlapping
   avoids a later pass undoing an earlier one.

3. SPLIT. Split anything wider than --maxw at punctuation nearest the middle.
   Never split between two Latin letters - that is what once broke "Neo strafe"
   across two cues ("...怎么把 Neo" / "strafe 接成前向 bhop"). Splitting happens
   after merging, so merging is deliberately not width-capped: a merge that makes
   a line too long simply gets re-split at a better boundary.

   The original line is cut wherever the Chinese is. There is no word alignment
   to go on, so the cut is placed by clause: when both lines have the same
   number of clause breaks, the Chinese cut at its Nth break puts the original's
   cut at its Nth too. Otherwise the original is cut the same proportion of the
   way through, at the nearest clause break, else (English) before the nearest
   "and", "which", "because" and the like, else at the nearest word gap - or, in
   a script written without spaces, between two characters. That is a guess, and
   every guessed pair is printed so it can be read and, where the halves do not
   match, fixed by cutting that segment by hand in the segments JSON. An original
   line wider than --orig-maxw forces a split the same way.

4. PERIODS. Captions carry no 。. This runs after splitting so 。 still serves as
   the preferred split point; whatever survives mid-line becomes a space, and a
   trailing one is dropped. The original line loses a trailing full stop to
   match; the ones inside it stay, because a sentence needs them to be readable.
"""
import argparse, json, re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import text_width, missing_glyphs
from check_simplified import find_traditional

PUNCT = "，。；：？！、—"
HAN = "\u4e00-\u9fff"
# scripts written without spaces between words: kana and Han
NOSPACE = "\u3040-\u30ff\u3400-\u4dbf" + HAN
ENDS_SENTENCE = re.compile(r'[.!?。！？…]["\')\]’”」』]?\s*$')
# where an original line may be cut: after clause punctuation, before the next
# word - Latin punctuation needs the space after it (3.5, e.g.), CJK does not
ORIG_BREAK = re.compile(r'[,;:.!?…—–]["\')\]’”]?\s+|[、。，；：！？]["」』’”]?\s*')
# words an English clause starts with - the next best place when there is no
# punctuation, which in an ASR transcript is most of the time
EN_JOINER = re.compile(r"(?:and|but|or|so|because|which|when|while|if|then|where|who|"
                       r"before|after|until|unless|although|though|since|whereas)\b", re.I)
# a line in a space-less script must not start with these, nor end with those
NO_START = "ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮー、。，．！？」』）〕］｝〉》・ゝゞ々…"
NO_END = "「『（〔［｛〈《"


def nch(t):
    return len(re.sub(r"\s", "", t))


def fmt(s):
    h = int(s // 3600); m = int(s % 3600 // 60); x = s % 60
    return f"{h:02d}:{m:02d}:{x:06.3f}".replace(".", ",")


def join_zh(a, b):
    """Concatenate, inserting a space only where CJK meets Latin."""
    if re.search(r"[A-Za-z0-9]$", a) and re.match(r"^[A-Za-z0-9一-鿿]", b):
        return a + " " + b
    if re.search(r"[一-鿿]$", a) and re.match(r"^[A-Za-z0-9]", b):
        return a + " " + b
    return a + b


def drop_periods(t):
    """No 。 in a caption: a mid-line one becomes a space, a trailing one goes."""
    t = re.sub(r"\s*[。．]+\s*", " ", t).strip()
    return re.sub(r"(?<!\.)\.$", "", t).strip()


def clean_orig(t):
    """One line, single-spaced, without the caption track's own markup."""
    t = re.sub(r"[\[［][^\[\]［］]{1,20}[\]］]|^\s*>>+", " ", t or "")   # [Music], [音楽], >>
    return re.sub(r"\s+", " ", t).strip()


def join_orig(a, b):
    """Concatenate two pieces of the original line: a space, unless the script has none."""
    if not a or not b:
        return a or b
    tight = f"[{NOSPACE}、。，；：！？」』]"
    return a + b if re.search(tight + "$", a) and re.match(f"[{NOSPACE}「『]", b) else a + " " + b


def split_orig(e, zh, p):
    """Cut the original line to go with the Chinese cut at index p.

    Returns (first, second, guessed). guessed=False only when the two lines have
    the same number of clause breaks, so the Nth one lines up with the Nth.
    """
    if not e:
        return "", "", False
    marks = [m.end() for m in re.finditer(f"[{PUNCT}]", zh) if m.end() < len(zh)]
    breaks = [m.end() for m in ORIG_BREAK.finditer(e) if m.end() < len(e)]
    cut = lambda q: (e[:q].strip(), e[q:].strip())
    if p in marks and len(marks) == len(breaks):
        return (*cut(breaks[marks.index(p)]), False)
    r = nch(zh[:p]) / max(nch(zh), 1)
    near = lambda qs: min(qs, key=lambda q: abs(q / len(e) - r))
    gaps = [m.end() for m in re.finditer(r"\s+", e)]
    # between two characters of a space-less script, where a line may break
    inside = [q for q in range(1, len(e))
              if not e[q - 1].isspace() and not e[q].isspace()
              and (re.match(f"[{NOSPACE}]", e[q - 1]) or re.match(f"[{NOSPACE}]", e[q]))
              and e[q] not in NO_START and e[q - 1] not in NO_END]
    for cands, reach in ((breaks, 0.18),
                         ([q for q in gaps if EN_JOINER.match(e, q)], 0.15),
                         (gaps + inside, 1)):
        cands = [q for q in cands if abs(q / len(e) - r) <= reach]
        if cands:
            return (*cut(near(cands)), True)
    return e, "", True             # a single word: it stays with the first half


def best_split(t):
    """Index to cut at: punctuation nearest the middle, else a safe space."""
    cands = [m.end() for m in re.finditer(f"[{PUNCT}]", t)]
    cands = [p for p in cands if 3 <= p <= len(t) - 2]
    if cands:
        return min(cands, key=lambda p: abs(p - len(t) / 2))
    # a space is only safe if it is not inside a multi-word Latin term
    sp = [m.start() for m in re.finditer(r" ", t)
          if 3 <= m.start() <= len(t) - 2
          and not (re.search(r"[A-Za-z]$", t[:m.start()])
                   and re.match(r"^[A-Za-z]", t[m.start() + 1:]))]
    return min(sp, key=lambda p: abs(p - len(t) / 2)) if sp else None


def build(segments, font, size=54, variation=None, maxw=1100,
          max_dur=6.0, gap=0.05, min_dur=0.55, max_cps=16.0, target_cps=13.0,
          orig_size=32, orig_maxw=1300, zh_only=False, orig_font=None, orig_index=0):
    """Cues as [start, end, zh, source_cue, orig, orig_cut_was_guessed]."""
    W = lambda t: text_width(t, font, size, variation=variation)
    if orig_font:
        WO = lambda t: text_width(t, orig_font, orig_size, orig_index) if t else 0
    else:
        WO = lambda t: text_width(t, font, orig_size, variation=variation) if t else 0
    said = lambda s: s.get("orig") if s.get("orig") is not None else s.get("en")

    kept = [s for s in segments if (s.get("zh") or "").strip()]
    kept.sort(key=lambda s: s["start"])
    cues = [[s["start"], s["end"], s["zh"].replace("\n", ""), s["i"],
             "" if zh_only else clean_orig(said(s))] for s in kept]

    # which segments continue the previous sentence, per the original
    spoken = {s["i"]: said(s) or "" for s in segments}
    ids = [s["i"] for s in kept]
    cont = {}
    for k, sid in enumerate(ids):
        prev = ids[k - 1] if k > 0 else None
        cont[sid] = bool(prev and not ENDS_SENTENCE.search(spoken.get(prev, "").strip()))

    # --- pass 1: merge only true sentence continuations -------------------
    changed = True
    while changed:
        changed = False
        for i in range(len(cues)):
            nxt = cues[i + 1][0] if i + 1 < len(cues) else cues[i][1] + 9
            if nxt - cues[i][0] >= 0.50:
                continue
            if i > 0 and cont.get(cues[i][3]):
                cues[i - 1][2] = join_zh(cues[i - 1][2], cues[i][2])
                cues[i - 1][4] = join_orig(cues[i - 1][4], cues[i][4])
                cues[i - 1][1] = max(cues[i - 1][1], cues[i][1])
                del cues[i]; changed = True; break
            if i + 1 < len(cues) and cont.get(cues[i + 1][3]):
                cues[i + 1][0] = cues[i][0]
                cues[i + 1][2] = join_zh(cues[i][2], cues[i + 1][2])
                cues[i + 1][4] = join_orig(cues[i][4], cues[i + 1][4])
                del cues[i]; changed = True; break

    # --- pass 2: timing hygiene -------------------------------------------
    n = len(cues)
    for i, c in enumerate(cues):
        nxt = cues[i + 1][0] if i + 1 < n else c[1] + max_dur
        if c[1] - c[0] > max_dur:
            c[1] = c[0] + max_dur
        want = max(0.45, nch(c[2]) / target_cps)
        if c[1] - c[0] < want:
            c[1] = min(c[0] + want, nxt - gap)
        if c[1] > nxt - gap:
            c[1] = nxt - gap
        if c[1] <= c[0] + 0.30:
            c[1] = c[0] + 0.30
    for i in range(n - 1):
        if cues[i][1] > cues[i + 1][0]:
            cues[i][1] = max(cues[i][0] + 0.25, cues[i + 1][0] - 0.01)

    # --- pass 3: split anything too wide for one line, in either language ---
    def split(st, en, t, e, guessed=False, depth=0):
        whole = [[st, en, t, e, guessed]]
        if (W(t) <= maxw and WO(e) <= orig_maxw) or depth >= 3:
            return whole
        p = best_split(t)
        if p is None:
            return whole
        a, b = t[:p].strip(), t[p:].strip()
        if not a or not b:
            return whole
        mid = st + (en - st) * nch(a) / max(nch(a) + nch(b), 1)
        if mid - st < min_dur or en - mid < min_dur:
            return whole
        if nch(a) / (mid - st) > max_cps or nch(b) / (en - mid) > max_cps:
            return whole
        ea, eb, g = split_orig(e, t, p)
        g = g or guessed
        return split(st, mid, a, ea, g, depth + 1) + split(mid, en, b, eb, g, depth + 1)

    out = []
    for gid, c in enumerate(cues):
        # [start, end, zh, provenance (which original cue this came from), orig, guessed]
        out.extend([st, en, t, gid, e, g] for st, en, t, e, g in split(c[0], c[1], c[2], c[4]))
    # --- pass 4: no full stops ---------------------------------------------
    for p in out:
        p[2] = drop_periods(p[2])
        p[4] = re.sub(r"(?<![.。])[.。]$", "", p[4]).strip()
    out = [p for p in out if p[2]]
    for i in range(len(out) - 1):
        if out[i][1] > out[i + 1][0] - 0.01:
            out[i][1] = out[i + 1][0] - 0.01
        if out[i][1] <= out[i][0]:
            out[i][1] = out[i][0] + 0.20
    return out


def report(out, font, size, variation, maxw, orig_size=32, orig_maxw=1300, zh_only=False,
           orig_font=None, orig_index=0):
    """(counts, notes): the numbers to print, and what the non-obvious ones refer to."""
    W = lambda t: text_width(t, font, size, variation=variation)
    if orig_font:
        WO = lambda t: text_width(t, orig_font, orig_size, orig_index)
    else:
        WO = lambda t: text_width(t, font, orig_size, variation=variation)
    ws = [W(c[2]) for c in out]
    es = [WO(c[4]) if c[4] else 0 for c in out]

    trad = find_traditional("".join(c[2] for c in out))
    tofu = missing_glyphs("".join(c[2] for c in out), font, variation=variation)
    if orig_font:
        tofu_o = missing_glyphs("".join(c[4] for c in out), orig_font, orig_index)
    else:
        tofu_o = missing_glyphs("".join(c[4] for c in out), font, variation=variation)
    notes = []
    if trad:
        notes.append("not_simplified - Traditional characters in the Chinese: " + " ".join(trad))
    if tofu:
        notes.append("no_glyph - the font cannot draw, in the Chinese line: " + " ".join(tofu))
    if tofu_o:
        notes.append("no_glyph - the font cannot draw, in the original line: " + " ".join(tofu_o)
                     + "\n    give --orig-font a font that has them, here and to build_overlay.py")

    issues = {
        "cues": len(out),
        "max_width_px": round(max(ws)),
        "over_maxw": sum(1 for x in ws if x > maxw),
        **({} if zh_only else {
            "orig_max_width_px": round(max(es)),
            "orig_over_maxw": sum(1 for x in es if x > orig_maxw),
            "orig_missing": sum(1 for c in out if not c[4]),
            "orig_cut_guessed": sum(1 for c in out if c[5]),
        }),
        "overlaps": sum(1 for i in range(len(out) - 1) if out[i][1] > out[i + 1][0] + 1e-3),
        "too_fast_18cps": sum(1 for c in out if nch(c[2]) / (c[1] - c[0]) > 18),
        "under_0.35s": sum(1 for c in out if c[1] - c[0] < 0.35),
        "multiline": sum(1 for c in out if "\n" in c[2] or "\n" in c[4]),
        # a Latin letter or digit hard against a Chinese character, either way round
        "latin_cjk_runons": sum(1 for c in out
                                if re.search(f"[A-Za-z0-9][{HAN}]|[{HAN}][A-Za-z0-9]", c[2])),
        # only a boundary the splitter introduced can have broken a term; two
        # adjacent sentences that merely abut on Latin words are fine
        "term_split_across_cues": sum(
            1 for i in range(len(out) - 1)
            if out[i][3] == out[i + 1][3]
            and re.search(r"[A-Za-z]$", out[i][2]) and re.match(r"^[A-Za-z]", out[i + 1][2])),
        "not_simplified": len(trad),
        "no_glyph": len(tofu) + len(tofu_o),
    }
    return issues, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("segments"); ap.add_argument("out")
    ap.add_argument("--font", required=True)
    ap.add_argument("--size", type=int, default=54)
    ap.add_argument("--variation", default=None)
    ap.add_argument("--maxw", type=float, default=1100)
    ap.add_argument("--orig-size", type=int, default=32)
    ap.add_argument("--orig-maxw", type=float, default=1300)
    ap.add_argument("--orig-font", default=None,
                    help="font for the original line when --font lacks its script (Korean, say)")
    ap.add_argument("--orig-font-index", type=int, default=0, help="face within a .ttc")
    ap.add_argument("--zh-only", action="store_true",
                    help="no original line under the Chinese (the old single-line SRT)")
    a = ap.parse_args()

    segs = json.load(open(a.segments, encoding="utf-8"))
    kw = dict(orig_size=a.orig_size, orig_maxw=a.orig_maxw, zh_only=a.zh_only,
              orig_font=a.orig_font, orig_index=a.orig_font_index)
    out = build(segs, a.font, a.size, a.variation, a.maxw, **kw)
    with open(a.out, "w", encoding="utf-8") as f:
        for i, c in enumerate(out, 1):
            f.write(f"{i}\n{fmt(c[0])} --> {fmt(c[1])}\n{c[2]}\n"
                    + (f"{c[4]}\n" if c[4] else "") + "\n")

    issues, notes = report(out, a.font, a.size, a.variation, a.maxw, **kw)
    for k, v in issues.items():
        print(f"  {k}: {v}")
    for n in notes:
        print(f"\n  {n}")

    guessed = [(i, c) for i, c in enumerate(out, 1) if c[5]]
    if guessed:
        print("\nOriginal line cut by proportion, not by matching clauses - read each pair,"
              "\nand where the halves do not say the same thing, cut that segment in two"
              "\nyourself in the segments JSON:")
        for i, c in guessed:
            print(f"  {i:4d}  {fmt(c[0])}  {c[2]}\n        {'':12}  {c[4] or '(nothing)'}")
    print(f"\nwrote {a.out}")


if __name__ == "__main__":
    main()
