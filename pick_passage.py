r"""Populate the passage queue for a book via Gemini.

usage:
  python pick_passage.py books/meditations.txt --batch 100
  python pick_passage.py books/meditations.txt --bio
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API_KEY = ""
_env = Path(__file__).parent / ".env"
if _env.exists():
    for line in _env.read_text().splitlines():
        if line.startswith("GOOGLE_API_KEY="):
            API_KEY = line.split("=", 1)[1].strip()
if not API_KEY:
    sys.exit("no Gemini API key: put GOOGLE_API_KEY=... in .env")

MODEL = "gemini-flash-lite-latest"
ROOT = Path(__file__).parent
SHORTS = ROOT / "shorts"
QUEUE = SHORTS / "queue.json"
REQUIRED_FIELDS = ("title", "hook", "passage", "endcard_book", "endcard_author")


# ---------------------------------------------------------------------------
# LLM prompts
# ---------------------------------------------------------------------------

PASSAGE_PICKER_BATCH = """You are a literary curator. Extract outstanding passages from a
classic public domain book for 40-second narrated YouTube Shorts.

Below are {n_chunks} text chunks. Extract EVERY passage that is gripping,
self-contained, dramatic, wise, or beautifully written. Be aggressive -
a great book can yield 50+ passages. Each must stand alone with zero context.

For dense philosophical texts: extract KEY paragraphs with complete thoughts.
Shorten if needed but keep the core meaning.

Rules:
- 20-150 words, exactly ONE paragraph, medium sentence flow
- Rewrite in simple modern English (replace archaic words, break long sentences)
- Each passage must be DIFFERENT in theme/tone

{avoid_line}

Return ONLY a valid JSON array of at most {count} objects:
[
  {{
   "title": "MUST follow: 'What {{Author Surname}} Says About {{Topic}}' or '{{Author Surname}} on {{Topic}}'",
   "hook": "one spoken opening sentence matching the title",
   "passage": "the paragraph",
   "endcard_book": "BOOK TITLE",
   "endcard_author": "Author Name, Year",
   "hashtags": ["3-6 lowercase hashtags, no # symbol"]
  }}
]

CHUNKS:
"""


PASSAGE_PICKER_BIO = """You are a literary curator. Extract outstanding passages from a
classic public domain BIOGRAPHY or ANECDOTAL book for YouTube Shorts.

Below are {n_chunks} text chunks containing anecdotes and sayings about a
historical figure. Extract EVERY short anecdote that is witty, memorable,
contains a clear lesson, or stands alone without context.

RULE: Strip ALL attribution ("he said", "Diogenes said", etc.). State the
idea directly as if telling it fresh.

Rules:
- 15-120 words, exactly ONE paragraph, no attribution
- Rewrite in simple modern English if archaic
- Each passage must be DIFFERENT in theme/tone

{avoid_line}

Return ONLY a valid JSON array of at most {count} objects:
[
  {{
   "title": "MUST follow: 'What {{Author}} Teaches About {{Topic}}' or '{{Author}} on {{Topic}}'",
   "hook": "one spoken opening sentence matching the title",
   "passage": "the anecdote, stripped of attribution",
   "endcard_book": "BOOK TITLE",
   "endcard_author": "Author Name, Year",
   "hashtags": ["3-6 lowercase hashtags, no # symbol"]
  }}
]

