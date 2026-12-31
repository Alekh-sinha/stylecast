"""The edit plan: validation, timing and the storyboard.

A plan is a list of scenes. Scene length follows the narration, so speech always fits.
The source range is sped up (or its last frame held) to fill that length.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import align
import media
import voice

FPS = 30
LEAD = 0.25  # silence before a line
TAIL = 0.45  # silence after a line
MAX_SPEED = 40.0


def project_dir(video: str) -> Path:
    p = Path(video).resolve()
    out = p.parent / f"{p.stem}_edit"
    out.mkdir(exist_ok=True)
    return out


def load_plan(video: str) -> dict:
    path = project_dir(video) / "plan.json"
    if not path.exists():
        raise ValueError("No plan yet. Call save_plan first.")
    return json.loads(path.read_text())


def _fill(sentence: str, width: int) -> list[str]:
    lines, line = [], ""
    for word in sentence.split():
        if line and len(line) + len(word) + 1 > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def write_srt(plan: dict, path: Path) -> None:
    """Captions as a subtitle file beside the video, so they can be switched on instead of covering it."""
    def stamp(t: float) -> str:
        ms = round(t * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    lines = [(s["start"] + c["start"], s["start"] + c["end"], c["text"]) for s in plan["scenes"] for c in s["captions"]]
    path.write_text("".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n\n" for i, (a, b, text) in enumerate(lines, 1)),
                    encoding="utf-8")


def captions_for(text: str, heard: list[dict], start: float, seconds: float) -> list[dict]:
    """Split a line into short captions, each appearing when its first word is spoken."""
    chunks: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        # Fewest lines that fit, then the narrowest width that still gives that many: no orphan words.
        count = len(_fill(sentence, 52))
        width = next(w for w in range(1, 53) if len(_fill(sentence, w)) <= count and
                     all(len(line) <= w or " " not in line for line in _fill(sentence, w)))
        chunks += _fill(sentence, width)
    local = [{**h, "start": start + h["start"]} for h in heard]
    times = align.word_starts(text, local, start, start + seconds)
    starts, index = [], 0
    for chunk in chunks:
        starts.append(start if not index else times[index])
        index += len(chunk.split())
    ends = starts[1:] + [start + seconds]
    return [{"text": c, "start": round(a, 2), "end": round(b, 2)} for c, a, b in zip(chunks, starts, ends)]


def _box(value, name: str, width: int, height: int) -> list[int] | None:
    if value is None:
        return None
    if len(value) != 4:
        raise ValueError(f"{name} must be [x, y, width, height] in source pixels")
    x, y, w, h = (int(v) for v in value)
    if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > width or y + h > height:
        raise ValueError(f"{name} {value} is outside the {width}x{height} source")
    return [x, y, w, h]


def fit_zoom(box: list[int], width: int, height: int) -> list[int]:
    """Grow a zoom box to the source aspect ratio so nothing is stretched."""
    x, y, w, h = box
    scale = min(max(w / width, h / height), 1.0)
    nw, nh = int(width * scale) // 2 * 2, int(height * scale) // 2 * 2
    nx = min(max(x + w // 2 - nw // 2, 0), width - nw)
    ny = min(max(y + h // 2 - nh // 2, 0), height - nh)
    return [nx, ny, nw, nh]


def _source(scene: dict, video: str, info: dict, known: dict) -> tuple[str, dict]:
    """The recording a clip comes from: the main one, or another named by the scene."""
    main = Path(video).resolve()
    other = scene.get("video")
    if not other:
        return str(main), info
    path = str((main.parent / other).resolve())  # relative names sit beside the main recording
    if path not in known:
        known[path] = media.probe(path)
    return path, known[path]


def build(video: str, info: dict, scenes: list[dict], voice_name: str, voice_speed: float,
          burn_captions: bool = False, pronounce: dict[str, str] | None = None) -> dict:
    """Validate scenes, synthesise narration and lay everything on the output timeline."""
    if voice_name not in voice.voices():
        raise ValueError(f"voice must be one of {voice.voices()}")
    if not scenes:
        raise ValueError("The plan has no scenes")
    out_dir = project_dir(video)
    timeline, t, warnings, known = [], 0.0, [], {}

    for number, scene in enumerate(scenes, 1):
        sid = f"s{number:02d}"
        kind = scene.get("kind", "clip")
        text = (scene.get("narration") or "").strip()
        wav, spoken = (None, 0.0)
        if text:
            wav, spoken = voice.speak(text, voice_name, voice_speed, out_dir / "voice", pronounce)
        seconds = max(spoken + LEAD + TAIL if text else 0.0, float(scene.get("min_seconds", 2.0)))
        frames = math.ceil(seconds * FPS)
        seconds = frames / FPS
        item = {
            "id": sid, "kind": kind, "narration": text, "label": scene.get("label", ""),
            "start": round(t, 3), "seconds": round(seconds, 3), "frames": frames,
            "wav": str(wav) if wav else None,
            "captions": captions_for(text, voice.words(wav), LEAD, spoken) if text else [],
        }
        if kind == "card":
            if not scene.get("title"):
                raise ValueError(f"{sid}: a card needs a title")
            item.update(title=scene["title"], bullets=scene.get("bullets", []))
        elif kind == "clip":
            source, about = _source(scene, video, info, known)
            width, height = about["width"], about["height"]
            a, b = float(scene["source_start"]), float(scene["source_end"])
            if not 0 <= a <= b <= about["duration"] + 0.05:
                raise ValueError(f"{sid}: source range {a}-{b} is outside 0-{about['duration']}")
            span = b - a
            speed = max(span / seconds, 1.0) if span / seconds > 1 else max(span / seconds, 0.75)
            if speed > MAX_SPEED:
                warnings.append(f"{sid}: {span:.0f}s of source in {seconds:.1f}s is faster than {MAX_SPEED:.0f}x; "
                                "use a shorter range or split the scene")
            zoom = _box(scene.get("zoom"), f"{sid}.zoom", width, height)
            item.update(
                video=source, width=width, height=height,
                source_start=a, source_end=b, speed=round(speed, 2),
                zoom=fit_zoom(zoom, width, height) if zoom else None,
                highlight=_box(scene.get("highlight"), f"{sid}.highlight", width, height),
            )
        else:
            raise ValueError(f"{sid}: kind must be 'clip' or 'card'")
        timeline.append(item)
        t += seconds

    plan = {
        "video": str(Path(video).resolve()), "width": info["width"], "height": info["height"],
        "voice": voice_name, "voice_speed": voice_speed, "burn_captions": burn_captions,
        "pronounce": pronounce or {},
        "seconds": round(t, 2), "scenes": timeline, "input_scenes": scenes, "warnings": warnings,
    }
    (out_dir / "plan.json").write_text(json.dumps(plan, indent=2))
    (out_dir / "storyboard.md").write_text(storyboard(plan))
    return plan


def storyboard(plan: dict) -> str:
    rows = ["# Storyboard", "", f"Length: {plan['seconds']:.0f} seconds. Voice: {plan['voice']}.", "",
            "| # | At | Length | Source | Speed | Label | Narration |", "|---|---|---|---|---|---|---|"]
    for s in plan["scenes"]:
        source = "title card"
        if s["kind"] == "clip":
            source = f"{s['source_start']:.0f}-{s['source_end']:.0f}s"
            if s["video"] != plan["video"]:
                source += f" of {Path(s['video']).name}"
        speed = "" if s["kind"] == "card" else f"{s['speed']:g}x"
        rows.append(f"| {s['id']} | {s['start']:.0f}s | {s['seconds']:.1f}s | {source} | {speed} | "
                    f"{s['label']} | {s['narration']} |")
    return "\n".join(rows) + "\n"
