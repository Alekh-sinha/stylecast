"""Animated explainer videos: a storyboard of typed scenes, drawn in a headless browser."""

from __future__ import annotations

import asyncio
import json
import math
import random
import shutil
import subprocess
import sys
import time
import threading
from pathlib import Path

import imageio_ffmpeg
import latex2mathml.converter
import numpy as np
import soundfile as sf

import align
import library
import measure
import media
import voice
from plan import FPS, LEAD, TAIL, captions_for, project_dir, write_srt

STAGE = Path(__file__).parent / "stage"
WIDTH, HEIGHT, SCALE = 1280, 720, 1.5  # drawn at 720p layout, captured at 1920x1080
THEMES = ["violet", "blue", "green", "pink", "amber", "dark"]
WORKERS = 3
TRANSITIONS = ["dissolve", "cut", "push", "zoom", "rise", "circle"]

# What each visual needs, and the list whose entries appear one by one with the voice.
VISUALS = {
    "title": ([], None), "statement": ([], "lines"), "cards": (["items"], "items"),
    "flow": ([], "steps"), "compare": (["columns"], "columns"), "table": (["headers", "rows"], "rows"),
    "formula": (["latex"], "latex"), "vectors": (["vectors"], "vectors"), "graph": (["nodes", "edges"], None),
    "tree": (["root"], None), "hnsw": ([], None), "chunks": (["text", "chunk_size"], None),
    "code": (["code"], None), "bars": (["items"], "items"), "checklist": (["rows"], "rows"),
    # Hand-written or library animation: each cue becomes a time the code can use.
    "animation": (["name"], None), "custom": (["code"], None),
}
CODED = ("animation", "custom")


# ---------- content that is computed rather than typed, so the numbers on screen are true ----------

def recursive_split(text: str, size: int, overlap: int, separators: list[str]) -> list[dict]:
    """Recursive character splitting, as LangChain does it: cut on the coarsest separator present, merge the
    small pieces back up to `size` carrying up to `overlap`, and recurse into pieces that are still too long.
    A long piece is split on its own, so a chunk never joins it to the paragraph before or after."""
    chunks: list[dict] = []

    def merge(pieces: list[str]) -> None:
        current, carried = [], 0

        def close() -> None:
            joined = "".join(current).strip()
            if joined:
                chunks.append({"text": joined,
                               "overlap": min(len("".join(current[:carried]).strip()), len(joined))})

        for piece in pieces:
            if current and sum(map(len, current)) + len(piece) > size:
                close()
                while current and (sum(map(len, current)) > overlap or sum(map(len, current)) + len(piece) > size):
                    current.pop(0)
                carried = len(current)
            current.append(piece)
        if len(current) > carried:
            close()

    def split(piece: str, seps: list[str]) -> None:
        i = next((i for i, sep in enumerate(seps) if sep and sep in piece), None)
        if i is None:  # nothing left to cut on: cut between characters
            merge(list(piece))
            return
        first, *rest = piece.split(seps[i])
        small: list[str] = []
        for part in [first, *(seps[i] + p for p in rest)]:
            if len(part) < size:
                small.append(part)
                continue
            merge(small)
            small = []
            if len(part) == size:
                merge([part])
            else:
                split(part, seps[i + 1:])
        merge(small)

    split(text, separators)
    return chunks


def vector_scores(vectors: list[dict]) -> list[dict]:
    def xy(v):
        a = math.radians(v["angle"])
        return v["length"] * math.cos(a), v["length"] * math.sin(a)

    qx, qy = xy(vectors[0])
    out = []
    for v in vectors[1:]:
        x, y = xy(v)
        gap = abs(v["angle"] - vectors[0]["angle"])
        out.append({"label": v["label"], "angle": round(gap), "cosine": f"{math.cos(math.radians(gap)):.2f}",
                    "dot": f"{qx * x + qy * y:.2f}", "l2": f"{math.hypot(qx - x, qy - y):.2f}"})
    return out


