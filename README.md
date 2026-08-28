# book-to-short

Turn public domain books into YouTube Shorts.

Drop a `.txt` book into `books/`, run the pipeline, get a vertical video with karaoke-style word-by-word subtitles, narrated audio, and a matching thumbnail. Upload to YouTube Shorts when ready.

## Quick start

```bash
# 1. Set up
pip install -r requirements.txt
# Put your Gemini API key in .env:  GOOGLE_API_KEY=...
# Put YouTube OAuth client_secret.json in root (one-time setup)

# 2. Drop a book
cp /path/to/book.txt books/

# 3. Build shorts
python pipeline.py --count 3

# 4. Review & upload
python upload.py --all
```

## Files

| File | What it does |
|---|---|
| `pipeline.py` | Main entry point. Pops from queue, builds videos, manages everything. |
| `passage.py` | Calls Gemini to extract passages from a book into `shorts/queue.json`. |
| `narrate.py` | Generates narration audio + word timestamps (edge-tts or Kokoro). |
| `render.py` | Renders 1080x1920 video with ffmpeg + generates thumbnail. |
| `upload.py` | Uploads finished shorts to YouTube. |

## Commands

```bash
# Build 3 shorts (random from queue)
python pipeline.py --count 3

# Build in queue order instead of random
python pipeline.py --count 5 --fifo

# Add a passage manually (no LLM)
python pipeline.py --manual --file mypassage.txt --book "MEDITATIONS" --author "Marcus Aurelius"
python pipeline.py --manual --title "On Discipline" --passage "..."

# Extract passages from a new book
python passage.py books/diogenes.txt --batch 160

# Extract bio-style passages (strips attribution)
python passage.py books/diogenes.txt --bio

# Upload one short
python upload.py shorts/001

# Upload all pending
python upload.py --all
```

## Requirements

- Python 3.10+
- ffmpeg (in PATH or default Windows install path)
- `pip install -r requirements.txt`

## Themes

4 built-in themes: `dark`, `paper`, `ink`, `sepia`. Each short gets a random theme. Override with `--theme` on render.py.
