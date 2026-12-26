"""Turn a plan into an MP4: one video file per scene, then one exact audio track."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw

import media
import voice
from plan import FPS, LEAD, project_dir, write_srt

ACCENT = (232, 121, 69)
# Output canvas. Labels and captions get their own bars so they never hide the recording.
CANVAS_W, CANVAS_H, TOP, BOTTOM = 1920, 1080, 68, 92
BACKGROUND = (18, 21, 30)
LAYOUT = 3  # bump when the look changes, so cached scenes are rendered again
ENCODE = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS)]


def _wrap(draw, text: str, font, max_width: int) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and draw.textlength(trial, font=font) > max_width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


def _video_area(width: int, height: int) -> tuple[int, int, int, int]:
    """x, y, width, height of the recording inside the canvas."""
    scale = min(CANVAS_W / width, (CANVAS_H - TOP - BOTTOM) / height)
    w, h = int(width * scale) // 2 * 2, int(height * scale) // 2 * 2
    return (CANVAS_W - w) // 2, TOP + (CANVAS_H - TOP - BOTTOM - h) // 2, w, h


def _caption(width: int, height: int, text: str) -> Image.Image:
    layer = Image.new("RGBA", (width, height))
    d = ImageDraw.Draw(layer)
    f = media.font(height // 28)
    w = d.textlength(text, font=f)
    y = height - BOTTOM + (BOTTOM - height // 28) // 2 - 4
    d.text(((width - w) / 2, y), text, font=f, fill="white")
    return layer


def _overlay(source_w: int, source_h: int, scene: dict) -> Image.Image:
    """Label, fast-forward badge and highlight box, shown for the whole scene."""
    width, height = CANVAS_W, CANVAS_H
    layer = Image.new("RGBA", (width, height))
    d = ImageDraw.Draw(layer)
    ox, oy, vw, vh = _video_area(source_w, source_h)
    if scene["highlight"]:
        cx, cy, cw, ch = scene["zoom"] or [0, 0, source_w, source_h]
        x, y, w, h = scene["highlight"]
        sx, sy = vw / cw, vh / ch
        box = [ox + max((x - cx) * sx, 4), oy + max((y - cy) * sy, 4),
               ox + min((x + w - cx) * sx, vw - 4), oy + min((y + h - cy) * sy, vh - 4)]
        if box[2] > box[0] and box[3] > box[1]:
            d.rounded_rectangle(box, radius=14, outline=ACCENT + (255,), width=7)
    if scene["label"]:
        f = media.font(30)
        w = d.textlength(scene["label"], font=f)
        x = (width - w) / 2
        d.rounded_rectangle([x - 24, 10, x + w + 24, TOP - 10], radius=12, fill=ACCENT + (255,))
        d.text((x, 17), scene["label"], font=f, fill="white")
    if scene["speed"] >= 2:
        f = media.font(24)
        text = f">> {scene['speed']:.0f}x"
        w = d.textlength(text, font=f)
        d.rounded_rectangle([width - w - 56, 14, width - 28, TOP - 14], radius=8, fill=(52, 58, 74, 255))
        d.text((width - w - 42, 20), text, font=f, fill="white")
    return layer


def _card(width: int, height: int, scene: dict) -> Image.Image:
    im = Image.new("RGB", (width, height), (18, 21, 30))
    d = ImageDraw.Draw(im)
    title_font, body_font = media.font(height // 13), media.font(height // 26, bold=False)
    title = _wrap(d, scene["title"], title_font, int(width * 0.8))
    bullets = scene.get("bullets", [])
    block = len(title) * height // 10 + 60 + len(bullets) * height // 14
    y = (height - block) // 2
    for line in title:
        d.text(((width - d.textlength(line, font=title_font)) / 2, y), line, font=title_font, fill="white")
        y += height // 10
    d.rectangle([width / 2 - 60, y + 14, width / 2 + 60, y + 22], fill=ACCENT)
    y += 60
    widest = max((d.textlength(b, font=body_font) for b in bullets), default=0)
    for bullet in bullets:
        x = (width - widest) / 2
        d.ellipse([x - 34, y + height // 70, x - 20, y + height // 70 + 14], fill=ACCENT)
        d.text((x, y), bullet, font=body_font, fill=(214, 219, 230))
        y += height // 14
    return im


def _render_scene(plan: dict, scene: dict, work: Path) -> Path:
    stamp = json.dumps([LAYOUT, scene], sort_keys=True)
    out = work / f"{hashlib.sha1(stamp.encode()).hexdigest()[:16]}.mp4"
    if out.exists():
        return out

    inputs: list[str] = []
    seconds = scene["seconds"]
    if scene["kind"] == "card":
        png = work / f"{out.stem}_card.png"
        _card(CANVAS_W, CANVAS_H, scene).save(png)
        inputs = ["-loop", "1", "-framerate", str(FPS), "-i", str(png)]
        chain = "[0:v]format=yuv420p[base]"
    else:
        source, width, height = scene["video"], scene["width"], scene["height"]
        span = max(scene["source_end"] - scene["source_start"], 1 / FPS)
        start = min(scene["source_start"], media.probe_duration(source) - 0.2)
        inputs = ["-ss", f"{start:.3f}", "-t", f"{span:.3f}", "-i", source]
        ox, oy, vw, vh = _video_area(width, height)
        crop = ""
        if scene["zoom"]:
            x, y, w, h = scene["zoom"]
            crop = f"crop={w}:{h}:{x}:{y},"
        chain = (f"[0:v]setpts=(PTS-STARTPTS)/{scene['speed']},fps={FPS},{crop}"
                 f"scale={vw}:{vh}:flags=lanczos,pad={CANVAS_W}:{CANVAS_H}:{ox}:{oy}:color=0x12151e,"
                 f"tpad=stop_mode=clone:stop_duration={seconds}[base]")

    layers = []
    if scene["kind"] == "clip":
        layers.append((_overlay(scene["width"], scene["height"], scene), None))
    layers += [(_caption(CANVAS_W, CANVAS_H, c["text"]), (c["start"], c["end"])) for c in scene["captions"] if plan.get("burn_captions")]

    last = "base"
    for i, (layer, window) in enumerate(layers, 1):
        png = work / f"{out.stem}_{i}.png"
        layer.save(png)
        inputs += ["-i", str(png)]
        enable = f":enable='gte(t,{window[0]})*lt(t,{window[1]})'" if window else ""
        chain += f";[{last}][{i}:v]overlay=0:0{enable}[v{i}]"
        last = f"v{i}"

    part = out.with_suffix(".part.mp4")
    media.ffmpeg(*inputs, "-filter_complex", chain, "-map", f"[{last}]", "-an",
                 "-frames:v", str(scene["frames"]), *ENCODE, str(part))
    part.rename(out)
    return out


def _narration_track(plan: dict, path: Path) -> None:
    rate = 24000
    total = sum(s["frames"] for s in plan["scenes"])
    track = np.zeros(int(total / FPS * rate) + rate, dtype=np.float32)
    for scene in plan["scenes"]:
        if not scene["wav"]:
            continue
        data, got = voice.load(Path(scene["wav"]))
        if got != rate:
            raise ValueError(f"Unexpected voice sample rate {got}")
        at = int((scene["start"] + LEAD) * rate)
        track[at:at + len(data)] += data
    sf.write(path, track[: int(total / FPS * rate)], rate)


def render(video: str, plan: dict, progress) -> str:
    out_dir = project_dir(video)
    work = out_dir / "work"
    work.mkdir(exist_ok=True)
    parts = []
    for i, scene in enumerate(plan["scenes"], 1):
        progress(f"scene {i}/{len(plan['scenes'])}")
        parts.append(_render_scene(plan, scene, work))
    progress("joining scenes and audio")
    listing = work / "concat.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts))
    narration = work / "narration.wav"
    _narration_track(plan, narration)
    final, part = out_dir / "final.mp4", work / "final.part.mp4"
    media.ffmpeg("-f", "concat", "-safe", "0", "-i", str(listing), "-i", str(narration),
                 "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                 "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                 "-movflags", "+faststart", str(part))
    shutil.move(part, final)
    write_srt(plan, final.with_suffix(".srt"))
    return str(final)
