"""LLM prompts for passage extraction."""
import json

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
