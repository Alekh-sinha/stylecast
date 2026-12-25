"""One picture of a stretch of the finished video: frames, heard words and captions on a time axis."""

from __future__ import annotations

import io

from PIL import Image, ImageDraw

import media

WIDTH, MARGIN, FRAME_W = 1600, 20, 260
ORANGE, BLUE, GREY, INK = (232, 121, 69), (46, 92, 168), (210, 214, 222), (20, 24, 32)


def picture(final: str, plan: dict, heard: list[dict], start: float, end: float) -> bytes:
    captions = [(s["start"] + c["start"], s["start"] + c["end"], c["text"])
                for s in plan["scenes"] for c in s["captions"]]
    shown = [c for c in captions if c[1] > start and c[0] < end]
    moments = [max(c[0], start) + 0.1 for c in shown] or [start + 0.1, (start + end) / 2]
    if len(moments) > 6:
        moments = [moments[round(i * (len(moments) - 1) / 5)] for i in range(6)]

    def x(t: float) -> float:
        return MARGIN + (min(max(t, start), end) - start) / (end - start) * (WIDTH - 2 * MARGIN)

    frames = media.grab(final, moments)
    for frame in frames:
        frame.thumbnail((FRAME_W, FRAME_W))
    frame_h = frames[0].height
    top = 34 + frame_h + 30
    im = Image.new("RGB", (WIDTH, top + 250), "white")
    d = ImageDraw.Draw(im)
    small, bold = media.font(15, bold=False), media.font(15)

    second = int(start) + (start % 1 > 0)
    while second <= end:
        d.line([x(second), 24, x(second), im.height], fill=GREY)
        d.text((x(second) + 3, 6), media.clock(second), font=small, fill=INK)
        second += 1

    free = MARGIN
    for n, (t, frame) in enumerate(zip(moments, frames)):
        left = max(free, min(x(t), WIDTH - MARGIN - (len(frames) - n) * (FRAME_W + 2)))
        left = int(min(left, WIDTH - MARGIN - FRAME_W))
        im.paste(frame, (left, 34))
        d.rectangle([left, 34, left + FRAME_W, 34 + frame_h], outline=INK)
        d.line([left + 4, 34 + frame_h, x(t), top - 6], fill=ORANGE, width=3)
        free = left + FRAME_W + 2

    d.text((MARGIN, top), "HEARD", font=bold, fill=ORANGE)
    lanes = [0.0] * 4
    for w in heard:
        if not start <= w["start"] < end:
            continue
        left = x(w["start"])
        lane = next((i for i, used in enumerate(lanes) if used <= left), lanes.index(min(lanes)))
        d.text((left, top + 22 + lane * 22), w["word"], font=small, fill=INK)
        lanes[lane] = left + d.textlength(w["word"], font=small) + 6

    d.text((MARGIN, top + 116), "CAPTION", font=bold, fill=ORANGE)
    for i, (a, b, text) in enumerate(shown):
        y = top + 138 + (i % 2) * 30
        d.rectangle([x(a), y, max(x(b) - 2, x(a) + 2), y + 26], outline=BLUE, width=2)
        room = x(b) - x(a) - 10
        while text and d.textlength(text, font=small) > room:
            text = text[:-1]
        d.text((x(a) + 5, y + 4), text, font=small, fill=INK)

    d.text((MARGIN, top + 200), "SCENE", font=bold, fill=ORANGE)
    for i, s in enumerate(plan["scenes"]):
        a, b = s["start"], s["start"] + s["seconds"]
        if b <= start or a >= end:
            continue
        kind = s.get("visual", s["kind"]) if s["kind"] != "clip" else (
            "still" if s["source_end"] == s["source_start"] else f"{s['speed']:g}x")
        d.rectangle([x(a), top + 220, x(b) - 2, top + 246], fill=GREY if i % 2 else (236, 238, 243))
        d.text((x(a) + 5, top + 224), f"{s['id']} {kind}", font=small, fill=INK)

    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()
