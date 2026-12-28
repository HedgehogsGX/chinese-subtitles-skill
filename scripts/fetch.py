# -*- coding: utf-8 -*-
"""Download a video from a link, with its captions in the language it is spoken in,
its title, description and cover.

Run:
  python fetch.py "URL" [--outdir work] [--lang ja] [--no-video]
                        [--cookies-from-browser chrome]

Writes into outdir - by default _work/<video id>, so that the working files stay
out of the folder that is handed over. <lang> is the video's own language: `en`
for an English video, so the names below are source.en.vtt, title.en.txt and so on.
  source.mp4             1920x1080 H.264 with AAC audio (see below)
  source.<lang>.vtt      captions in the spoken language: the creator's own track
                         if any, else ASR
  source.jpg             the cover - the video's own thumbnail, largest size offered
  source.info.json       everything yt-dlp knows about the video
  title.<lang>.txt       the original title, verbatim
  description.<lang>.txt the original description, verbatim - the deliverable TXT
                         translates this, so it is kept exactly as uploaded
  origin.zh.txt          the 【原视频】 block (link, author, upload date) that ends
                         the deliverable TXT - paste it in verbatim
and prints what the rest of the pipeline needs: size, fps, duration, frame count,
the language and which caption track it took, and the folder and file name the
four deliverables go under. --no-video skips the video itself, for when the user
already has the file and only the captions, text and cover are missing.

Works for YouTube and anything else yt-dlp supports. Quote the URL: unquoted, zsh
treats the `?` in a YouTube link as a glob and the `&` as a command separator.

The format is pinned, not "best":
- 1920x1080, because render.py, build_overlay.py and verify.py all draw on a fixed
  1920x1080 frame. A 16:9 source that only exists smaller is upscaled here. Any
  other shape is reported and left alone - a 1920x1080 overlay on it would put the
  captions off-frame, and whether to pad it is the user's call.
- H.264 over VP9/AV1 at the same size, so any ffmpeg build can decode it.
- AAC audio. burn_in.py and splice.py copy the audio into the final MP4 untouched,
  and AAC is the audio codec every player and upload site accepts in an MP4; Opus
  in MP4 is not universally supported. Opus is converted to AAC here instead.

Language: the captions wanted are the ones in the language actually spoken, since
that line is drawn under the Chinese. YouTube says which that is in two places.
Its ASR track of the audio itself is the one keyed `<lang>-orig` (`en-orig`,
`ja-orig`); every other automatic track is a machine translation of that one. And
the metadata carries a `language`. The `-orig` key wins, then the metadata, then
English is assumed and said to be assumed. --lang overrides all three.

Caption choice: a creator-uploaded track in that language beats ASR - it usually
has the jargon right. Failing that, the `-orig` ASR track. A bare ASR `<lang>`
with no `-orig` anywhere is taken last and flagged: it may be a machine
translation, which would mean the video is not in that language at all.

The metadata is fetched once (-J) and the download runs from that saved JSON, so
YouTube sees one extraction rather than two - its bot check triggers on volume.
"""
import argparse, json, os, re, shutil, subprocess, sys

W, H = 1920, 1080
# conda's ffmpeg 4.3.2 renices itself to 19 under x264 - see references/pipeline.md
FFMPEG = "/opt/homebrew/bin/ffmpeg" if os.path.exists("/opt/homebrew/bin/ffmpeg") else "ffmpeg"


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def js_runtime():
    """YouTube needs a JS runtime or it 403s and drops formats. Deno is yt-dlp's default."""
    if shutil.which("deno"):
        return []
    for rt in ("node", "bun"):
        if shutil.which(rt):
            return ["--js-runtimes", rt]
    print("WARNING: no deno, node or bun on PATH - YouTube may drop formats or return 403")
    return []


def base(code):
    """`en-US` -> `en`: the language without its region, as used in file names."""
    return (code or "").split("-")[0].lower()


def spoken_language(info, forced=None):
    """(language code, how it is known) for the language the video is spoken in."""
    if forced:
        return forced, "--lang"
    orig = sorted(k[:-len("-orig")] for k in (info.get("automatic_captions") or {})
                  if k.endswith("-orig"))
    if orig:
        return orig[0], "YouTube's ASR track of the audio"
    if info.get("language"):
        return info["language"], "the video's metadata"
    return "en", "ASSUMED - nothing in the metadata says; give --lang if it is not English"


