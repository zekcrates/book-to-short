# book-to-short — architecture

How a public-domain book becomes YouTube Shorts, and how the pieces connect.

## the big picture

```
books/*.txt ──> shorts/queue.json ──> shorts/00N/ ──> short.mp4 ──> YouTube
 (you drop)    passages waiting      one folder     ffmpeg       upload.py
               to become videos      per video      renders      (opt-in)
```

`pipeline.py` is the only command you normally run:

```
pipeline.py --count 3
 ├── pick_passage.py    ONLY when queue < count: consumes next book from books/
 ├── make_narration.py  script -> narration.mp3 + word-level timestamps
 ├── make_video.py      mp3 + timestamps -> 1080x1920 vertical mp4
 └── upload.py          only with --upload (or later via upload.py --all)
```

Every script also runs standalone for one-off fixes — see HOWTO.md.

## stage by stage

### pick_passage.py — book -> passages [Gemini free tier]
- splits the WHOLE book into sequential ~1400-word chunks — full coverage, no sampling
- feeds 22 chunks per LLM call, asks for up to 50 passages per call
- caps at the book's real capacity (`words // 800`, min 5) — never pads with weak ones
- each passage is rewritten into simple modern English (taste lives in prompts.py)
- dedupes against the queue, rejects anything under 40 or over 120 words
- saves queue.json after EVERY call — a rate limit never loses progress
- does NOT delete the book; deletion happens in pipeline.refill_queue(), only
  after extraction succeeded

### shorts/queue.json — the fuel tank
One JSON entry per future video. Fields: `title`, `hook` (stored but unused),
`passage`, `endcard_book`, `endcard_author`, optional `hashtags`, `theme_color`.
Entries are removed FOREVER once their video is built.
`add_manual.py` pushes your own found passage to the FRONT with zero LLM calls.

### pipeline.py — pop, build, consume
- pops up to 5 per run (FIFO, or --shuffle for random)
- derives the spoken hook FROM the title, so the voice and title card can
  never disagree (the LLM's own hook field is deliberately ignored)
- writes script/title/endcard/hashtags/theme into shorts/NNN/
- an entry is consumed the moment its mp4 exists on disk — even if the upload
  fails later, the folder stays publishable with upload.py anytime
- fails mid-batch? earlier videos kept, queue saved, re-run continues

### make_narration.py — voice [free]
- random narrator per video from a 15-voice pool across two engines:
  edge-tts (9 neural voices, EXACT word timings) and kokoro (6 local voices,
  length-weighted ESTIMATED timings)
- voice.txt records engine:voice so re-narrating keeps the same narrator;
  --voice engine:name forces a specific one
- edge-tts network hiccup -> automatic fallback to local kokoro/bm_george

### make_video.py — render [ffmpeg, local]
- 1080x1920 @ 30fps: theme-dependent bg + border set (see themes.py)
- title card (~3s) -> passage pages where each word sweeps dim-to-ink
  exactly as spoken (ASS karaoke \kf driven by words.json)
- pages break at paragraph gaps, padded to equal height so text never jumps
- end card = book + author. audio bed = quiet filtered brown noise
- duration = last spoken word + 2.5s; warns under 30s / over 60s

### themes.py — visual themes [shared by video + thumbnail]
- THEMES registry: "dark" (near-black bg, white text, white border,
  vignette) and "paper" (white bg, black text, two black rules - thin
  outer + bold inner)
- pipeline.py picks one at RANDOM per new short and writes it to
  theme.txt; make_video.py / make_thumb.py read it back (unknown names
  fall back to dark; --theme overrides for testing)
- the LLM's queue theme_color is legacy - no longer used for rendering
- add a theme by adding a dict entry; nothing else changes

### upload.py — publish [YouTube Data API v3]
- OAuth desktop flow, token cached in token.json, self-heals when expired
- refuses to re-upload anything already logged in shorts/uploaded.json
- title/description/hashtags assembled from the folder's txt files
- quota math: videos.insert costs 1600 units; default 10k/day = ~6 uploads

## cost model ($0)

| resource | why it's free |
|---|---|
| books | gutenberg.org, public domain |
| passages | 1 flash-lite call = up to 50 passages; normal days cost 0 calls |
| voice | edge-tts free api; kokoro runs locally |
| render | ffmpeg on your cpu |
| upload | youtube api free tier |

## data files

| file | written by | meaning |
|---|---|---|
| books/*.txt | you | books waiting to be consumed |
| shorts/queue.json | pick_passage, add_manual, pipeline | unused passages |
| shorts/00N/* | pipeline | one finished short (script, subs, mp4, ...) |
| shorts/uploaded.json | upload | folder -> youtube id (created on first upload) |
| .env | you | GOOGLE_API_KEY=... |
| client_secret.json | you, once | youtube oauth app |
| token.json | upload | saved youtube login |
| fonts/, prompts.py | tuned by you | look & taste |

## scripts/oneoff/

fix_titles.py, backfill_tags.py, rewrite_queue.py, theme_queue.py —
one-time migrations that repaired old queue entries. Kept for reference;
safe to ignore.

## failure behavior (by design)

- LLM fails        -> book kept, partial passages kept, re-run continues
- build fails      -> earlier videos kept, queue saved, re-run continues
- upload fails     -> other uploads continue; failed folders stay publishable
- token expires    -> next run opens a fresh browser login automatically
- every failure prints `!!` + what failed + how to fix it