CHUNKS:
"""


def build_batch_prompt(chunks, count, avoid):
    avoid_line = ("Avoid passages similar to: " + json.dumps(avoid)) if avoid else ""
    return PASSAGE_PICKER_BATCH.format(n_chunks=len(chunks), count=count,
                                       avoid_line=avoid_line) \
        + "\n---\n".join(chunks)


def build_batch_prompt_bio(chunks, count, avoid):
    avoid_line = ("Avoid passages similar to: " + json.dumps(avoid)) if avoid else ""
    return PASSAGE_PICKER_BIO.format(n_chunks=len(chunks), count=count,
                                    avoid_line=avoid_line) \
        + "\n---\n".join(chunks)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_queue():
    if not QUEUE.exists():
        return []
    try:
        return json.loads(QUEUE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        sys.exit("shorts/queue.json is corrupted - delete it or fix it")


def clean_book(text):
    words = text.split()
    return " ".join(words[len(words) // 10: 9 * len(words) // 10])


def all_chunks(text, size=1400):
    words = text.split()
    if len(words) <= size:
        return [" ".join(words)]
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


def ask_gemini(prompt):
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9,
                             "responseMimeType": "application/json"}
    }).encode()
    last_err = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                data=body,
                headers={"Content-Type": "application/json",
                         "x-goog-api-key": API_KEY})
            with urllib.request.urlopen(req, timeout=120) as r:
                out = json.load(r)
            return json.loads(out["candidates"][0]["content"]["parts"][0]["text"])
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code == 429:
                print("    rate limited - waiting...")
                time.sleep(30 * (attempt + 1))
                continue
            if e.code in (500, 503):
                time.sleep(5 * (attempt + 1))
                continue
            if e.code == 400:
                sys.exit("Gemini rejected the request (400) - book text may be malformed")
            if e.code == 403:
                sys.exit("Gemini says API key is invalid (403) - check GOOGLE_API_KEY in .env")
            raise
        except (KeyError, IndexError, json.JSONDecodeError):
            if attempt >= 2:
                sys.exit("Gemini returned malformed JSON 3 times - skipping batch")
            time.sleep(3)
    sys.exit(f"Gemini API failed after retries (last: {getattr(last_err, 'code', '?')})")


def valid(entry):
    return all(isinstance(entry.get(f), str) and entry[f].strip()
               for f in REQUIRED_FIELDS)


def main():
    ap = argparse.ArgumentParser(description="Populate the passage queue")
    ap.add_argument("book", help="path to the book .txt file")
    ap.add_argument("--batch", type=int, default=160,
                    help="how many passages to pick (default 160)")
    ap.add_argument("--bio", action="store_true",
                    help="use bio/anecdote prompt (strips attribution)")
    args = ap.parse_args()

    book_path = Path(args.book)
    if not book_path.exists():
        sys.exit(f"book not found: {args.book}")
    text = clean_book(book_path.read_text(encoding="utf-8", errors="ignore"))
    if len(text.split()) < 200:
        sys.exit(f"{book_path.name} is too short ({len(text.split())} words)")

    queue = load_queue()
    existing = {item["passage"][:20] for item in queue}

    chunks = all_chunks(text, size=1400)
    print(f"book split into {len(chunks)} chunks")

    target = args.batch
    PER_CALL = 80
    CHUNKS_PER_CALL = 30
    remaining = target
    added = skipped = 0
    for ci in range(0, len(chunks), CHUNKS_PER_CALL):
        if remaining <= 0:
            break
        batch_chunks = chunks[ci:ci + CHUNKS_PER_CALL]
        n = min(PER_CALL, remaining)
        remaining -= n
        covered = min(ci + CHUNKS_PER_CALL, len(chunks))
        print(f"asking Gemini for up to {n} passages (chunks {ci + 1}-{covered})...")
        prompt_fn = build_batch_prompt_bio if args.bio else build_batch_prompt
        results = ask_gemini(prompt_fn(batch_chunks, n, list(existing)))
        if not isinstance(results, list):
            print("Gemini did not return a list - skipping")
            continue
        for r in results:
            if not isinstance(r, dict) or not valid(r):
                skipped += 1
                continue
            wc = len(r["passage"].split())
            if wc > 200 or wc < 15:
                skipped += 1
                continue
            if r["passage"][:20] in existing:
                continue
            existing.add(r["passage"][:20])
            queue.append(r)
            added += 1
        remaining = target - added
        QUEUE.parent.mkdir(exist_ok=True)
        QUEUE.write_text(json.dumps(queue, indent=1, ensure_ascii=False),
                         encoding="utf-8")
    if skipped:
        print(f"(skipped {skipped} malformed/out-of-range entries)")
    print(f"added {added} passages ({len(queue)} total)")


if __name__ == "__main__":
    main()
