"""Align the script text with the word timestamps of the final voiceover.

The script is the source of truth for spelling (captions); the transcription only gives timing.
Works with plain Python (no Blender needed):  python3 blender/timing.py
"""
from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "docs" / "voiceover-elevenlabs.txt"
WORDS = ROOT / "audio" / "voiceover_final_words.json"
FPS = 24


def norm(w: str) -> str:
    w = w.lower().replace("’", "'")
    w = re.sub(r"[^\wäöüß']", "", w)
    return {"400": "vierhundert", "fers": "vers", "ferse": "verse", "schreit": "schreibt"}.get(w, w)


def script_tokens() -> list[str]:
    text = re.sub(r"\[[^\]]*\]", " ", SCRIPT.read_text())
    return [t for t in text.split() if norm(t) or t in ("–",)]


class Timing:
    def __init__(self):
        self.tokens = [t for t in script_tokens() if norm(t)]
        heard = json.loads(WORDS.read_text())
        self.duration = heard[-1]["e"] + 0.3
        a = [norm(t) for t in self.tokens]
        b = [norm(w["w"]) for w in heard]
        starts = [None] * len(a)
        ends = [None] * len(a)
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op in ("equal", "replace"):
                for k in range(i2 - i1):
                    j = j1 + min(k * (j2 - j1) // max(i2 - i1, 1), j2 - j1 - 1)
                    if j1 < j2:
                        starts[i1 + k] = heard[j]["s"]
                        ends[i1 + k] = heard[j]["e"]
        # fill gaps by interpolation
        known = [i for i, s in enumerate(starts) if s is not None]
        for i in range(len(starts)):
            if starts[i] is None:
                lo = max([k for k in known if k < i], default=None)
                hi = min([k for k in known if k > i], default=None)
                if lo is None:
                    starts[i] = ends[i] = starts[hi]
                elif hi is None:
                    starts[i] = ends[i] = ends[lo]
                else:
                    f = (i - lo) / (hi - lo)
                    starts[i] = ends[lo] + f * (starts[hi] - ends[lo])
                    ends[i] = starts[i] + 0.2
        self.starts, self.ends = starts, ends
        self.frames = int(self.duration * FPS) + 12

    # ------------------------------------------------------------------ lookups
    def find(self, phrase: str, nth: int = 1) -> int:
        """Index of the first token of the nth occurrence of `phrase` in the script."""
        p = [norm(w) for w in phrase.split()]
        a = [norm(t) for t in self.tokens]
        hits = [i for i in range(len(a) - len(p) + 1) if a[i:i + len(p)] == p]
        if len(hits) < nth:
            raise KeyError(f"phrase not found: {phrase!r} (#{nth})")
        return hits[nth - 1]

    def t(self, phrase: str, nth: int = 1, end=False) -> float:
        i = self.find(phrase, nth)
        if end:
            return self.ends[i + len(phrase.split()) - 1]
        return self.starts[i]

    def f(self, phrase_or_time, nth: int = 1, end=False, offset=0.0) -> int:
        """Frame number (1-based) of a phrase start (or a time in seconds)."""
        sec = phrase_or_time if isinstance(phrase_or_time, (int, float)) else self.t(phrase_or_time, nth, end)
        return max(1, int(round((sec + offset) * FPS)) + 1)

    def captions(self):
        """[(word_to_show, start_s, end_s)] one word at a time, like the trend."""
        out = []
        for i, tok in enumerate(self.tokens):
            word = re.sub(r"^[„“\"'(]+|[„“\"',.:;!)]+$", "", tok).replace("’", "'")
            if not word or word == "–":
                continue
            s = self.starts[i]
            nxt = self.starts[i + 1] if i + 1 < len(self.tokens) else self.ends[i] + 0.4
            e = min(nxt, self.ends[i] + 0.35)
            out.append((word, s, max(e, s + 0.12)))
        return out


if __name__ == "__main__":
    T = Timing()
    print(f"{len(T.tokens)} script words, {T.duration:.1f}s, {T.frames} frames")
    for w, s, e in T.captions()[:12]:
        print(f"{s:6.2f}-{e:6.2f} {w}")
    for ph in ("Zack Zeilenbruch", "Falsch", "Der Mond hängt", "Stille", "Am nächsten Morgen"):
        print(ph, round(T.t(ph), 2))
