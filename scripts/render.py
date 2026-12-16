# -*- coding: utf-8 -*-
"""Render a caption as a transparent 1920x1080 RGBA overlay.

White text, hard dark stroke, soft blurred shadow underneath, no background box.
A caption is one Chinese line, with the line as it was said in the video's own
language under it in a smaller size; both are drawn by the same code so they
share one look.

The shadow is not decoration. A stroke alone survives dark footage but disappears
into bright, busy frames (white sand, snow, muzzle flash) where the outline has
nothing to contrast against. The blurred dark halo gives the glyphs a local
darkening to sit on, which is what keeps them readable at the worst moments.
"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
DIALOGUE_BOTTOM = 975      # bottom of the text block; clears a typical FPS HUD.
                           # Other footage puts other things here - check a frame.
ZH_SIZE, ZH_STROKE = 54, 5
ORIG_SIZE, ORIG_STROKE = 32, 3   # the original-language line under the Chinese one
ORIG_GAP = -6              # px between the two lines' boxes. The font's line box is
                           # 1.45x its size, so stacked untouched the pair drifts apart
SAFE_W = 1760              # a line wider than this is drawn smaller rather than clipped


def load_font(fontpath, size, index=0, variation=None):
    f = ImageFont.truetype(fontpath, size, index=index)
    if variation:
        # variable fonts (e.g. the Google Fonts Noto Sans SC) need an instance
        f.set_variation_by_name(variation)
    return f


def render_rows(rows, fontpath, box_bottom=DIALOGUE_BOTTOM, index=0, W=W, H=H,
                variation=None, gap=0, shadow=True,
                fill=(255, 255, 255, 255), stroke_fill=(0, 0, 0, 255)):
    """Return an RGBA overlay with `rows` stacked and centred, block bottom at box_bottom.

    rows: [(text, size, stroke) or (text, size, stroke, (fontpath, index))], top to
    bottom. A row without its own font uses `fontpath`. An empty text still takes
    its row's height, which is how a caption with no original line keeps its
    Chinese line level with its neighbours'.
    """
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    probe = ImageDraw.Draw(img)
    laid = []
    for text, size, st, *own in rows:
        args = (*own[0], None) if own and own[0] else (fontpath, index, variation)
        f = load_font(args[0], size, args[1], args[2])
        tw = probe.textlength(text, font=f)
        while tw > SAFE_W and size > 12:          # never off-frame
            size -= 1
            f = load_font(args[0], size, args[1], args[2])
            tw = probe.textlength(text, font=f)
        asc, desc = f.getmetrics()
        laid.append((text, f, tw, asc + desc, st))

    y0 = box_bottom - sum(r[3] for r in laid) - gap * (len(laid) - 1)

    if shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ds = ImageDraw.Draw(sh)
        y = y0
        for text, f, tw, lh, st in laid:
            if text:
                ds.text(((W - tw) / 2, y + 4), text, font=f, fill=(0, 0, 0, 190),
                        stroke_width=st + 3, stroke_fill=(0, 0, 0, 190))
            y += lh + gap
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(6)))

    d = ImageDraw.Draw(img)
    y = y0
    for text, f, tw, lh, st in laid:
        if text:
            d.text(((W - tw) / 2, y), text, font=f, fill=fill,
                   stroke_width=st, stroke_fill=stroke_fill)
        y += lh + gap
    return img


def render_sub(lines, fontpath, size=ZH_SIZE, index=0, box_bottom=DIALOGUE_BOTTOM,
               W=W, H=H, variation=None, stroke=ZH_STROKE, **kw):
    """Lines all in one size - chapter lines, and captions with no original line."""
    return render_rows([(ln, size, stroke) for ln in lines], fontpath, box_bottom,
                       index, W, H, variation, **kw)


def render_caption(zh, orig, fontpath, size=ZH_SIZE, orig_size=ORIG_SIZE,
                   box_bottom=DIALOGUE_BOTTOM, variation=None, gap=ORIG_GAP,
                   orig_font=None, orig_index=0, **kw):
    """The Chinese line with the original line under it; the pair's bottom at box_bottom.

    orig_font: a font for the original line, when the Chinese one cannot draw its
    script (Korean, say). Default: the same font.
    """
    own = (orig_font, orig_index) if orig_font else None
    return render_rows([(zh, size, ZH_STROKE), (orig or "", orig_size, ORIG_STROKE, own)],
                       fontpath, box_bottom, variation=variation, gap=gap, **kw)


def text_width(text, fontpath, size=ZH_SIZE, index=0, variation=None):
    """Rendered pixel width - the real constraint on line length, not char count."""
    f = load_font(fontpath, size, index, variation)
    return ImageDraw.Draw(Image.new("RGB", (4, 4))).textlength(text, font=f)


def missing_glyphs(text, fontpath, index=0, variation=None):
    """Characters of `text` the font has no glyph for - they would burn in as boxes.

    Found by drawing: a character that comes out identical to U+FFFF, which no
    font has, was drawn with the same missing-glyph box.
    """
    f = load_font(fontpath, 40, index, variation)

    def ink(ch):
        im = Image.new("L", (96, 96), 0)
        ImageDraw.Draw(im).text((8, 8), ch, font=f, fill=255)
        return im.tobytes()

    box = ink("￿")
    return [ch for ch in sorted(set(text)) if not ch.isspace() and ink(ch) == box]
