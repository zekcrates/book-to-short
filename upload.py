r"""Upload a finished short to YouTube.

usage:
  python upload.py shorts/001
  python upload.py --all
"""
import json
import shutil
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.errors import HttpError
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).parent
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN = ROOT / "token.json"
SECRET = ROOT / "client_secret.json"
LOG = ROOT / "shorts" / "uploaded.json"
SHORTS_PARENT = ROOT / "shorts"
QUEUE = SHORTS_PARENT / "queue.json"


def cleanup_after_upload(name):
    if QUEUE.exists():
        try:
            q = json.loads(QUEUE.read_text(encoding="utf-8"))
            remaining = [e for e in q if e.get("_built") != name]
            if len(remaining) != len(q):
                QUEUE.write_text(json.dumps(remaining, indent=1, ensure_ascii=False),
                                 encoding="utf-8")
        except (json.JSONDecodeError, OSError):
            print("warning: could not update queue.json")
    shutil.rmtree(SHORTS_PARENT / name, ignore_errors=True)


def creds():
    c = None
    if TOKEN.exists():
        try:
            c = Credentials.from_authorized_user_file(TOKEN, SCOPES)
        except Exception:
            TOKEN.unlink()
            c = None
    if c and c.valid:
        return c
    if c and c.expired and c.refresh_token:
        try:
            c.refresh(Request())
            TOKEN.write_text(c.to_json())
            return c
        except Exception:
            TOKEN.unlink()
    if not SECRET.exists():
        sys.exit("missing client_secret.json - see HOWTO.md for setup")
    flow = InstalledAppFlow.from_client_secrets_file(SECRET, SCOPES)
    c = flow.run_local_server(port=0)
    TOKEN.write_text(c.to_json())
    return c


def pending_shorts():
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    dirs = sorted(SHORTS_PARENT.glob("[0-9][0-9][0-9]"))
    return [d for d in dirs
            if (d / "short.mp4").exists() and d.name not in log]


def upload_one(short_dir, log):
    for _need in ("short.mp4", "title.txt", "endcard.txt"):
        if not (short_dir / _need).exists():
            sys.exit(f"missing {short_dir / _need}")

    if short_dir.name in log:
        sys.exit(f"{short_dir.name} already uploaded")

    title = (short_dir / "title.txt").read_text(encoding="utf-8").strip().replace("\n", " ")
    endcard = (short_dir / "endcard.txt").read_text(encoding="utf-8").splitlines()
    book, author = (endcard + ["", ""])[:2]
    tag_file = short_dir / "hashtags.txt"
    hashtags = (tag_file.read_text(encoding="utf-8").split()
                if tag_file.exists() else [])
    hashtags = [t.lstrip("#").lower() for t in hashtags if t.strip()][:6]
    tag_line = " ".join("#" + t for t in hashtags + ["shorts", "books"])
    description = (f'{title}\n\nFrom "{book}" by {author}. Public domain.\n'
                   f"{tag_line}")

    yt = build("youtube", "v3", credentials=creds())
    media = MediaFileUpload(short_dir / "short.mp4", chunksize=8 * 1024 * 1024,
                            resumable=True, mimetype="video/mp4")
    request = yt.videos().insert(
        part="snippet,status",
        body={"snippet": {"title": title[:100], "description": description,
                          "tags": ["books", "literature", "shorts"] + hashtags,
                          "categoryId": "27"},
              "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}},
        media_body=media)
    response = None
    try:
        while response is None:
            progress, response = request.next_chunk()
    except HttpError as e:
        if e.resp.status == 403:
            sys.exit("YouTube rejected upload (403) - daily quota or API not enabled")
        if e.resp.status == 401:
            TOKEN.unlink(missing_ok=True)
            sys.exit("YouTube login expired (401) - re-run to log in again")
        raise
    video_id = response["id"]
    log[short_dir.name] = video_id
    LOG.write_text(json.dumps(log, indent=1))
    thumb = short_dir / "thumbnail.jpg"
    if thumb.exists():
        try:
            yt.thumbnails().set(videoId=video_id,
                                media_body=MediaFileUpload(str(thumb))).execute()
        except HttpError as e:
            print(f"note: thumbnail not set ({e.resp.status})")
    cleanup_after_upload(short_dir.name)
    print(f"live: https://youtube.com/shorts/{video_id}")


def main():
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}

    if len(sys.argv) >= 2 and sys.argv[1] == "--all":
        dirs = pending_shorts()
        if not dirs:
            sys.exit("nothing to upload")
        print(f"{len(dirs)} video(s) ready:\n")
        for d in dirs:
            title = (d / "title.txt").read_text(encoding="utf-8").strip()
            print(f"  {d.name}: {title}")
        try:
            answer = input(f"\nupload all {len(dirs)}? [y/N] ").strip().lower()
        except EOFError:
            answer = ""
        if answer != "y":
            sys.exit("aborted")
        for d in dirs:
            print(f"\nuploading {d.name}...")
            upload_one(d, log)
        return

    if len(sys.argv) < 2:
        sys.exit("usage: python upload.py shorts/NNN\n       python upload.py --all")
    short_dir = Path(sys.argv[1])
    if not short_dir.is_dir():
        sys.exit(f"no such short folder: {short_dir}")
    upload_one(short_dir, log)


if __name__ == "__main__":
    main()
