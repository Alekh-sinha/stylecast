"""Line up script words with the words actually heard, so captions follow the voice."""

from __future__ import annotations

import difflib
import re


def normal(word: str) -> str:
    return "".join(re.findall(r"[a-z0-9]+", word.lower()))


def word_starts(text: str, heard: list[dict], begin: float, end: float) -> list[float]:
    """A start time for every word of `text`. Words not recognised are interpolated.

    `heard` is transcriber output on the same clock as `begin` and `end`.
    """
    words = text.split()
    times: list[float | None] = [None] * len(words)
    matcher = difflib.SequenceMatcher(
        None, [normal(w) for w in words], [normal(h["word"]) for h in heard], autojunk=False)
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            times[block.a + k] = heard[block.b + k]["start"]

    # Fill the gaps in proportion to word length, between the neighbouring known times.
    i = 0
    while i < len(words):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(words) and times[j] is None:
            j += 1
        left = times[i - 1] if i else begin
        right = times[j] if j < len(words) else end
        first = i - 1 if i else i
        total = sum(len(w) for w in words[first:j]) or 1
        done = len(words[first]) if i else 0
        for k in range(i, j):
            times[k] = left + (right - left) * done / total
            done += len(words[k])
        i = j
    return times
