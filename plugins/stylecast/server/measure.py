"""What can be counted about a picture, so a review does not rest on looking at a few frames."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np

from plan import project_dir

# seconds a picture may stay unchanged, words outside a document, per kind of video
LIMITS = {"visual_story": {"still": 2.0, "words": 15}, "slides": {"still": 4.0, "words": 30}}
SPARSE = 0.35      # less than this share of the frame has anything drawn on it
SPARSE_FOR = 2.0
SMALL_PX = 24      # text box height on the 1280x720 page
MOVED = 0.006      # share of pixels that must change for the picture to count as moving
_read: dict[tuple, list] = {}


def limits(video: str) -> dict:
    path = project_dir(video) / "format.json"
    kind = json.loads(path.read_text())["format"] if path.exists() else "visual_story"
    return {"format": kind, **LIMITS[kind]}


def occupied(grey: np.ndarray) -> float:
    """Share of a 16x9 grid with edges in it. `grey` is 180x320."""
    g = grey.astype(np.int16)
    edges = (np.abs(np.diff(g, axis=0))[:, :-1] > 12) | (np.abs(np.diff(g, axis=1))[:-1, :] > 12)
    return float(np.mean([edges[y:y + 20, x:x + 20].mean() > 0.02
                          for y in range(0, 180, 20) for x in range(0, 320, 20)]))


def _stretches(flags, fps: float, shortest: float) -> list[str]:
    found, begin = [], None
    for i, flag in enumerate([*flags, False]):
        if flag and begin is None:
            begin = i
        elif not flag and begin is not None:
            if (i - begin) / fps >= shortest:
                found.append(f"{begin / fps:.1f}-{i / fps:.1f}s")
            begin = None
    return found


def picture(video: str, still_for: float) -> dict:
    """Stretches of a rendered video where nothing moves, and where the frame is mostly empty."""
    fps = 5
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-i", video, "-vf",
                          f"fps={fps},scale=320:180", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 180, 320).astype(np.int16)
    still = [(np.abs(b - a) > 18).mean() < MOVED for a, b in zip(frames, frames[1:])]
    sparse = [occupied(f) < SPARSE for f in frames]
    return {"still": _stretches(still, fps, still_for), "mostly_empty": _stretches(sparse, fps, SPARSE_FOR)}


def mark_read(video: str, start: float, end: float) -> None:
    """Remember which part of a video was read as a comic, with words, closely enough to count."""
    path = Path(video).resolve()
    _read.setdefault((str(path), path.stat().st_mtime), []).append((start, end))


def unread(video: str, duration: float) -> list[str]:
    path = Path(video).resolve()
    reached, gaps = 0.0, []
    for start, end in sorted(_read.get((str(path), path.stat().st_mtime), [])):
        if start > reached + 0.5:
            gaps.append(f"{reached:.0f}-{start:.0f}s")
        reached = max(reached, end)
    if duration > reached + 0.5:
        gaps.append(f"{reached:.0f}-{duration:.0f}s")
    return gaps