def hnsw(seed: int = 7, count: int = 46) -> dict:
    """A small layered graph and the path a real greedy search takes through it."""
    rng = random.Random(seed)
    points: list[list[float]] = []
    while len(points) < count:
        p = [rng.random(), rng.random()]
        if all(math.dist(p, q) > 0.08 for q in points):
            points.append(p)
    order = sorted(range(count), key=lambda i: points[i][0])
    layers = [list(range(count)), sorted(order[::3]), sorted(order[::9])]
    edges = []
    for ids in layers:
        links = set()
        for i in ids:
            near = sorted((j for j in ids if j != i), key=lambda j: math.dist(points[i], points[j]))[:3]
            links |= {tuple(sorted((i, j))) for j in near}
        ordered = sorted(ids, key=lambda i: points[i][0])
        if len(ids) < count:  # sparse upper layers also get their long jumps
            links |= {tuple(sorted(pair)) for pair in zip(ordered, ordered[1:])}
        edges.append(sorted(links))
    query = [0.86, 0.45]
    here, path, compared = layers[-1][0], [[2, layers[-1][0]]], {layers[-1][0]}
    for layer in (2, 1, 0):
        if path[-1][0] != layer:
            path.append([layer, here])
        while True:
            near = [b if a == here else a for a, b in edges[layer] if here in (a, b)]
            compared.update(near)
            best = min(near, key=lambda i: math.dist(points[i], query), default=here)
            if math.dist(points[best], query) >= math.dist(points[here], query):
                break
            here = best
            path.append([layer, here])
    return {"points": points, "layers": layers, "edges": edges, "query": query, "path": path,
            "compared": len(compared)}


# ---------- storyboard ----------

def _cue(phrase: str, narration: str, heard: list[dict], spoken: float) -> float:
    """The moment `phrase` is said, on the scene's clock."""
    words = [align.normal(w) for w in narration.split()]
    wanted = [align.normal(w) for w in phrase.split()]
    for i in range(len(words) - len(wanted) + 1):
        if words[i:i + len(wanted)] == wanted:
            local = [{**h, "start": LEAD + h["start"]} for h in heard]
            return align.word_starts(narration, local, LEAD, LEAD + spoken)[i]
    raise ValueError(f"cue {phrase!r} is not a phrase in the narration")


def _entries(scene: dict) -> list:
    """The things that appear one at a time, in order."""
    visual = scene["visual"]
    if visual in CODED:
        return list(scene.get("cues") or [])
    if visual == "flow":
        rows = scene.get("rows") or [{"steps": scene.get("steps", [])}]
        return [s for row in rows for s in row["steps"]]
    key = VISUALS[visual][1]
    entries = list(scene.get(key) or []) if key else []
    if visual == "vectors":
        entries = entries[1:]
    if visual == "statement" and not entries:
        entries = [scene.get("headline")]
    return entries + list(scene.get("notes") or [])


