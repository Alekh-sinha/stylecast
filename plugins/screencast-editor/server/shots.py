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


def comic_page(video: str, start: float, end: float | None, fps: float, page: int) -> tuple[str, bytes]:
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
    return note, media.sheet(media.grab(video, times), [f"{t:.2f}s" for t in times], 5, 300)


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
              voice_name: str, voice_speed: float, music: bool) -> dict:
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
    shots[str(number)] = {"seconds": seconds, "code": code, "narration": narration.strip()}

    timeline, t, warnings = [], 0.0, []
    for n in sorted(shots, key=int):
        shot, sid = shots[n], f"s{int(n):02d}"
        text, wav, spoken = shot["narration"], None, 0.0
        if text:
            wav, spoken = voice.speak(text, voice_name, voice_speed, out_dir / "voice")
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
            "page": {"code": shot["code"], "seconds": round(length, 3), "captions": captions},
        })
        t += length
    plan = {"type": "explainer", "video": str(Path(video).resolve()), "width": int(explain.WIDTH * explain.SCALE),
            "height": int(explain.HEIGHT * explain.SCALE), "voice": voice_name, "voice_speed": voice_speed,
            "music": music, "seconds": round(t, 2), "scenes": timeline, "input_scenes": [], "warnings": warnings}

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
