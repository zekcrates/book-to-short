r"""Thumbnail for a short: title rendered large, styled to match the video theme.

usage: python make_thumb.py shorts/NNN [--theme dark|paper]
"""
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from themes import get as theme_get

ROOT = Path(__file__).parent
FONT = ROOT / "fonts" / "PlayfairDisplay.ttf"
W, H = 1080, 1920


def wrap(text, font, max_w, draw):
    words, out, cur = text.split(), [], ""
    for w in words:
        t = f"{cur} {w}".strip()
        if cur and draw.textlength(t, font=font) > max_w:
            out.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        out.append(cur)
    return out


def main():
    args = sys.argv[1:]
    theme_override = None
    if "--theme" in args:
        i = args.index("--theme")
        if i + 1 >= len(args):
            sys.exit("--theme needs a name")
        theme_override = args[i + 1]
        args = args[:i] + args[i + 2:]
    if not args:
        sys.exit("usage: python make_thumb.py shorts/NNN [--theme dark|paper]")
    d = Path(args[0])
    title_file = d / "title.txt"
    if not title_file.exists():
        sys.exit(f"missing {title_file}")
    title = title_file.read_text(encoding="utf-8").strip().replace("\n", " ")
    if not title:
        sys.exit("title.txt is empty")

    theme_file = d / "theme.txt"
    theme_name = theme_override or (theme_file.read_text(encoding="utf-8")
                                    if theme_file.exists() else "")
    T = theme_get(theme_name)

    bg = Image.new("RGB", (W, H))
    for y in range(H):
        t = y / H
        bg.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in
                                  zip(T["thumb_bg_top"], T["thumb_bg_bot"])))
    bg = bg.resize((W, H))

    if T["thumb_stars"]:
        rng = random.Random(hash(title) & 0xffffffff)
        stars = Image.new("RGB", (W, H), (0, 0, 0))
        sd = ImageDraw.Draw(stars)
        for _ in range(140):
            x, y = rng.randrange(W), rng.randrange(H)
            b = rng.randrange(60, 160)
            sd.point((x, y), fill=(b, b, min(255, b + 20)))
        for _ in range(14):
            x, y = rng.randrange(W), rng.randrange(H)
            b = rng.randrange(180, 255)
            r = rng.randrange(3, 8)
            sd.line((x - r, y, x + r, y), fill=(b, b, b), width=1)
            sd.line((x, y - r, x, y + r), fill=(b, b, b), width=1)
        bg = Image.blend(bg, Image.blend(bg, stars, 0.9), 0.9)

    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    size, lines = 200, [title]
    while size > 40:
        font = ImageFont.truetype(str(FONT), size)
        lines = wrap(title, font, W - 200, probe)
        if len(lines) <= 5 and all(probe.textlength(l, font=font) <= W - 200
                                   for l in lines):
            break
        size -= 8
    font = ImageFont.truetype(str(FONT), size)
    line_h = int(size * 1.18)

    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    total_h = line_h * len(lines)
    y = (H - total_h) // 2
    for l in lines:
        w = probe.textlength(l, font=font)
        gd.text(((W - w) / 2, y), l, font=font, fill=T["thumb_glow"])
        y += line_h
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    bg = Image.blend(bg, Image.blend(bg, glow, 0.55), 1.0)

    td = ImageDraw.Draw(bg)
    y = (H - total_h) // 2
    for l in lines:
        w = probe.textlength(l, font=font)
        td.text(((W - w) / 2 + 4, y + 6), l, font=font, fill=T["thumb_shadow"])
        td.text(((W - w) / 2, y), l, font=font, fill=T["thumb_ink"])
        y += line_h

    for x, yy, w2, h2, t2 in T["frame"]:
        td.rectangle((x, yy, x + w2, yy + h2), outline=T["frame_rgb"], width=t2)

    bg.save(d / "thumbnail.jpg", quality=92)
    print(f"thumbnail: {d / 'thumbnail.jpg'} ({len(lines)} lines, "
          f"font {size}px, theme: {theme_name.strip() or 'dark'})")


if __name__ == "__main__":
    main()
