"""Copying motion from a reference: read it as comic pages, write each shot as code, compare frame by frame."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

import explain
import library
import media
import voice
from plan import FPS, LEAD, TAIL, captions_for, project_dir

PER_PAGE = 30


def _words_of(video: str) -> tuple[list[dict], str]:
    """Every spoken word with its time in the video: from the plan if we made it, else by listening."""
    folder = Path(video).resolve().parent
    plan_file = folder / "plan.json"
    if Path(video).name == "final.mp4" and plan_file.exists():
        return _plan_words(json.loads(plan_file.read_text())), "the voice model"
    return voice.transcribe(video), "speech recognition (times are approximate)"


def _plan_words(plan: dict) -> list[dict]:
    return [{**w, "start": s["start"] + LEAD + w["start"], "end": s["start"] + LEAD + w["end"]}
            for s in plan["scenes"] if s.get("wav") for w in voice.words(Path(s["wav"]))]


def _between(words: list[dict], a: float, b: float) -> str:
    return " ".join(w["word"] for w in words if a <= w["start"] < b) or (
        "" if any(w["start"] < b and w["end"] > a for w in words) else "(pause)")


def story_page(plan: dict, page: int) -> tuple[str, bytes]:
    """The storyboard as a comic before rendering: one frame per beat, with the words said during it."""
    words, beats = _plan_words(plan), []
    for s in plan["scenes"]:
        marks = sorted({0.0, *(s["page"].get("times") or []), s["seconds"]})
        marks = [m for i, m in enumerate(marks) if i == len(marks) - 1 or marks[i + 1] - m >= 0.6]
        for a, b in zip(marks, marks[1:]):
            parts = max(1, math.ceil((b - a) / 5))  # a long beat is read in pieces
            for k in range(parts):
                lo, hi = a + (b - a) * k / parts, a + (b - a) * (k + 1) / parts
                beats.append((s, s["start"] + lo, s["start"] + hi))
    per = 12
    pages = math.ceil(len(beats) / per)
    if not 1 <= page <= pages:
        raise ValueError(f"page must be 1..{pages}")
    chosen = beats[(page - 1) * per: page * per]
    images = _ours(plan, [b - 0.1 for _, _, b in chosen])
    note = (f"Page {page} of {pages}. Each frame is how the screen looks at the END of a beat; under it is what "
            "the voice says during that beat. Read in order: does the picture show what is being said, is there "
            "one thing to read, and does each frame grow out of the one before?")
    return note, media.sheet(images, [f"{s['id']} {a:.1f}-{b:.1f}s" for s, a, b in chosen], 4, 420,
                             [_between(words, a, b) for _, a, b in chosen])


def comic_page(video: str, start: float, end: float | None, fps: float, page: int,
               with_words: bool = False) -> tuple[str, bytes]:
    duration = media.probe_duration(video)
    end = duration if end is None else min(end, duration)
    total = int(round((end - start) * fps))
    if total < 1:
        raise ValueError(f"Nothing between {start}s and {end}s (the video is {duration:.1f}s)")
    pages = math.ceil(total / PER_PAGE)
    if not 1 <= page <= pages:
        raise ValueError(f"page must be 1..{pages}")
    first = (page - 1) * PER_PAGE
    times = [start + i / fps for i in range(first, min(first + PER_PAGE, total))]
    note = (f"Page {page} of {pages}: {times[0]:.2f}s to {times[-1]:.2f}s at {fps:g} frames a second. "
            f"Read left to right, top to bottom.")
    spoken = None
    if with_words:
        words, source = _words_of(video)
        spoken = [_between(words, t, t + 1 / fps) for t in times]
        note += f" Under each frame: the words spoken from that moment to the next, from {source}."
    return note, media.sheet(media.grab(video, times), [f"{t:.2f}s" for t in times], 5, 300, spoken)


def motion_moments(video: str, start: float, end: float | None, length: float = 3.0, most: int = 12) -> list[dict]:
    """The stretches where the picture changes most, so only those need a fast comic page."""
    end = media.probe_duration(video) if end is None else end
    w, h, fps = 160, 90, 10
    raw = subprocess.run(
        [media.FFMPEG, "-hide_banner", "-nostdin", "-ss", str(start), "-t", str(end - start), "-i", video,
         "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8)
    frames = frames[: len(frames) // (w * h) * w * h].reshape(-1, h, w).astype(np.int16)
    change = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    size = min(int(length * fps), len(change))
    score = np.convolve(change, np.ones(size) / size, mode="valid")
    found = []
    while len(found) < most and score.size and score.max() > 1.0:
        i = int(score.argmax())
        found.append({"start": round(start + i / fps, 1), "end": round(start + (i + size) / fps, 1),
                      "movement": round(float(score[i]), 1)})
        score[max(0, i - size + 1): i + size] = 0
    return sorted(found, key=lambda m: m["start"])


def save_shot(video: str, number: int, seconds: float, code: str, narration: str,
              voice_name: str, voice_speed: float, music: bool, burn_captions: bool = False,
              pronounce: dict[str, str] | None = None) -> dict:
    """Store one hand-written shot and rebuild the plan from all of them."""
    if not 1 <= number <= 200 or not 0.3 <= seconds <= 30:
        raise ValueError("number is 1..200 and seconds 0.3..30")
    library.check_code(code)
    out_dir = project_dir(video)
    store = out_dir / "shots.json"
    plan_file = out_dir / "plan.json"
    if plan_file.exists() and json.loads(plan_file.read_text()).get("type") != "explainer":
        raise ValueError("This name already holds a screen-recording plan; use a new video name")
    shots = json.loads(store.read_text()) if store.exists() else {}
    if number > 1 and str(number - 1) not in shots:
        raise ValueError(f"Save shot {number - 1} first")
    shots[str(number)] = {"seconds": seconds, "code": code, "narration": narration.strip(),
                         "pronounce": pronounce or {}}

    timeline, t, warnings = [], 0.0, []
    for n in sorted(shots, key=int):
        shot, sid = shots[n], f"s{int(n):02d}"
        text, wav, spoken = shot["narration"], None, 0.0
        if text:
            wav, spoken = voice.speak(text, voice_name, voice_speed, out_dir / "voice", shot.get("pronounce"))
        length = shot["seconds"]
        if text and spoken + LEAD + TAIL > length:
            length = spoken + LEAD + TAIL
            warnings.append(f"{sid}: narration needs {length:.1f}s, longer than the {shot['seconds']}s asked for")
        frames = max(1, round(length * FPS))
        length = frames / FPS
        captions = captions_for(text, voice.words(wav), LEAD, spoken) if wav else []
        timeline.append({
            "id": sid, "kind": "explainer", "visual": "custom", "label": sid, "narration": text,
            "wav": str(wav) if wav else None, "start": round(t, 3), "seconds": round(length, 3),
            "frames": frames, "captions": captions,
            "page": {"code": shot["code"], "seconds": round(length, 3), "captions": captions if burn_captions else []},
        })
        t += length
    plan = {"type": "explainer", "video": str(Path(video).resolve()), "width": int(explain.WIDTH * explain.SCALE),
            "height": int(explain.HEIGHT * explain.SCALE), "voice": voice_name, "voice_speed": voice_speed,
            "music": music, "burn_captions": burn_captions, "seconds": round(t, 2), "scenes": timeline, "input_scenes": [], "warnings": warnings}

    # Draw the new shot at a few moments before keeping it, so a broken one is reported now.
    mine = next(s for s in timeline if s["id"] == f"s{number:02d}")
    explain._browser(_frames, [(mine, mine["seconds"] * f) for f in (0, 0.25, 0.5, 0.75, 0.99)], out_dir)
    store.write_text(json.dumps(shots, indent=1))
    plan_file.write_text(json.dumps(plan, indent=1))
    return {"shot": mine["id"], "starts_at": mine["start"], "seconds": mine["seconds"],
            "total_seconds": plan["seconds"], "warnings": warnings}


async def _frames(browser, wanted: list[tuple[dict, float]], out_dir: Path) -> list[Image.Image]:
    pages, shots = {}, []
    for item, t in wanted:
        if item["id"] not in pages:
            if item.get("before"):  # its transition starts from the previous shot's last frame
                page = (await explain._open(browser, item["before"], out_dir))[0]
                await page.evaluate("t => window.seek(t)", item["before"]["seconds"] - 1 / FPS)
                await page.evaluate("document.getElementById('cap').style.display = 'none'")
                last = out_dir / "work" / f"{item['before']['id']}.end.jpg"
                await page.screenshot(path=str(last), type="jpeg", quality=92)
                await page.close()
                item["page"]["prev"] = last.as_uri()
            pages[item["id"]] = (await explain._open(browser, item, out_dir))[0]
        page = pages[item["id"]]
        await page.evaluate("t => window.seek(t)", t)
        shots.append(Image.open(BytesIO(await page.screenshot(type="jpeg", quality=88))).convert("RGB"))
    return shots


def _ours(plan: dict, times: list[float]) -> list[Image.Image]:
    for before, item in zip(plan["scenes"], plan["scenes"][1:]):
        item["before"] = before
    wanted = []
    for t in times:
        item = next((s for s in plan["scenes"] if t < s["start"] + s["seconds"] - 1e-6), plan["scenes"][-1])
        wanted.append((item, min(max(t - item["start"], 0), item["seconds"] - 1 / FPS)))
    return explain._browser(_frames, wanted, project_dir(plan["video"]))


def preview(plan: dict, start: float, seconds: float, fps: float) -> tuple[str, bytes]:
    count = max(1, min(PER_PAGE, int(round(seconds * fps))))
    times = [t for t in (start + i / fps for i in range(count)) if t < plan["seconds"]]
    if not times:
        raise ValueError(f"The shots only reach {plan['seconds']}s")
    return (f"Ours, {times[0]:.2f}s to {times[-1]:.2f}s at {fps:g} frames a second",
            media.sheet(_ours(plan, times), [f"{t:.2f}s" for t in times], 5, 300))


def compare(plan: dict, reference: str, reference_start: float, start: float, seconds: float,
            fps: float) -> tuple[str, bytes]:
    columns = 6
    count = max(1, min(18, int(round(seconds * fps))))
    times = [t for t in (start + i / fps for i in range(count)) if t < plan["seconds"]]
    if not times:
        raise ValueError(f"The shots only reach {plan['seconds']}s")
    theirs, ours = media.grab(reference, [reference_start + t for t in times]), _ours(plan, times)
    images, labels = [], []
    for i in range(0, len(times), columns):
        row = times[i:i + columns]
        blank = columns - len(row)
        images += theirs[i:i + columns] + [Image.new("RGB", theirs[0].size)] * blank
        images += ours[i:i + columns] + [Image.new("RGB", ours[0].size)] * blank
        labels += [f"REF {reference_start + t:.2f}" for t in row] + [""] * blank
        labels += [f"OURS {t:.2f}" for t in row] + [""] * blank
    return ("Rows alternate: reference, then ours at the same moment", media.sheet(images, labels, columns, 300))


def try_animation(code: str, params: dict, seconds: float, times: list[float]) -> tuple[str, bytes]:
    """Draw an animation with its example content at twelve moments."""
    import tempfile

    library.check_code(code)
    with tempfile.TemporaryDirectory() as folder:
        item = {"id": "s01", "visual": "custom", "seconds": seconds,
                "page": {"code": code, "params": params, "times": times, "seconds": seconds, "captions": []}}
        early = [0.1, 0.3, 0.5, 0.8, 1.2, 1.8]
        at = [min(t, seconds) for t in early] + [1.8 + (seconds - 1.9) * k / 6 for k in range(1, 7)]
        at = [max(0, min(t, seconds - 0.05)) for t in at]
        images = explain._browser(_frames, [(item, t) for t in at], Path(folder))
    return ("Twelve moments with the example content; fix overlaps, clipping and empty screens.",
            media.sheet(images, [f"{t:.1f}s" for t in at], 4, 400))