def _build_scene(number: int, raw: dict, heard: list[dict], spoken: float, seconds: float) -> dict:
    sid = f"s{number:02d}"
    scene = dict(raw)
    visual = scene.get("visual")
    if visual not in VISUALS:
        raise ValueError(f"{sid}: visual must be one of {sorted(VISUALS)}")
    missing = [k for k in VISUALS[visual][0] if not scene.get(k)]
    if visual == "flow" and not (scene.get("steps") or scene.get("rows")):
        missing = ["steps or rows"]
    if visual not in ("statement", *CODED) and not scene.get("headline"):
        missing.append("headline")
    if visual == "statement" and not (scene.get("lines") or scene.get("headline")):
        missing.append("lines")
    if missing:
        raise ValueError(f"{sid} ({visual}) is missing {', '.join(missing)}")
    narration = (scene.get("narration") or "").strip()

    # Entry times: an explicit "cue" wins; the rest are spread evenly between their neighbours.
    cues = scene.get("cues") or []
    count = len(_entries(scene))
    if len(cues) > count:
        raise ValueError(f"{sid}: {len(cues)} cues for {count} appearing things")
    given = [None] * count
    for i, phrase in enumerate(cues):
        if phrase:
            given[i] = max(0.2, _cue(phrase, narration, heard, spoken) - 0.15)
    end = max(1.0, seconds * 0.72)
    times = []
    for i in range(count):
        if given[i] is not None:
            times.append(given[i])
            continue
        j = next((k for k in range(i + 1, count) if given[k] is not None), None)
        start = times[-1] if times else 0.0
        stop, gaps = (given[j], j - i + 1) if j is not None else (end, count - i)
        times.append(0.45 if not times else start + max(0.0, stop - start) / max(1, gaps))
    latest = max(0.45, seconds - 1.8)  # everything has appeared before the scene leaves
    scene["times"] = [round(min(t, latest), 2) for t in times]
    if times:
        scene["times"][0] = min(scene["times"][0], 1.0)  # never open on an empty screen

    lit = scene.get("highlight_cue")
    hops = len(scene.get("path") or scene.get("highlight") or scene.get("highlight_lines") or [])
    at = _cue(lit, narration, heard, spoken) if lit else seconds * 0.45
    scene["highlightAt"] = round(max(0.5, min(at, seconds - 0.9 * hops - 0.8)), 2)
    scene["takeawayAt"] = round(min(seconds - 1.2, max(seconds * 0.7, (times[-1] + 0.6) if times else 0)), 2)
    if visual == "animation":
        entry = library.load(scene["name"])
        scene["code"] = entry["code"]
        # Only what the storyboard gives: example values would leak placeholder text into the video.
        scene["params"] = dict(scene.get("params") or {})
        if not scene["params"]:
            raise ValueError(f"{sid}: animation {scene['name']!r} needs params; see get_animation")
    if visual in CODED:
        library.check_code(scene["code"])
    if visual == "formula":
        latex = scene["latex"] if isinstance(scene["latex"], list) else [scene["latex"]]
        scene["mathml"] = [latex2mathml.converter.convert(x, display="block") for x in latex]
    if visual == "vectors":
        scene["scores"] = vector_scores(scene["vectors"])
        scene["noteOffset"] = len(scene["vectors"]) - 1
    if visual == "hnsw":
        scene["hnsw"] = hnsw(int(scene.get("seed", 7)))
    if visual == "chunks":
        size, overlap = int(scene["chunk_size"]), int(scene.get("overlap", 0))
        if not 20 <= size or not 0 <= overlap < size:
            raise ValueError(f"{sid}: need chunk_size >= 20 and 0 <= overlap < chunk_size")
        scene["chunks"] = recursive_split(scene["text"], size, overlap,
                                          scene.get("separators") or ["\n\n", "\n", ". ", " "])
    if visual == "graph":
        known = {n["id"] for n in scene["nodes"]}
        bad = [e for e in scene["edges"] if e[0] not in known or e[1] not in known]
        if bad:
            raise ValueError(f"{sid}: edges name unknown nodes: {bad}")
        scene["edges"] = [list(e) + [""] * (3 - len(e)) for e in scene["edges"]]
    return scene


