r"""Generate narration audio + word timestamps from script.txt.

One narrator is picked at random per video from a pool of edge-tts and Kokoro voices.
"""
import asyncio
import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

SHORT_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("shorts/001")
FORCE = sys.argv[sys.argv.index("--voice") + 1] if "--voice" in sys.argv else None

FFMPEG = shutil.which("ffmpeg") or (
    r"C:\Users\hardi\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin\ffmpeg.exe")

POOL = [
    ("edge", "en-GB-RyanNeural"),
    ("edge", "en-GB-ThomasNeural"),
    ("edge", "en-GB-SteffanNeural"),
    ("edge", "en-GB-SoniaNeural"),
    ("edge", "en-US-AndrewNeural"),
    ("edge", "en-US-BrianNeural"),
    ("edge", "en-US-ChristopherNeural"),
    ("edge", "en-US-RogerNeural"),
    ("edge", "en-US-AriaNeural"),
    ("kokoro", "af_heart"),
    ("kokoro", "af_bella"),
    ("kokoro", "af_nicole"),
    ("kokoro", "bm_george"),
    ("kokoro", "bm_daniel"),
    ("kokoro", "bm_fable"),
]

if not (SHORT_DIR / "script.txt").exists():
    sys.exit(f"no script.txt in {SHORT_DIR}")

voice_file = SHORT_DIR / "voice.txt"
if FORCE:
    ENGINE, VOICE = FORCE.split(":", 1) if ":" in FORCE else ("edge", FORCE)
elif voice_file.exists():
    ENGINE, VOICE = voice_file.read_text(encoding="utf-8").strip().split(":", 1)
else:
    ENGINE, VOICE = random.choice(POOL)
voice_file.write_text(f"{ENGINE}:{VOICE}", encoding="utf-8")
print(f"voice: {ENGINE}/{VOICE}")

TEXT = re.sub(r"\s*\n\s*", " ",
              (SHORT_DIR / "script.txt").read_text(encoding="utf-8").strip())
WORDS_RAW = TEXT.split()
wc = len(WORDS_RAW)
if wc < 40:
    print(f"warning: script is only {wc} words (~{wc * 0.38:.0f}s) - video will be under 30s")
elif wc > 170:
    print(f"warning: script is {wc} words (~{wc * 0.38:.0f}s) - video will exceed 60s")


# ---------------------------------------------------------------------------
# Word alignment: map TTS boundary events onto script tokens
# edge-tts boundaries don't map 1:1 onto whitespace-split words (numbers
# expand, hyphens split, short words merge). This aligns them so words.json
# always matches script.txt word-for-word.
# ---------------------------------------------------------------------------

import re as _re


def _norm(s):
    return _re.sub(r"[^a-z0-9]", "", s.lower())


def _fallback(tokens, start, end):
    weights = [len(w) + 2 for w in tokens]
    for i, w in enumerate(tokens):
        if w.rstrip().endswith((".", "!", "?", ",", ";", ":")):
            weights[i] += 6
    span, total = max(0.0, end - start), sum(weights) or 1
    out, t = [], start
    for w, wt in zip(tokens, weights):
        d = span * wt / total
        out.append({"word": w, "start": round(t, 2), "end": round(t + d, 2)})
        t += d
    return out


