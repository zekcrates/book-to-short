r"""Build shorts from the passage queue.

usage:
  python pipeline.py --count 3
  python pipeline.py --count 5 --fifo
  python pipeline.py --manual --file mypassage.txt --book "MEDITATIONS"
"""
import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
PY = sys.executable
SHORTS = ROOT / "shorts"
QUEUE = SHORTS / "queue.json"
BOOKS = ROOT / "books"
MAX_PER_RUN = 5


def step(msg):
    print(f"\n### {msg}")


def info(msg):
    print(f"    {msg}")


def fail(msg):
    print(f"\n!!  {msg}")
    sys.exit(1)


def run(cmd, what):
    print(f"    > {Path(cmd[1]).name} {cmd[2] if len(cmd) > 2 else ''}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        out = (result.stderr or "") + "\n" + (result.stdout or "")
        tail = [l for l in out.splitlines() if l.strip()][-8:]
        fail(f"{what} FAILED:\n    " + "\n    ".join(tail))
    return result.stdout


def load_queue():
    if not QUEUE.exists():
        return []
    try:
        return json.loads(QUEUE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        fail("shorts/queue.json is corrupted - delete it and re-run pick_passage.py")


def save_queue(queue):
    QUEUE.write_text(json.dumps(queue, indent=1, ensure_ascii=False),
                     encoding="utf-8")


def add_manual(args):
    """Add a manually-found passage to the front of the queue."""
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
        sys.exit("need --file, or both --title and --passage")

    hook = args.hook or (title[0].lower() + title[1:].rstrip(".") + ".")
    wc = len(passage.split())
    if wc < 55:
        print(f"warning: passage is only {wc} words (~{wc * 0.38:.0f}s) - video will be under 30s")

    entry = {"title": title, "hook": hook, "passage": passage,
             "endcard_book": args.book or "A CLASSIC PASSAGE",
             "endcard_author": args.author or "Public Domain"}
    queue = load_queue()
    queue.insert(0, entry)
    save_queue(queue)
    print(f"queued (position 1 of {len(queue)}): {title}")


def refill_queue():
    books = sorted(BOOKS.glob("*.txt"))
    if not books:
        fail("queue is empty AND books/ has no .txt files")
    book = books[0]
    step(f"queue empty -> extracting from '{book.name}'")
    info("calling Gemini (free tier) - this takes a minute...")
    result = run([PY, ROOT / "pick_passage.py", str(book), "--batch", "160"],
                 "passage extraction")
    for line in result.splitlines():
        if line.strip():
            info(line)
    book.unlink()
    info(f"book consumed: {book.name}")
    queue = load_queue()
    if not queue:
        fail("LLM returned no usable passages")
    return queue


def build_short(entry):
    uploaded_log = json.loads((SHORTS / "uploaded.json").read_text(encoding="utf-8")) if (SHORTS / "uploaded.json").exists() else {}
    used = {int(p.name) for p in SHORTS.iterdir() if p.name.isdigit()} | {int(k) for k in uploaded_log if k.isdigit()}
    nxt = max(used, default=0) + 1
    out_dir = SHORTS / f"{nxt:03d}"
    out_dir.mkdir(parents=True, exist_ok=True)

    t = entry["title"].strip()
    hook = (t[0].lower() + t[1:].rstrip(".")) + "."
    script = hook + "\n\n" + " ".join(entry["passage"].split()) + "\n"
    (out_dir / "script.txt").write_text(script, encoding="utf-8")
    (out_dir / "title.txt").write_text(entry["title"].strip(), encoding="utf-8")
    (out_dir / "endcard.txt").write_text(
        f"{entry['endcard_book'].strip()}\n{entry['endcard_author'].strip()}",
        encoding="utf-8")
    tags = entry.get("hashtags") or []
    (out_dir / "hashtags.txt").write_text(" ".join(t for t in tags if t), encoding="utf-8")
    theme = random.choice(list({"dark", "paper", "ink", "sepia"}))
    (out_dir / "theme.txt").write_text(theme, encoding="utf-8")
    info(f"theme: {theme}")
    entry["_built"] = out_dir.name
    return out_dir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=3, help="how many shorts to make (max 5)")
    ap.add_argument("--shuffle", action="store_true", default=True,
                    help="pick randomly from queue (default: on)")
    ap.add_argument("--fifo", action="store_true", help="pick in order instead of random")
    ap.add_argument("--manual", action="store_true",
                    help="add a manual passage to the queue instead of building")
    ap.add_argument("--file", help="[--manual] txt file: line 1 = title, rest = passage")
    ap.add_argument("--title", help="[--manual] passage title")
    ap.add_argument("--passage", help="[--manual] passage text")
    ap.add_argument("--book", default="", help="[--manual] end card book line")
    ap.add_argument("--author", default="", help="[--manual] end card author line")
    ap.add_argument("--hook", help="[--manual] spoken opening line")
    args = ap.parse_args()

    if args.manual:
        add_manual(args)
        return

    count = min(args.count, MAX_PER_RUN)

    step(f"fetching {count} passage(s) from queue")
    queue = load_queue()
    buildable = [e for e in queue
                 if not (e.get("_built") and (SHORTS / e["_built"]).exists())]
    if len(buildable) < count:
        info(f"queue has {len(buildable)} unbuilt, need {count}")
        queue = refill_queue()
        buildable = [e for e in queue
                     if not (e.get("_built") and (SHORTS / e["_built"]).exists())]
    info(f"queue: {len(buildable)} passages available")

    if args.fifo:
        picked = buildable[:count]
    else:
        picked = random.sample(buildable, min(count, len(buildable)))

    step(f"creating {len(picked)} video(s)")
    built = []
    for i, entry in enumerate(picked, 1):
        info(f"[{i}/{len(picked)}] {entry['title']}")
        try:
            out_dir = build_short(entry)
            run([PY, ROOT / "make_narration.py", str(out_dir)], "narration")
            run([PY, ROOT / "make_video.py", str(out_dir)], "video render")
            built.append(out_dir)
        except SystemExit:
            save_queue(queue)
            fail(f"build failed for '{entry['title']}' - queue saved, re-run to continue")

    step(f"built {len(built)} video(s) - review then publish with: python upload.py --all")
    for out_dir in built:
        title = (out_dir / "title.txt").read_text(encoding="utf-8").strip()
        info(f"{out_dir.name}: {title}")

    step("cleaning up")
    save_queue(queue)
    unbuilt = len([e for e in queue
                   if not (e.get("_built") and (SHORTS / e["_built"]).exists())])
    info(f"queue: {len(queue)} total ({unbuilt} unbuilt, {len(queue) - unbuilt} awaiting upload)")
    print("\ndone.\n")


if __name__ == "__main__":
    main()
