# book-to-short — how to run things

Public domain book -> narrated vertical video -> YouTube. $0 cost.

---

## THE ONE COMMAND

    ./venv/Scripts/python.exe pipeline.py --count 3

Pops 3 passages, builds 3 videos into shorts/NNN/. Watch them (double-click
each short.mp4), then publish:

    ./venv/Scripts/python.exe upload.py --all        # everything built so far
    ./venv/Scripts/python.exe upload.py shorts/004   # or just one

Variations:

    pipeline.py --count 5             daily max is 5
    pipeline.py --count 3 --shuffle   random order instead of first-in-line

If the queue runs dry, pipeline automatically extracts the next book from
books/ via Gemini and deletes the consumed book file.

## ADD A BOOK

1. download a plain-text .txt from gutenberg.org (public domain)
2. drop it into books/
done — consumed automatically when the queue runs dry.

Impatient? fill the queue right now:
    ./venv/Scripts/python.exe pick_passage.py books/whatever.txt

## ADD YOUR OWN PASSAGE (0 LLM calls)

    ./venv/Scripts/python.exe add_manual.py --file mypassage.txt \
        --book "MEDITATIONS" --author "Marcus Aurelius, AD 180"

File format: line 1 = title, rest = passage. Goes to the FRONT of the queue.
Or inline: --title "..." --passage "..."

## WHERE THINGS LIVE

    books/               books waiting to be eaten
    shorts/queue.json    the fuel tank — unused passages
    shorts/NNN/          one finished short: short.mp4 + thumbnail.jpg + its source files
    shorts/uploaded.json what's live on youtube (never re-uploaded)
    prompts.py           the LLM prompt — edit to change passage taste
    make_video.py        colors / fonts / layout constants at the top
    make_thumb.py        thumbnail generator (called by pipeline after render)
    scripts/oneoff/      old migration scripts, ignorable

Tweak the look: fonts/colors are constants at the top of make_video.py.
Force a narrator: make_narration.py shorts/004 --voice edge:en-GB-SoniaNeural

## ONE-TIME YOUTUBE SETUP (needed before --upload works)

1. console.cloud.google.com -> create a free project
2. enable "YouTube Data API v3"
3. OAuth consent screen -> External -> add your Google account as test user
4. Credentials -> OAuth client ID -> Desktop app -> download JSON
5. save it as client_secret.json next to the scripts

First upload opens a browser login; token saved after that.

## IF SOMETHING BREAKS

    queue empty AND books/ empty  -> drop a gutenberg .txt into books/
    LLM failed / rate limited     -> wait a minute, re-run (book not deleted);
                                     key lives in .env
    upload says 403               -> daily quota (~6/day on new channels) or
                                     API not enabled; try tomorrow
    upload login expired          -> re-run, it asks you to log in again
    a video looks wrong           -> delete that folder's narration.mp3 +
                                     words.json, then re-run make_narration.py
                                     and make_video.py on it

## FRESH MACHINE SETUP

    py -3.12 -m venv venv
    ./venv/Scripts/python.exe -m pip install -r requirements.txt
    winget install Gyan.FFmpeg
    echo GOOGLE_API_KEY=your_key > .env
plus the YouTube setup above if you want uploads.
