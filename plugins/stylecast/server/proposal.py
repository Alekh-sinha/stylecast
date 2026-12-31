"""The plan a person approves before a video is built: what is said, what is seen, and a few still sketches."""

from __future__ import annotations

import json
from pathlib import Path

import explain
import library
import measure
import media
from plan import project_dir

WORDS_PER_SECOND = 2.6  # the default voice, pauses included


def propose(video: str, format: str, style: str, rows: list[dict], sketches: list[dict]) -> tuple[dict, bytes]:
    if format not in measure.LIMITS:
        raise ValueError(f"format must be one of {list(measure.LIMITS)}; ask the user which they want")
    if not rows:
        raise ValueError("rows is empty: give one row per spoken sentence")
    if not 2 <= len(sketches) <= 6:
        raise ValueError("give 2 to 6 sketches of the key moments")
    for row in rows:
        if not str(row.get("say", "")).strip() or not str(row.get("see", "")).strip():
            raise ValueError("every row needs 'say' (spoken sentence) and 'see' (what happens on screen)")
    out_dir = project_dir(video)
    (out_dir / "format.json").write_text(json.dumps({"format": format}))
    most = 4 if format == "visual_story" else 8
    cell = lambda s: " ".join(str(s or "").split()).replace("|", "/")
    table, warnings, t = ["| Time | You hear | You see | Text on screen |", "|---|---|---|---|"], [], 0.0
    for n, row in enumerate(rows, 1):
        length = len(row["say"].split()) / WORDS_PER_SECOND
        table.append(f"| {t:.0f}-{t + length:.0f} s | {cell(row['say'])} | {cell(row['see'])} | {cell(row.get('text')) or '-'} |")
        if len(str(row.get("text") or "").split()) > most:
            warnings.append(f"row {n}: more than {most} words on screen; keep only the point to stress")
        t += length

    items = []
    for n, sketch in enumerate(sketches, 1):
        library.check_code(sketch["code"])
        items.append({"id": f"sketch{n}", "visual": "custom", "seconds": 2.0,
                      "page": {"code": sketch["code"], "params": {}, "times": [], "seconds": 2.0, "captions": []}})
    found: list = []
    images = explain._browser(explain._stills, items, out_dir, found)
    limit = measure.limits(video)
    for n, (words, small, filled) in enumerate(found, 1):
        if words > limit["words"]:
            warnings.append(f"sketch {n}: {words} words on screen (limit {limit['words']}); would the viewer be reading instead of watching?")
        if small >= 4:
            warnings.append(f"sketch {n}: {small} words too small to read")
        if filled < measure.SPARSE:
            warnings.append(f"sketch {n}: only {filled:.0%} of the frame has anything on it; is that space intended, or is the subject too small to follow?")
    picture = media.sheet(images, [cell(s.get("title")) or f"sketch {n}" for n, s in enumerate(sketches, 1)], 2, 640)
    (out_dir / "sketches.jpg").write_bytes(picture)
    proposal = out_dir / "proposal.md"
    proposal.write_text("\n".join(["# Video plan", "", f"Format: {format.replace('_', ' ')}", "", f"Style: {style}", f"About {t:.0f} seconds (estimate).", "",
                                   *table, "", "![sketches](sketches.jpg)", ""]))
    return ({"proposal": str(proposal), "sketches": str(Path(out_dir / 'sketches.jpg')), "estimated_seconds": round(t),
             "warnings": warnings,
             "next": "Look at each warning: fix it, or keep it on purpose and say why. Could a stranger follow the sketches "
                     "with the words hidden? If not, rethink and propose again. Then show the user the whole table and both file paths, then STOP and wait for approval."}, picture)
