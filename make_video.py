r"""Assemble the 1080x1920 short: gradient background + reading-page subtitles + narration.

Structure: title card -> passage pages with word-by-word karaoke sweep -> end card.
Also generates thumbnail.jpg matching the video theme.
"""
import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Visual themes
# ---------------------------------------------------------------------------

DARK = {
    "bg_top": 0x15151F,
    "bg_bot": 0x000000,
    "page_ink": "&H00FFFFFF",
    "page_dim": "&H00505050",
    "title_ink": "&H00FFFFFF",
    "borders": [(44, 44, 992, 1832, 3, 0xFFFFFF, 0.75)],
    "vignette": True,
    "fade_color": "black",
    "thumb_bg_top": (21, 21, 31),
    "thumb_bg_bot": (0, 0, 0),
    "thumb_ink": (255, 214, 140),
    "thumb_glow": (160, 140, 90),
    "thumb_shadow": (0, 0, 0),
    "thumb_stars": True,
    "frame": [(44, 44, 992, 1832, 3)],
    "frame_rgb": (208, 208, 208),
}

PAPER = {
    "bg_top": 0xFEFDF8,
    "bg_bot": 0xF1EFE7,
    "page_ink": "&H00000000",
    "page_dim": "&H00B8BEBE",
    "title_ink": "&H00000000",
    "borders": [
        (30, 30, 1020, 1860, 2, 0x0A0A0A, 1.0),
        (54, 54, 972, 1812, 6, 0x0A0A0A, 1.0),
    ],
    "vignette": False,
    "fade_color": "white",
    "thumb_bg_top": (253, 252, 247),
    "thumb_bg_bot": (241, 239, 231),
    "thumb_ink": (16, 16, 16),
    "thumb_glow": (208, 205, 192),
    "thumb_shadow": (186, 184, 174),
    "thumb_stars": False,
    "frame": [
        (30, 30, 1020, 1860, 2),
        (54, 54, 972, 1812, 6),
    ],
    "frame_rgb": (10, 10, 10),
}

INK = {
    "bg_top": 0x111A2E,
    "bg_bot": 0x060B16,
    "page_ink": "&H0078C8E8",
    "page_dim": "&H00846C60",
    "title_ink": "&H0090D4F0",
    "borders": [(44, 44, 992, 1832, 3, 0xE8C878, 0.70)],
    "vignette": True,
    "fade_color": "black",
    "thumb_bg_top": (17, 26, 46),
    "thumb_bg_bot": (6, 11, 22),
    "thumb_ink": (232, 200, 120),
    "thumb_glow": (110, 90, 45),
    "thumb_shadow": (0, 0, 0),
    "thumb_stars": True,
    "frame": [(44, 44, 992, 1832, 3)],
    "frame_rgb": (205, 175, 105),
}

SEPIA = {
    "bg_top": 0xF5EBD9,
    "bg_bot": 0xE9DCC4,
    "page_ink": "&H001F2E3A",
    "page_dim": "&H0094ACBA",
    "title_ink": "&H0014222E",
    "borders": [
        (30, 30, 1020, 1860, 2, 0x4A3826, 1.0),
        (54, 54, 972, 1812, 6, 0x4A3826, 1.0),
    ],
    "vignette": False,
    "fade_color": "0xF5EBD9",
    "thumb_bg_top": (245, 235, 217),
    "thumb_bg_bot": (233, 220, 196),
    "thumb_ink": (58, 46, 31),
    "thumb_glow": (214, 196, 160),
    "thumb_shadow": (196, 182, 156),
    "thumb_stars": False,
    "frame": [
        (30, 30, 1020, 1860, 2),
        (54, 54, 972, 1812, 6),
    ],
    "frame_rgb": (74, 56, 38),
}

THEMES = {"dark": DARK, "paper": PAPER, "ink": INK, "sepia": SEPIA}


def theme_get(name):
    return THEMES.get((name or "").strip().lower(), THEMES["dark"])


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if len(sys.argv) < 2:
    sys.exit("usage: python make_video.py shorts/NNN [--theme dark|paper]")