def build(video: str, scenes: list[dict], voice_name: str, voice_speed: float, music: bool,
          burn_captions: bool = False, pronounce: dict[str, str] | None = None) -> dict:
    """Narrate every scene, work out all timings and check that each layout fits."""
    if voice_name not in voice.voices():
        raise ValueError(f"voice must be one of {voice.voices()}")
    if not scenes:
        raise ValueError("The storyboard has no scenes")
    out_dir = project_dir(video)
    timeline, t, warnings = [], 0.0, []
    theme = "dark"
    for number, raw in enumerate(scenes, 1):
        text = (raw.get("narration") or "").strip()
        wav, spoken = (None, 0.0)
        if text:
            wav, spoken = voice.speak(text, voice_name, voice_speed, out_dir / "voice", pronounce)
        seconds = max(spoken + LEAD + TAIL if text else 0.0, float(raw.get("min_seconds", 3.0)))
        frames = math.ceil(seconds * FPS)
        seconds = frames / FPS
        heard = voice.words(wav) if wav else []
        page = _build_scene(number, raw, heard, spoken, seconds)
        theme = raw.get("theme") or theme
        if theme not in THEMES:
            raise ValueError(f"s{number:02d}: theme must be one of {THEMES}")
        captions = captions_for(text, heard, LEAD, spoken) if text else []
        page.update(theme=theme, seconds=round(seconds, 3), captions=captions if burn_captions else [])
        if raw.get("transition"):
            if raw["transition"] not in TRANSITIONS:
                raise ValueError(f"s{number:02d}: transition must be one of {TRANSITIONS}")
            page["transition"] = raw["transition"]
        timeline.append({
            "id": f"s{number:02d}", "kind": "explainer", "visual": raw["visual"],
            "label": raw.get("headline") or raw.get("name") or " ".join(raw.get("lines", []))[:60],
            "narration": text, "wav": str(wav) if wav else None, "start": round(t, 3),
            "seconds": round(seconds, 3), "frames": frames, "captions": captions, "page": page,
        })
        t += seconds

    lights = []
    limit = measure.limits(video)
    for item, (scale, samples, light) in zip(timeline, _browser(_measure, timeline, out_dir)):
        lights.append(light)
        wordy = [(at, n) for at, n, _ in samples if n > limit["words"]]
        if wordy:
            warnings.append(f"{item['id']}: more than {limit['words']} words on screen (up to {max(n for _, n in wordy)}) "
                            f"at seconds {[at for at, _ in wordy][:15]}. Is the viewer reading instead of watching? Mark a document "
                            "that is shown as an object, not to be read, with data-doc.")
        tiny = [at for at, _, small in samples if small >= 4]
        if tiny:
            warnings.append(f"{item['id']}: text too small to read at seconds {tiny[:15]}; enlarge it or move closer")
        marks = [0.0, *sorted(item["page"].get("times") or []), item["seconds"]]
        gaps = [b - a for a, b in zip(marks[1:-1], marks[2:-1])]
        if any(g < 1.0 for g in gaps):
            warnings.append(f"{item['id']}: two changes less than a second apart; spread the cues")
        if max(b - a for a, b in zip(marks, marks[1:])) > 9:
            warnings.append(f"{item['id']}: nothing new appears for over 9s; add a beat (a cue) there")
        if item["page"].get("transition") == "cut":
            warnings.append(f"{item['id']}: hard cut; leave transition out unless the cut is intended")
        if scale < 0.8:
            warnings.append(f"{item['id']}: too much on screen; it was shrunk to {scale:.0%}. "
                            "Use less text or fewer items, or split the scene.")
        if item["seconds"] > (90 if limit["format"] == "visual_story" else 45):
            warnings.append(f"{item['id']}: {item['seconds']:.0f}s in one scene; split it")
    flips = [timeline[i]["id"] for i in range(1, len(lights)) if lights[i] != lights[i - 1]]
    if flips:
        warnings.append(f"Background changes between light and dark at {', '.join(flips[:12])}; keep one background")

    plan = {"type": "explainer", "video": str(Path(video).resolve()), "width": int(WIDTH * SCALE),
            "height": int(HEIGHT * SCALE), "voice": voice_name, "voice_speed": voice_speed, "music": music,
            "burn_captions": burn_captions, "pronounce": pronounce or {}, "seconds": round(t, 2), "scenes": timeline, "input_scenes": scenes, "warnings": warnings}
    (out_dir / "plan.json").write_text(json.dumps(plan, indent=2))
    rows = ["# Storyboard", "", f"Length: {t / 60:.1f} minutes. Voice: {voice_name}.", ""]
    for s in timeline:
        rows += [f"## {s['id']} · {s['visual']} · {s['start']:.0f}s · {s['label']}", "", s["narration"], ""]
    (out_dir / "storyboard.md").write_text("\n".join(rows))
    return plan


# ---------- browser ----------

