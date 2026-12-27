"""Automatic review of a rendered video."""

from __future__ import annotations

import difflib
import re
from pathlib import Path

import align
import measure
import media
import voice
from plan import project_dir


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def check(video: str, plan: dict) -> dict:
    final = project_dir(video) / "final.mp4"
    if not final.exists():
        raise ValueError("Nothing rendered yet. Call start_render first.")
    info = media.probe(str(final))
    log = media.ffmpeg("-i", str(final), "-af", "volumedetect", "-vf", "blackdetect=d=0.5:pix_th=0.05",
                       "-f", "null", "-")
    mean = re.search(r"mean_volume: (-?[\d.]+)", log)
    peak = re.search(r"max_volume: (-?[\d.]+)", log)
    black = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)

    heard = voice.transcribe(str(final))
    scenes, problems, late = [], [], []
    for s in plan["scenes"]:
        a, b = s["start"], s["start"] + s["seconds"]
        said = " ".join(w["word"] for w in heard if a <= (w["start"] + w["end"]) / 2 < b)
        if s["narration"]:
            # Caption start against the moment its first word is heard.
            inside = [w for w in heard if a <= (w["start"] + w["end"]) / 2 < b]
            times = align.word_starts(s["narration"], inside, a, b)
            index = 0
            for c in s["captions"]:
                if index:
                    late.append((abs(a + c["start"] - times[index]), s["id"], c["text"]))
                index += len(c["text"].split())
            match = difflib.SequenceMatcher(None, _words(s["narration"]), _words(said)).ratio()
            scenes.append({"id": s["id"], "word_match": round(match, 2), "heard": said})
            if match < 0.85:
                problems.append(f"{s['id']}: speech does not clearly match the script (heard: {said!r})")

    worst = max(late, default=(0.0, "", ""))
    problems += [f"{sid}: caption {text!r} is {off:.1f}s away from the voice" for off, sid, text in late if off > 0.4]
    if abs(info["duration"] - plan["seconds"]) > 0.5:
        problems.append(f"Video is {info['duration']}s but the plan is {plan['seconds']}s")
    if info["audio_peak"] < 0.05:
        problems.append("Audio track is silent")
    if peak and float(peak.group(1)) > -0.1:
        problems.append("Audio is clipping")
    if black:
        problems.append(f"Black sections: {black}")
    problems += plan["warnings"]
    limit = measure.limits(video)
    seen = measure.picture(str(final), limit["still"])
    if seen["still"]:
        problems.append(f"Nothing moves for {limit['still']:.0f}s or more at {seen['still']}; look there and add movement, or keep it on purpose and say why")
    if seen["mostly_empty"]:
        problems.append(f"Frame mostly empty at {seen['mostly_empty']}; look there and fix it, or keep it on purpose and say why")
    unread = measure.unread(str(final), info["duration"])
    if unread:
        problems.append(f"Review not done: {unread} of this render not read. Call comic_pages(final.mp4, fps=3, "
                        "words=true) for every page (10s each), then check_video again")
    return {
        "file": str(final), "seconds": info["duration"], "size": f"{info['width']}x{info['height']}",
        "size_mb": round(Path(final).stat().st_size / 1e6, 1),
        "mean_volume_db": float(mean.group(1)) if mean else None,
        "peak_volume_db": float(peak.group(1)) if peak else None,
        "worst_caption_offset_s": round(float(worst[0]), 2), "speech_by_scene": scenes, "problems": problems,
        "not_checked": "Whether the voice sounds natural, and whether pictures match the words. "
                       "Use review_frames for the pictures; a person must listen.",
    }
