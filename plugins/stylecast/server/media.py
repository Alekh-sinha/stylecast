"""Reading video: ffmpeg, probing, frame grabs, contact sheets, screen activity."""

from __future__ import annotations

import io
import subprocess
from pathlib import Path

import av
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def ffmpeg(*args: str) -> str:
    """Run ffmpeg and return its log. stdout stays clear: it carries the MCP protocol."""
    proc = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostdin", "-y", *args],
        capture_output=True, text=True, errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + proc.stderr[-2000:])
    return proc.stderr


def font(size: int, bold: bool = True) -> ImageFont.ImageFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for path in (f"/usr/share/fonts/truetype/dejavu/{name}", name, "arialbd.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def clock(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def probe(path: str) -> dict:
    if not Path(path).is_file():
        raise ValueError(f"No such file: {path}")
    with av.open(path) as c:
        v = c.streams.video[0]
        info = {
            "duration": round(c.duration / 1e6, 2),
            "width": v.codec_context.width,
            "height": v.codec_context.height,
            "fps": round(float(v.average_rate), 3),
            "audio_streams": len(c.streams.audio),
        }
        peak = 0.0
        if c.streams.audio:
            for frame in c.decode(audio=0):
                data = frame.to_ndarray()
                scale = np.iinfo(data.dtype).max if data.dtype.kind == "i" else 1.0
                peak = max(peak, float(np.abs(data.astype("float64")).max()) / scale)
        info["audio_peak"] = round(peak, 4)
    return info


def probe_duration(path: str) -> float:
    with av.open(path) as c:
        return c.duration / 1e6


def grab(path: str, times: list[float]) -> list[Image.Image]:
    """Exact frames at the given times."""
    frames = []
    with av.open(path) as c:
        v = c.streams.video[0]
        end = c.duration / 1e6
        for t in times:
            t = min(max(t, 0.0), end - 0.1)
            c.seek(int(t * 1e6))
            last = None
            for frame in c.decode(v):
                last = frame
                if frame.time is not None and frame.time >= t - 0.001:
                    break
            if last is None:
                raise ValueError(f"Could not read a frame at {t:.1f}s")
            frames.append(last.to_image())
    return frames


def _spoken(tile: Image.Image, text: str) -> Image.Image:
    """Add a strip under a frame with the words spoken while it is on screen."""
    f, lines = font(14, bold=False), [""]
    ruler = ImageDraw.Draw(tile)
    for word in text.split():
        longer = f"{lines[-1]} {word}".strip()
        if lines[-1] and ruler.textlength(longer, font=f) > tile.width - 10:
            lines.append(word)
        else:
            lines[-1] = longer
    out = Image.new("RGB", (tile.width, tile.height + 18 * max(3, len(lines)) + 8), "white")
    out.paste(tile, (0, 0))
    d = ImageDraw.Draw(out)
    for i, line in enumerate(lines):
        d.text((5, tile.height + 4 + 18 * i), line, font=f, fill="black")
    return out


def sheet(images: list[Image.Image], labels: list[str], columns: int, tile_width: int,
          spoken: list[str] | None = None) -> bytes:
    tiles = []
    for im, label in zip(images, labels):
        tile = im.copy()
        tile.thumbnail((tile_width, tile_width))
        f = font(14)
        titled = Image.new("RGB", (tile.width, tile.height + 20), "black")  # label above, never over the picture
        titled.paste(tile, (0, 20))
        ImageDraw.Draw(titled).text((4, 2), label, font=f, fill="yellow")
        tiles.append(titled)
    if spoken:
        tiles = [_spoken(tile, text) for tile, text in zip(tiles, spoken)]
        tall = max(t.height for t in tiles)
        padded = [Image.new("RGB", (t.width, tall), "white") for t in tiles]
        for blank, tile in zip(padded, tiles):
            blank.paste(tile, (0, 0))
        tiles = padded
    w, h = tiles[0].size
    columns = min(columns, len(tiles))
    rows = (len(tiles) + columns - 1) // columns
    out = Image.new("RGB", (w * columns + 4 * (columns - 1), h * rows + 4 * (rows - 1)), (255, 0, 255))
    for i, tile in enumerate(tiles):
        out.paste(tile, ((i % columns) * (w + 4), (i // columns) * (h + 4)))
    out.thumbnail((2400, 2400))
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def activity(path: str, sample_fps: float = 2.0) -> dict:
    """Find when the screen changes a lot and when it sits still."""
    w, h = 320, 172
    proc = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostdin", "-i", path, "-vf", f"fps={sample_fps},scale={w}:{h},format=gray",
         "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    )
    frames = np.frombuffer(proc.stdout, np.uint8)
    frames = frames[: len(frames) // (w * h) * w * h].reshape(-1, h, w).astype(np.int16)
    changed = (np.abs(np.diff(frames, axis=0)) > 25).mean(axis=(1, 2))

    big = [round((i + 1) / sample_fps, 1) for i, c in enumerate(changed) if c > 0.08]
    still, start = [], None
    for i, c in enumerate(list(changed) + [1.0]):
        if c < 0.001 and start is None:
            start = i
        elif c >= 0.001 and start is not None:
            a, b = start / sample_fps, i / sample_fps
            if b - a >= 4:
                still.append([round(a, 1), round(b, 1)])
            start = None
    return {
        "big_screen_changes_at_seconds": big,
        "nothing_moves_between_seconds": still,
    }
