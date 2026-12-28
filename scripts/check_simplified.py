# -*- coding: utf-8 -*-
"""Find Traditional characters in text that is meant to be Simplified Chinese.

Run:
  python check_simplified.py out.srt out.txt chapters.json

Prints every line that has one, and exits 1 if any did. In an .srt only the first
text line of each cue is checked - that is the Chinese line; the line under it is
the video's own language, and a Japanese or Traditional-Chinese original is
supposed to look the way it does. Any other file is checked whole, so in the
title-and-description TXT expect the uploader's name or a quoted original title
to show up: read the hits, they are not all mistakes.

How it tells, with no dictionary to ship: a character that Big5 can encode and
GB2312 cannot. Big5 is the Traditional set and GB2312 the Simplified one, and a
character both scripts share is in both. So 這 個 們 時 會 are caught, and so is
every other form that only Traditional writes.

What it cannot tell:
- A character that is correct in one Simplified word and a Traditional leak in
  another is in GB2312 and passes: 著 (著名, but 看著 should be 看着), 乾 (乾坤,
  but 乾净 should be 干净), 藉, 於. Only a phrase dictionary catches those.
- A few characters Simplified text does use are in Big5 and not GB2312. The
  common ones are in ALLOW; 瞭 is left out on purpose, because 瞭解 for 了解 is a
  far more likely sight than 瞭望.
"""
import re, sys

ALLOW = set("囧屌")


def _in(ch, codec):
    try:
        ch.encode(codec)
        return True
    except UnicodeEncodeError:
        return False


def find_traditional(text):
    """Traditional-only characters in `text`, in order of first appearance."""
    out = []
    for ch in text:
        if ("一" <= ch <= "鿿" and ch not in ALLOW and ch not in out
                and not _in(ch, "gb2312") and _in(ch, "big5")):
            out.append(ch)
    return out


def chinese_lines(path):
    """(line number, text) for every line of the file that should be Simplified."""
    lines = open(path, encoding="utf-8").read().split("\n")
    if not path.lower().endswith(".srt"):
        return list(enumerate(lines, 1))
    out = []
    for n, ln in enumerate(lines, 1):
        if "-->" in ln and n < len(lines):
            out.append((n + 1, lines[n]))          # the line after the timing line
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    bad = 0
    for path in sys.argv[1:]:
        for n, ln in chinese_lines(path):
            hit = find_traditional(ln)
            if hit:
                bad += 1
                print(f"{path}:{n}: {' '.join(hit)}   {re.sub(chr(10), ' ', ln.strip())[:60]}")
    print(f"{bad} line(s) with Traditional characters" if bad else "Simplified only")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