_args = sys.argv[1:]
_theme_override = None
if "--theme" in _args:
    _i = _args.index("--theme")
    if _i + 1 >= len(_args):
        sys.exit("--theme needs a name")
    _theme_override = _args[_i + 1]
    _args = _args[:_i] + _args[_i + 2:]
FFMPEG = shutil.which("ffmpeg") or (
    r"C:\Users\hardi\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin\ffmpeg.exe")
if not Path(FFMPEG).exists():
    sys.exit("ffmpeg not found - install: winget install Gyan.FFmpeg")

SHORT_DIR = Path(_args[0])
if not SHORT_DIR.is_dir():
    sys.exit(f"no such short folder: {SHORT_DIR}")
for _need in ("script.txt", "narration.mp3", "words.json"):
    if not (SHORT_DIR / _need).exists():
        hint = " - run make_narration.py first" if _need == "words.json" else ""
        sys.exit(f"missing {SHORT_DIR / _need}{hint}")

WORDS = json.loads((SHORT_DIR / "words.json").read_text(encoding="utf-8"))
WORDS = [w for w in WORDS if w["word"].strip()]

_script = (SHORT_DIR / "script.txt").read_text(encoding="utf-8")
_paras = [p.split() for p in re.split(r"\n\s*\n", _script.strip())]
_flat = [w for p in _paras for w in p]
if len(_flat) != len(WORDS):
    sys.exit(f"script.txt has {len(_flat)} words but narration has {len(WORDS)}.\n"
             f"    re-run make_narration.py {SHORT_DIR}")

_split = len(_paras[0]) - 1
TITLE_HOLD = WORDS[_split]["end"] + 0.5
WORDS = WORDS[_split + 1:]
_para_ends = set()
_c = 0
for p in _paras:
    _c += len(p)
    _para_ends.add(_c - 1)
_para_ends -= set(range(_split + 1))

LAST_END = WORDS[-1]["end"]
DURATION = LAST_END + 2.5
if DURATION < 30:
    print(f"warning: video is {DURATION:.0f}s (under 30s Shorts minimum)")
elif DURATION > 60:
    print(f"warning: video is {DURATION:.0f}s (over 60s)")

FONT = "EB Garamond"
TITLE_FONT = "Playfair Display"
FONTSIZE = 86
TITLE_SIZE = 88
MAX_CHARS = 13
MAX_LINES = 7

_theme_file = SHORT_DIR / "theme.txt"
_theme_name = _theme_override or (_theme_file.read_text(encoding="utf-8")
                                  if _theme_file.exists() else "")
T = theme_get(_theme_name)
PAGE_INK = T["page_ink"]
PAGE_DIM = T["page_dim"]
TITLE_INK = T["title_ink"]
BG_TOP = T["bg_top"]
BG_BOT = T["bg_bot"]


def ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def clean(s):
    return s.replace("\\", "").replace("{", "").replace("}", "")


def wrap(text, width_chars):
    words, out, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width_chars:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        out.append(cur)
    return out


# --- lay the passage out into rendered lines; None = paragraph gap
rendered = []
current, width, lines_since_gap = [], 0, 99

def end_line():
    global current, width
    if current:
        rendered.append(current)
        current, width = [], 0

for n, w in enumerate(WORDS):
    g = n + _split + 1
    token = clean(w["word"])
    if current and width + 1 + len(token) > MAX_CHARS:
        end_line()
    current.append((n, token))
    width += (1 if width else 0) + len(token)
    if g in _para_ends:
        end_line()
        if lines_since_gap >= 2:
            rendered.append(None)
            lines_since_gap = 0
end_line()

pages, buf, count = [], [], 0
for l in rendered:
    if l is not None:
        count += 1
    buf.append(l)
    if count >= MAX_LINES:
        pages.append(buf)
        buf, count = [], 0
if buf and any(l is not None for l in buf):
    pages.append(buf)
PAGE_HEIGHT = max(
    sum(1 for l in page if l is not None) + sum(1 for l in page if l is None)
    for page in pages)

page_of = {}
for p, page in enumerate(pages):
    for line in page:
        if line is not None:
            for i, _ in line:
                page_of[i] = p

