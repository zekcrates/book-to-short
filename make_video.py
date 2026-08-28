r"""Assemble the 1080x1920 short: gradient background + reading-page subtitles + narration.

Structure: title card -> passage pages with word-by-word karaoke sweep -> end card.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from themes import get as theme_get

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