def pick_captions(info, lang):
    """Best track in the spoken language as (track key, is_asr), or (None, None)."""
    b = base(lang)
    manual = [k for k in (info.get("subtitles") or {}) if base(k) == b]
    for key in (lang, b, f"{b}-US", f"{b}-GB", *sorted(manual)):
        if key in manual:
            return key, False
    auto = info.get("automatic_captions") or {}
    for key in (f"{lang}-orig", f"{b}-orig", lang, b):
        if key in auto:
            return key, True
    return None, None


def deliver_names(title, video_id):
    """(folder, file base) the four deliverables go under: the original title.

    The folder is the title as uploaded. The files drop a trailing full stop, or
    "…an inch." would become "…an inch..mp4". A "/" cannot be in a file name.
    """
    folder = re.sub(r"[/\x00]", "-", title or "").strip() or video_id
    return folder, folder.rstrip(". ") or folder


def origin_block(info, url):
    """The 【原视频】 block that ends the deliverable TXT: link, author, upload date."""
    link = info.get("webpage_url") or url
    name = info.get("uploader") or info.get("channel") or ""
    handle = info.get("uploader_id") or ""
    author = f"{name} ({handle})" if name and handle and handle != name else (name or handle)
    d = info.get("upload_date") or ""
    date = f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 else ""
    return (f"【原视频】\n链接：{link or '（未提供）'}\n作者：{author or '（未提供）'}\n"
            f"发布日期：{date or '（未提供）'}\n")


def probe(path):
    d = json.loads(run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames"
                        ":format=duration", "-of", "json", path]).stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    return v, a, float(d["format"]["duration"])