events = []
for p, page in enumerate(pages):
    idxs = [i for line in page if line is not None for i, _ in line]
    start = TITLE_HOLD if p == 0 else WORDS[idxs[0]]["start"]
    end = (LAST_END + 0.4) if p == len(pages) - 1 \
        else min((WORDS[[i for line in pages[p + 1] if line is not None
                         for i, _ in line][0]]["start"]
                  if any(line is not None for line in pages[p + 1])
                  else WORDS[idxs[-1]]["end"] + 1.5),
                 WORDS[idxs[-1]]["end"] + 1.5)
    text_lines = []
    for line in page:
        if line is None:
            text_lines.append("")
            continue
        parts = []
        for i, token in line:
            nxt = idxs[idxs.index(i) + 1] if i != idxs[-1] else None
            dur = (WORDS[nxt]["start"] if nxt else WORDS[i]["end"] + 0.3) - WORDS[i]["start"]
            if p == 0 and WORDS[i]["start"] < start - 0.15:
                dur = 0
            parts.append(r"{\kf" + str(max(0, round(dur * 100))) + r"}" + token)
        text_lines.append(" ".join(parts))
    while len(text_lines) < PAGE_HEIGHT:
        text_lines.append("")
    events.append((start, end, r"\N".join(text_lines)))