def _page_file(item: dict, out_dir: Path) -> Path:
    fonts = "".join(
        f"@font-face{{font-family:Poppins;font-weight:{w};src:url('{(STAGE / 'fonts' / f'Poppins-{n}.ttf').as_uri()}')}}"
        for n, w in [("Regular", 400), ("Medium", 500), ("SemiBold", 600), ("Bold", 700), ("ExtraBold", 800)])
    data = json.dumps(item["page"]).replace("</", "<\\/")
    if "code" in item["page"]:
        shot = json.dumps({k: v for k, v in item["page"].items() if k != "code"}).replace("</", "<\\/")
        runtime = (STAGE.parent / "custom" / "runtime.js").read_text()
        html = (f"<!doctype html><meta charset='utf-8'><style>{fonts}html,body{{margin:0;width:{WIDTH}px;height:{HEIGHT}px;"
                "overflow:hidden;font-family:Poppins}#cap{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);"
                "z-index:9999;white-space:nowrap;padding:7px 18px;border-radius:8px;background:rgba(15,12,30,.82);"
                f"color:#fff;font:500 22px Poppins}}</style><body><div id='cap'></div><script>window.SHOT={shot};"
                f"window.PREV=window.SHOT.prev||null;</script><script>{runtime}</script>{item['page']['code']}")
    else:
        html = (f"<!doctype html><meta charset='utf-8'><style>{fonts}{(STAGE / 'stage.css').read_text()}</style>"
            f"<body><script>window.SCENE={data};</script><script>{(STAGE / 'stage.js').read_text()}</script>")
    path = out_dir / "work" / f"{item['id']}.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text(html)
    return path


def _browser(job, *args):
    """Run an async browser job on its own thread (the server already has an event loop)."""
    box: dict = {}

    async def run():
        from playwright.async_api import async_playwright

        async with async_playwright() as p:
            try:
                browser = await p.chromium.launch()
            except Exception as error:
                if "Executable doesn't exist" not in str(error):
                    raise
                subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True,
                               stdout=sys.stderr)
                browser = await p.chromium.launch()
            try:
                return await job(browser, *args)
            finally:
                await browser.close()

    def target():
        try:
            box["value"] = asyncio.run(run())
        except BaseException as error:
            box["error"] = error

    thread = threading.Thread(target=target)
    thread.start()
    thread.join()
    if "error" in box:
        raise box["error"]
    return box["value"]


async def _open(browser, item: dict, out_dir: Path):
    page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=SCALE)
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    await page.goto(_page_file(item, out_dir).as_uri())
    await page.evaluate("document.fonts.ready")
    if errors or not await page.evaluate("typeof window.seek === 'function'"):
        raise ValueError(f"{item['id']} ({item['visual']}) could not be drawn, check its fields: {errors[:2]}")
    scale = await page.evaluate("(window.prepare || window.fit)()")
    return page, scale


# Words a viewer can read right now: visible, bright and large enough. Code, tables and maths are read
# line by line as the voice reaches them, so they are not counted.
READABLE = """() => {
  let n = 0, small = 0;
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walk.nextNode());) {
    const el = node.parentElement, words = node.textContent.split(/\\s+/).filter(w => /[A-Za-z]{2}|\\d/.test(w));
    if (!words.length || el.closest("script,style,pre,code,table,math,#cap,[data-doc]")) continue;
    const range = document.createRange(); range.selectNodeContents(node);
    const box = range.getBoundingClientRect();
    if (box.width < 2 || box.height < 9 || box.right < 0 || box.left > innerWidth || box.bottom < 0 || box.top > innerHeight) continue;
    let seen = 1, hidden = getComputedStyle(el).visibility === "hidden";
    for (let e = el; e && !hidden; e = e.parentElement) {
      const s = getComputedStyle(e); seen *= +s.opacity; hidden = s.display === "none";
    }
    if (!hidden && seen > 0.55) { n += words.length; if (box.height < %d) small += words.length; }
  }
  return [n, small];
}""".replace("%d", str(measure.SMALL_PX))


async def _measure(browser, timeline: list[dict], out_dir: Path) -> list[tuple]:
    """Per scene: how far it was shrunk, the words readable and the small words about every second, and
    whether it is light."""
    from io import BytesIO

    from PIL import Image, ImageStat

    found = []
    for item in timeline:
        page, scale = await _open(browser, item, out_dir)
        samples, at = [], 0.6
        while at < item["seconds"]:
            await page.evaluate("t => window.seek(t)", at)
            samples.append((round(at, 1), *await page.evaluate(READABLE)))
            at += 1.0
        await page.evaluate("t => window.seek(t)", max(0.0, item["seconds"] - 0.4))
        shot = Image.open(BytesIO(await page.screenshot(type="jpeg", quality=60))).convert("L")
        found.append((scale, samples, ImageStat.Stat(shot).mean[0] > 140))
        await page.close()
    return found