def align_words(events, tokens):
    words = []
    events = [e for e in events if _norm(e["word"])]
    final_end = events[-1]["end"] if events else 0.0
    ei, frac = 0, 0.0
    last_end = 0.0

    def ev_span(ev, f_from, f_to):
        return round(ev["start"] + (ev["end"] - ev["start"]) * f_from, 2), \
               round(ev["start"] + (ev["end"] - ev["start"]) * f_to, 2)

    for i, tok in enumerate(tokens):
        tn = _norm(tok)
        if not tn:
            words.append({"word": tok, "start": last_end, "end": last_end})
            continue
        if ei < len(events):
            ev = events[ei]
            evn = _norm(ev["word"])
            left = evn[round(frac * len(evn)):]
            if left == tn:
                s, e = ev_span(ev, frac, 1.0)
                words.append({"word": tok, "start": s, "end": e})
                last_end, ei, frac = e, ei + 1, 0.0
                continue
            if left.startswith(tn):
                f2 = frac + len(tn) / max(1, len(evn))
                s, e = ev_span(ev, frac, min(f2, 1.0))
                words.append({"word": tok, "start": s, "end": e})
                last_end = e
                if f2 >= 1.0 - 1e-9:
                    ei, frac = ei + 1, 0.0
                else:
                    frac = f2
                continue
            if tn.startswith(left):
                acc, j = left, ei
                while acc != tn and j + 1 < len(events):
                    nxt = _norm(events[j + 1]["word"])
                    if tn.startswith(acc + nxt):
                        j += 1
                        acc += nxt
                    else:
                        break
                if acc == tn:
                    s, _ = ev_span(ev, frac, 1.0)
                    e = round(events[j]["end"], 2)
                    words.append({"word": tok, "start": s, "end": e})
                    last_end, ei, frac = e, j + 1, 0.0
                    continue
        words.extend(_fallback(tokens[i:], last_end, final_end))
        return words
    return words


# ---------------------------------------------------------------------------
# TTS engines
# ---------------------------------------------------------------------------

async def narrate_edge():
    import edge_tts
    tts = edge_tts.Communicate(TEXT, VOICE, rate="-30%", boundary="WordBoundary")
    words = []
    try:
        with open(SHORT_DIR / "narration.mp3", "wb") as f:
            async for chunk in tts.stream():
                if chunk["type"] == "audio":
                    f.write(chunk.get("Data") or chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    words.append({"word": chunk.get("text") or chunk["Text"],
                                  "start": (chunk.get("offset", chunk.get("Offset"))) / 1e7,
                                  "end": ((chunk.get("offset", chunk.get("Offset"))
                                           + chunk.get("duration", chunk.get("Duration", 0))) / 1e7)})
    except Exception as e:
        sys.exit(f"edge-tts failed: {e}")
    if not words:
        sys.exit("edge-tts returned no audio")
    save_words(align_words(words, WORDS_RAW), exact=True)


def narrate_kokoro():
    from kokoro import KPipeline
    import numpy as np
    import soundfile as sf
    pipeline = KPipeline(lang_code="a" if VOICE.startswith("a") else "b")
    chunks = [r.audio for r in pipeline(TEXT, voice=VOICE, speed=0.85)
              if r.audio is not None]
    if not chunks:
        sys.exit("Kokoro produced no audio")
    audio = np.concatenate(chunks)
    wav = SHORT_DIR / "narration.wav"
    sf.write(wav, audio, 24000)
    r = subprocess.run([FFMPEG, "-y", "-v", "error", "-i", str(wav),
                        "-codec:a", "libmp3lame", "-qscale:a", "3",
                        str(SHORT_DIR / "narration.mp3")], capture_output=True)
    if r.returncode != 0:
        sys.exit(f"wav->mp3 conversion failed: {r.stderr.decode()[:200]}")
    wav.unlink()
    dur = len(audio) / 24000
    weights = [len(w) + 2 for w in WORDS_RAW]
    for i, w in enumerate(WORDS_RAW[:-1]):
        if w.rstrip().endswith((".", "!", "?", ",", ";", ":")):
            weights[i] += 6
    t, words = 0.0, []
    for w, wt in zip(WORDS_RAW, weights):
        d = dur * wt / sum(weights)
        words.append({"word": w, "start": round(t, 2), "end": round(t + d, 2)})
        t += d
    save_words(words, exact=False)


def save_words(words, exact):
    (SHORT_DIR / "words.json").write_text(json.dumps(words, indent=1), encoding="utf-8")
    print(f"audio: narration.mp3, {len(words)} words "
          f"({'exact' if exact else 'estimated'} timings), "
          f"~{words[-1]['end']:.0f}s")


if ENGINE == "kokoro":
    narrate_kokoro()
else:
    try:
        asyncio.run(narrate_edge())
    except SystemExit as e:
        print(f"edge-tts failed ({e}) - falling back to kokoro/bm_george")
        ENGINE, VOICE = "kokoro", "bm_george"
        voice_file.write_text(f"{ENGINE}:{VOICE}", encoding="utf-8")
        print(f"voice: {ENGINE}/{VOICE}")
        narrate_kokoro()