TITLE = r"\N".join(wrap((SHORT_DIR / "title.txt").read_text(encoding="utf-8").strip(), 18))
ENDCARD = r"\N".join(wrap((SHORT_DIR / "endcard.txt").read_text(encoding="utf-8").strip(), 18))

ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Page,{FONT},{FONTSIZE},{PAGE_INK},{PAGE_DIM},&H00000000,&H00000000,0,0,0,0,100,100,2,0,1,0,0,5,110,110,60,1
Style: Title,{TITLE_FONT},{TITLE_SIZE},{TITLE_INK},&H000000FF,&H00000000,&H00000000,0,1,0,0,100,100,1,0,1,0,0,5,70,70,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.30,{ts(TITLE_HOLD)},Title,,0,0,0,,{{\\blur1\\fad(400,400)}}{TITLE}
"""
for start, end, text in events:
    ass += f"Dialogue: 0,{ts(start)},{ts(end)},Page,,0,0,0,,{text}\n"
ass += f"Dialogue: 0,{ts(LAST_END + 0.5)},{ts(DURATION)},Title,,0,0,0,,{{\\fad(500,0)}}{ENDCARD}\n"
(SHORT_DIR / "subs.ass").write_text(ass, encoding="utf-8")

ass_path = str(SHORT_DIR / "subs.ass").replace("\\", "/").replace(":", "\\:")
fonts_dir = str(Path(__file__).parent / "fonts").replace("\\", "/").replace(":", "\\:")
_borders = "".join(
    f"drawbox=x={x}:y={y}:w={w}:h={h}:color=0x{c:06X}@{op}:t={t},"
    for x, y, w, h, t, c, op in T["borders"])
_vignette = "vignette=angle=PI/4.5," if T["vignette"] else ""
_fade = T["fade_color"]
cmd = [
    FFMPEG, "-y",
    "-f", "lavfi", "-i",
    f"gradients=s=1080x1920:d={DURATION}:c0=0x{BG_TOP:06X}:c1=0x{BG_BOT:06X}:"
    f"x0=540:y0=900:x1=540:y1=100:speed=0.006",
    "-i", str(SHORT_DIR / "narration.mp3"),
    "-f", "lavfi", "-i",
    f"anoisesrc=color=brown:amplitude=0.35:d={DURATION}:seed=42",
    "-vf", (f"fps=30,"
            f"{_borders}"
            f"{_vignette}"
            f"fade=t=in:st=0:d=0.6:color={_fade},"
            f"fade=t=out:st={DURATION - 1.2:.2f}:d=1.2:color={_fade},"
            f"ass='{ass_path}':fontsdir='{fonts_dir}'"),
    "-filter_complex",
    "[2:a]lowpass=f=300,volume=0.30[bed];"
    "[1:a][bed]amix=inputs=2:duration=first:weights=1 1,apad,"
    f"afade=t=out:st={DURATION - 1.5:.2f}:d=1.5[aout]",
    "-map", "0:v", "-map", "[aout]",
    "-t", f"{DURATION:.2f}",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "160k",
    str(SHORT_DIR / "short.mp4"),
]
proc = subprocess.run(cmd, capture_output=True, text=True)
if proc.returncode != 0:
    tail = [l for l in (proc.stderr or "").splitlines() if l.strip()][-3:]
    sys.exit("ffmpeg failed:\n    " + "\n    ".join(tail))
print(f"video: {SHORT_DIR / 'short.mp4'} ({DURATION:.1f}s, {len(pages)} pages, "
      f"theme: {_theme_name.strip() or 'dark'})")


# ---------------------------------------------------------------------------
# Thumbnail (generated after every video)
# ---------------------------------------------------------------------------

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    ROOT = Path(__file__).parent
    THUMB_FONT = ROOT / "fonts" / "PlayfairDisplay.ttf"
    TW, TH = 1080, 1920

    def thumb_wrap(text, font, max_w, draw):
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

    d = SHORT_DIR
    title_file = d / "title.txt"
    if title_file.exists():
        title = title_file.read_text(encoding="utf-8").strip().replace("\n", " ")
        if title:
            bg = Image.new("RGB", (TW, TH))
            for y in range(TH):
                t = y / TH
                bg.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in
                                          zip(T["thumb_bg_top"], T["thumb_bg_bot"])))
            bg = bg.resize((TW, TH))

            if T["thumb_stars"]:
                rng = random.Random(hash(title) & 0xffffffff)
                stars = Image.new("RGB", (TW, TH), (0, 0, 0))
                sd = ImageDraw.Draw(stars)
                for _ in range(140):
                    x, y = rng.randrange(TW), rng.randrange(TH)
                    b = rng.randrange(60, 160)
                    sd.point((x, y), fill=(b, b, min(255, b + 20)))
                for _ in range(14):
                    x, y = rng.randrange(TW), rng.randrange(TH)
                    b = rng.randrange(180, 255)
                    r = rng.randrange(3, 8)
                    sd.line((x - r, y, x + r, y), fill=(b, b, b), width=1)
                    sd.line((x, y - r, x, y + r), fill=(b, b, b), width=1)
                bg = Image.blend(bg, Image.blend(bg, stars, 0.9), 0.9)

            probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
            size, lines = 200, [title]
            while size > 40:
                font = ImageFont.truetype(str(THUMB_FONT), size)
                lines = thumb_wrap(title, font, TW - 200, probe)
                if len(lines) <= 5 and all(probe.textlength(l, font=font) <= TW - 200
                                           for l in lines):
                    break
                size -= 8
            font = ImageFont.truetype(str(THUMB_FONT), size)
            line_h = int(size * 1.18)

            glow = Image.new("RGB", (TW, TH), (0, 0, 0))
            gd = ImageDraw.Draw(glow)
            total_h = line_h * len(lines)
            y = (TH - total_h) // 2
            for l in lines:
                w = probe.textlength(l, font=font)
                gd.text(((TW - w) / 2, y), l, font=font, fill=T["thumb_glow"])
                y += line_h
            glow = glow.filter(ImageFilter.GaussianBlur(18))
            bg = Image.blend(bg, Image.blend(bg, glow, 0.55), 1.0)

            td = ImageDraw.Draw(bg)
            y = (TH - total_h) // 2
            for l in lines:
                w = probe.textlength(l, font=font)
                td.text(((TW - w) / 2 + 4, y + 6), l, font=font, fill=T["thumb_shadow"])
                td.text(((TW - w) / 2, y), l, font=font, fill=T["thumb_ink"])
                y += line_h

            for x, yy, w2, h2, t2 in T["frame"]:
                td.rectangle((x, yy, x + w2, yy + h2), outline=T["frame_rgb"], width=t2)

            bg.save(d / "thumbnail.jpg", quality=92)
            print(f"thumbnail: {d / 'thumbnail.jpg'} ({len(lines)} lines, font {size}px)")

except ImportError:
    pass  # PIL not installed - skip thumbnail