async def _stills(browser, items: list[dict], out_dir: Path, found: list | None = None) -> list:
    from io import BytesIO

    from PIL import Image

    shots = []
    for item in items:
        page, _ = await _open(browser, item, out_dir)
        await page.evaluate("t => window.seek(t)", item["seconds"] - 0.4)
        shot = Image.open(BytesIO(await page.screenshot(type="jpeg", quality=85)))
        if found is not None:
            words, small = await page.evaluate(READABLE)
            found.append((words, small, measure.occupied(np.asarray(shot.convert("L").resize((320, 180))))))
        shots.append(shot.resize((640, 360)))
        await page.close()
    return shots


def preview(plan: dict, first: int, count: int) -> bytes:
    """One picture of how each chosen scene looks when everything has appeared."""
    chosen = plan["scenes"][first - 1: first - 1 + count]
    if not chosen:
        raise ValueError(f"There are only {len(plan['scenes'])} scenes")
    shots = _browser(_stills, chosen, project_dir(plan["video"]))
    return media.sheet(shots, [f"{s['id']} {s['visual']}" for s in chosen], 2, 640)


async def _handover(browser, plan: dict, out_dir: Path) -> None:
    """Give every scene a picture of how the one before it ended, so it can transition out of it."""
    drawn_by_hand = not plan["input_scenes"]  # hand-written shots make their own hand-overs with window.PREV
    for i, item in enumerate(plan["scenes"]):
        if i:
            before = plan["scenes"][i - 1]
            page, _ = await _open(browser, before, out_dir)
            await page.evaluate("t => window.seek(t)", before["seconds"] - 1 / FPS)
            await page.evaluate("document.getElementById('cap').style.display = 'none'")
            shot = out_dir / "work" / f"{before['id']}.end.jpg"
            await page.screenshot(path=str(shot), type="jpeg", quality=92)
            await page.close()
            item["page"]["prev"] = shot.as_uri()
            if not drawn_by_hand:
                item["page"].setdefault("transition", "dissolve")


STALL = 90  # seconds one frame may take before the render is given up


def _workers() -> int:
    """Each worker is a browser page plus an encoder, about 450 MB. Keep 1 GB free for everything else."""
    try:
        free = next(int(line.split()[1]) for line in open("/proc/meminfo") if line.startswith("MemAvailable")) // 1024
    except (OSError, StopIteration):
        return 2
    return max(1, min(2, (free - 1000) // 450))


async def _frame(page, at: float) -> bytes:
    await page.evaluate("t => window.seek(t)", at)
    return await page.screenshot(type="jpeg", quality=92)


async def _record(browser, plan: dict, out_dir: Path, progress) -> list[Path]:
    """Draw every frame. Long scenes are split so all workers draw, whatever the number of scenes."""
    workers = _workers()
    gate = asyncio.Semaphore(workers)
    progress(f"using {workers} worker(s)")
    progress("preparing transitions")
    await _handover(browser, plan, out_dir)
    total, done = sum(s["frames"] for s in plan["scenes"]), [0]
    size = max(FPS * 4, math.ceil(total / (workers * 2)))
    pieces = [(item, k, first, min(first + size, item["frames"]))
              for item in plan["scenes"] for k, first in enumerate(range(0, item["frames"], size))]
    progress(f"drawn 0/{total} frames")

    async def one(item: dict, k: int, first: int, last: int) -> Path:
        out = out_dir / "work" / f"{item['id']}.{k:02d}.mp4"
        async with gate:
            page, _ = await _open(browser, item, out_dir)
            part = out.with_suffix(".part.mp4")
            encoder = subprocess.Popen(
                [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate",
                 str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt",
                 "yuv420p", "-threads", "2", str(part)], stdin=subprocess.PIPE)
            try:
                for n in range(first, last):
                    try:
                        shot = await asyncio.wait_for(_frame(page, n / FPS), STALL)
                    except asyncio.TimeoutError:
                        raise RuntimeError(f"{item['id']}: the frame at {n / FPS:.1f}s took over {STALL}s. The computer "
                                           "is probably out of memory; close other programs and render again") from None
                    await asyncio.to_thread(encoder.stdin.write, shot)
                    done[0] += 1
                    if done[0] % FPS == 0 or done[0] == total:
                        progress(f"drawn {done[0]}/{total} frames")
            finally:
                encoder.stdin.close()
                code = await asyncio.to_thread(encoder.wait)
                await page.close()
            if code:
                raise RuntimeError(f"Encoding {item['id']} failed")
            part.rename(out)
        return out

    return await asyncio.gather(*(one(*piece) for piece in pieces))


# ---------- sound ----------

def music_bed(seconds: float, rate: int = 24000) -> np.ndarray:
    """A quiet original pad with a soft pulse, generated here so there is nothing to license."""
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (130.81, 196.0, 329.63), (196.0, 246.94, 293.66)]
    bar, total = 4.8, int(seconds * rate)
    out = np.zeros(total, dtype=np.float32)
    n = int(bar * rate)
    t = np.arange(n) / rate
    envelope = np.minimum(1, np.minimum(t / 0.9, (bar - t) / 0.9))
    loops = []
    for chord in chords:
        pad = sum(np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * 1.003 * t) for f in chord) / 4
        pluck = np.zeros(n)
        for k in range(8):
            at = int(k * 0.6 * rate)
            length = min(int(0.5 * rate), n - at)
            x = t[:length]
            pluck[at:at + length] += np.sin(2 * np.pi * chord[k % 3] * 2 * x) * np.exp(-x * 9) * np.minimum(1, x / 0.008)
        loops.append(((pad + 0.5 * pluck) * envelope).astype(np.float32))
    for i in range(math.ceil(total / n)):
        piece = loops[i % 4][: total - i * n]
        out[i * n:i * n + len(piece)] = piece
    fade = min(total, rate * 2)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out


