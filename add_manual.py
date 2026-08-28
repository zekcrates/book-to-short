r"""Add a manual passage to the front of the queue.

usage:
  python add_manual.py --file mypassage.txt --book "MEDITATIONS" --author "Marcus Aurelius, AD 180"
  python add_manual.py --title "..." --passage "..."
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
QUEUE = ROOT / "shorts" / "queue.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="txt file: line 1 = title, rest = passage")
    ap.add_argument("--title")
    ap.add_argument("--passage")
    ap.add_argument("--book", default="", help="end card book line")
    ap.add_argument("--author", default="", help="end card author line")
    ap.add_argument("--hook", help="spoken opening line (default: derived from title)")
    args = ap.parse_args()

    if args.file:
        lines = [l.strip() for l in
                 Path(args.file).read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(lines) < 2:
            sys.exit("file needs a title line plus passage text")
        title, passage = lines[0], " ".join(lines[1:])
    elif args.title and args.passage:
        title = args.title
        passage = " ".join(args.passage.split())
    else:
        ap.error("need --file, or both --title and --passage")

    hook = args.hook or (title[0].lower() + title[1:].rstrip(".") + ".")
    wc = len(passage.split())
    if wc < 55:
        print(f"warning: passage is only {wc} words (~{wc * 0.38:.0f}s) - video will be under 30s")

    entry = {"title": title, "hook": hook, "passage": passage,
             "endcard_book": args.book or "A CLASSIC PASSAGE",
             "endcard_author": args.author or "Public Domain"}
    queue = []
    if QUEUE.exists():
        queue = json.loads(QUEUE.read_text(encoding="utf-8"))
    queue.insert(0, entry)
    QUEUE.write_text(json.dumps(queue, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"queued (position 1 of {len(queue)}): {title}")


if __name__ == "__main__":
    main()
