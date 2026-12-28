# -*- coding: utf-8 -*-
"""Write the SRT that is handed over: dialogue and chapter lines, in one file.

Run:
  python merge_srt.py sub.srt "<name>.srt" [--chapters chapters.json]

sub.srt is what build_srt.py wrote - dialogue only, because build_overlay.py
draws the chapter lines separately, at their own height. The delivered file has
both, sorted by start time and renumbered, so what is in the SRT is what is on
screen. A chapter line and the caption spoken over it overlap in time; that is
correct, and players show both.

The result is checked for Traditional characters on the way out, chapter lines
included - they are typed by hand and never pass through build_srt.py.

The merged file is a deliverable, not an input. build_overlay.py and splice.py
take sub.srt; given this one together with --chapters they refuse, because every
chapter line would be drawn twice.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_overlay import read_srt
from build_srt import fmt
from check_simplified import find_traditional


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("srt"); ap.add_argument("out")
    ap.add_argument("--chapters", default=None)
    a = ap.parse_args()
    if os.path.abspath(a.srt) == os.path.abspath(a.out):
        sys.exit("the output would overwrite the dialogue SRT - splice.py still needs that one")

    cues = [(s, e, 1, t) for s, e, t in read_srt(a.srt)]
    chapters = json.load(open(a.chapters, encoding="utf-8")) if a.chapters else []
    for c in chapters:
        cues.append((float(c["start"]), float(c["end"]), 0, c["zh"]))   # 0: before dialogue
    cues.sort(key=lambda c: c[:3])

    with open(a.out, "w", encoding="utf-8") as f:
        for i, (s, e, _, t) in enumerate(cues, 1):
            f.write(f"{i}\n{fmt(s)} --> {fmt(e)}\n{t}\n\n")
    print(f"wrote {a.out}: {len(cues) - len(chapters)} dialogue + {len(chapters)} chapter cues")

    trad = find_traditional("".join(t.split("\n")[0] for _, _, _, t in cues))
    if trad:
        print("  Traditional characters in the Chinese lines: " + " ".join(trad))
        sys.exit(1)


if __name__ == "__main__":
    main()
