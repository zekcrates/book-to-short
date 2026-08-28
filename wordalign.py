r"""Align TTS word-boundary events onto the script's own tokens.

edge-tts boundaries don't map 1:1 onto whitespace-split script words
(numbers expand, hyphens split, short words merge). make_narration.py
runs the boundary stream through align_words() so words.json always
matches script.txt word-for-word. Pairing is exact while texts agree;
after the first mismatch, remaining tokens get proportional estimates.
"""
import re


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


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
    """Align TTS events to script tokens. Returns list same length as tokens."""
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