def normalise(path, ffmpeg):
    """Make the file 1920x1080 with AAC audio. Returns a problem to report, or None."""
    v, a, _ = probe(path)
    if a is None:
        return "no audio track - burn_in.py maps the source audio and will fail"
    w, h = int(v["width"]), int(v["height"])
    resize = (w, h) != (W, H)
    if resize and abs(w / h - W / H) > 0.01:
        return (f"source is {w}x{h}, not 16:9 - captions drawn for a 1920x1080 frame "
                f"would land off-frame. Ask the user whether to pad it to 1920x1080.")
    reaudio = a["codec_name"] != "aac"
    if not resize and not reaudio:
        return None

    tmp = path + ".tmp.mp4"
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-stats", "-i", path]
    if resize:
        print(f"upscaling {w}x{h} -> {W}x{H}")
        cmd += ["-vf", f"scale={W}:{H}:flags=lanczos", "-c:v", "libx264", "-crf", "18",
                "-preset", "fast", "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-c:v", "copy"]
    if reaudio:
        print(f"converting {a['codec_name']} audio -> AAC")
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-c:a", "copy"]
    subprocess.run(cmd + ["-movflags", "+faststart", tmp, "-y"], check=True)
    os.replace(tmp, path)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--outdir", default=None, help="default: _work/<video id>")
    ap.add_argument("--lang", default=None,
                    help="language the video is spoken in, e.g. ja - default: from the metadata")
    ap.add_argument("--no-video", action="store_true",
                    help="captions, title and description only")
    ap.add_argument("--cookies-from-browser", default=None,
                    help="only with the user's go-ahead - it reads their browser login")
    ap.add_argument("--yt-dlp", default="yt-dlp")
    ap.add_argument("--ffmpeg", default=FFMPEG)
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)   # keep our lines in order with yt-dlp's

    common = js_runtime() + ["--no-playlist"]
    if a.cookies_from_browser:
        common += ["--cookies-from-browser", a.cookies_from_browser]
    if a.ffmpeg != "ffmpeg":
        common += ["--ffmpeg-location", a.ffmpeg]

    r = subprocess.run([a.yt_dlp, *common, "-J", a.url], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(r.stderr.strip() or "yt-dlp failed")
    info = json.loads(r.stdout)
    if info.get("_type") == "playlist":
        sys.exit("that is a playlist link - give the link of a single video")

    vid = re.sub(r"[^A-Za-z0-9._-]", "_", str(info.get("id") or "video"))
    a.outdir = a.outdir or os.path.join("_work", vid)
    src = os.path.join(a.outdir, "source")
    spoken, how = spoken_language(info, a.lang)
    code = base(spoken)

    os.makedirs(a.outdir, exist_ok=True)
    info_path = src + ".info.json"
    with open(info_path, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False)
    for name, key in ((f"title.{code}.txt", "title"), (f"description.{code}.txt", "description")):
        with open(os.path.join(a.outdir, name), "w", encoding="utf-8") as f:
            f.write(info.get(key) or "")
    with open(os.path.join(a.outdir, "origin.zh.txt"), "w", encoding="utf-8") as f:
        f.write(origin_block(info, a.url))

    lang, asr = pick_captions(info, spoken)
    cmd = [a.yt_dlp, *common, "--load-info-json", info_path, "-o", src + ".%(ext)s",
           "--write-thumbnail", "--convert-thumbnails", "jpg"]
    if a.no_video:
        cmd += ["--skip-download"]
    else:
        cmd += ["-f", "bv*+ba[ext=m4a]/bv*+ba/b", "-S", "res:1080,vcodec:h264",
                "--merge-output-format", "mp4", "--remux-video", "mp4", "-N", "4"]
    if lang:
        cmd += ["--write-auto-subs" if asr else "--write-subs", "--sub-langs", lang,
                "--sub-format", "vtt/best", "--convert-subs", "vtt"]
    print(" ".join(cmd), "\n")
    if subprocess.run(cmd).returncode != 0:
        sys.exit("download failed - see the yt-dlp output above")

    subs = f"{src}.{code}.vtt"
    if lang and lang != code and os.path.exists(f"{src}.{lang}.vtt"):
        os.replace(f"{src}.{lang}.vtt", subs)

    problem = None
    print()
    print(f"work folder: {a.outdir}")
    if not a.no_video:
        video = src + ".mp4"
        problem = normalise(video, a.ffmpeg)
        v, au, dur = probe(video)
        num, den = map(int, v["r_frame_rate"].split("/"))
        print(f"{video}\n  {v['width']}x{v['height']}  "
              f"{v['codec_name']}/{au['codec_name'] if au else 'no audio'}  "
              f"fps {num / den:g} ({v['r_frame_rate']})  duration {dur:.3f}s  "
              f"frames {v.get('nb_frames')}")

    print(f"language: {spoken}  ({how})")
    if not lang or not os.path.exists(subs):
        other = sorted({base(k) for k in (info.get("subtitles") or {}) if k != "live_chat"})
        print(f"captions: NONE - no '{code}' track. The video may be in another language "
              f"(give --lang), or it needs transcribing; tell the user before going further."
              + (f"\n  creator-uploaded tracks exist in: {', '.join(other)}" if other else ""))
    elif not asr:
        print(f"captions: {subs}  (creator-uploaded, '{lang}')")
    else:
        print(f"captions: {subs}  (ASR, '{lang}' - rolling captions, de-duplicate them)")
        if not lang.endswith("-orig"):
            print(f"  WARNING: ASR '{lang}' with no '-orig' track beside it may be machine-"
                  f"translated from another language - check the video is spoken in '{code}'")

    cover = src + ".jpg"
    if os.path.exists(cover):
        size = run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height",
                    "-of", "csv=s=x:p=0", cover]).stdout.strip()
        print(f"cover: {cover}  ({size})")
    else:
        print("cover: NONE - the site offered no thumbnail")

    desc = info.get("description") or ""
    print(f"title: {info.get('title')}")
    print(f"description: {len(desc.splitlines())} lines -> "
          f"{os.path.join(a.outdir, f'description.{code}.txt')}")
    folder, name = deliver_names(info.get("title"), vid)
    print(f"deliver as: {folder}/{name}.mp4  .srt  .txt  .jpg")
    if problem:
        print(f"\nPROBLEM: {problem}")
        sys.exit(3)


if __name__ == "__main__":
    main()