def soundtrack(plan: dict, path: Path) -> None:
    rate = 24000
    total = int(sum(s["frames"] for s in plan["scenes"]) / FPS * rate)
    speech = np.zeros(total + rate, dtype=np.float32)
    for scene in plan["scenes"]:
        if scene["wav"]:
            data, got = voice.load(Path(scene["wav"]))
            if got != rate:
                raise ValueError(f"Unexpected voice sample rate {got}")
            at = int((scene["start"] + LEAD) * rate)
            speech[at:at + len(data)] += data
    speech = speech[:total]
    if plan["music"]:
        # Ducked under the voice, up a little in the pauses.
        window = int(0.4 * rate)
        loud = np.convolve(np.abs(speech), np.ones(window) / window, mode="same") if total < 200 * rate else \
            np.repeat(np.abs(speech[: total // 240 * 240]).reshape(-1, 240).mean(1), 240)
        loud = np.pad(loud, (0, total - len(loud)))[:total]
        step = loud[::240]
        smooth = np.convolve((step > 0.008).astype(np.float32), np.ones(60) / 60, mode="same")
        gain = np.repeat(0.075 - 0.05 * np.clip(smooth * 1.6, 0, 1), 240)[:total]
        gain = np.pad(gain, (0, total - len(gain)), mode="edge")
        speech = speech + music_bed(total / rate, rate) * gain
    sf.write(path, speech, rate)


def render(video: str, plan: dict, progress) -> str:
    out_dir = project_dir(video)
    work = out_dir / "work"
    work.mkdir(exist_ok=True)
    log, began, report = work / "render.log", time.time(), progress
    log.write_text("")

    def progress(step: str) -> None:
        with log.open("a") as out:
            out.write(f"{time.strftime('%H:%M:%S')} +{time.time() - began:.0f}s {step}\n")
        report(step)

    parts = _browser(_record, plan, out_dir, progress)
    progress("joining scenes and audio")
    listing = work / "concat.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts))
    audio = work / "soundtrack.wav"
    soundtrack(plan, audio)
    final, part = out_dir / "final.mp4", work / "final.part.mp4"
    media.ffmpeg("-f", "concat", "-safe", "0", "-i", str(listing), "-i", str(audio),
                 "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                 "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                 "-movflags", "+faststart", str(part))
    shutil.move(part, final)
    write_srt(plan, final.with_suffix(".srt"))
    return str(final)
