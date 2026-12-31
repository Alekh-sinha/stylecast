"""MCP server for making videos: editing screen recordings and animating explainers."""

from __future__ import annotations

import asyncio
import functools
import sys
import threading
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError

import checks
import explain
import library
import measure
import media
import plan as planning
import proposal
import render
import shots
import timeline
import voice

mcp = MCPServer("stylecast", instructions="Edit screen recordings (analyze, view frames, save_plan) or make new animated videos (explainers, promos) "
                "(ask slides or visual story, propose_plan, wait for approval, save_storyboard, preview_scenes), also when a reference shows the style; only when asked to recreate a reference itself, copy its motion "
                "with your own code (comic_pages, save_shot, compare_frames); all then render and check. "
                "For explainers try the ready-made animations (list_animations) first; write new animation "
                "code where they do not show the idea or the reference video looks or moves differently.")
_jobs: dict[str, dict] = {}
_info: dict[str, dict] = {}
_heard: dict[tuple, list] = {}


def tool(**options):
    """Register a tool whose failures say what went wrong, so the caller can act on it."""
    def register(fn):
        @functools.wraps(fn)
        def run(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception as error:
                traceback.print_exc(file=sys.stderr)
                raise ToolError(f"{type(error).__name__}: {str(error)[-1500:]}") from error
        return mcp.tool(**options)(run)
    return register


def _probe(video: str) -> dict:
    key = f"{Path(video).resolve()}|{Path(video).stat().st_mtime if Path(video).exists() else 0}"
    if key not in _info:
        _info[key] = media.probe(video)
    return _info[key]


@tool()
def analyze_video(video: str) -> dict:
    """Size, length, whether the audio is silent, when the screen changes and when nothing moves."""
    return {**_probe(video), **media.activity(video), "voices": voice.voices()}


@tool(structured_output=False)
def view_frames(video: str, start: float = 0, end: float | None = None, count: int = 9,
                times: list[float] | None = None, crop: list[int] | None = None,
                columns: int = 3, tile_width: int = 640) -> list:
    """Contact sheet of frames. Give `times`, or `start`, `end` and `count` (max 16).

    `crop` is [x, y, width, height] in source pixels, to read small text or choose a zoom.
    Use a large tile_width with columns=1 when you need exact pixel positions.
    """
    duration = media.probe_duration(video)
    if not times:
        end = duration if end is None else end
        count = max(1, min(count, 16))
        times = [start + (i + 0.5) * (end - start) / count for i in range(count)]
    times = times[:16]
    images = media.grab(video, times)
    width, height = images[0].size
    if crop:
        x, y, w, h = crop
        images = [im.crop((x, y, x + w, y + h)) for im in images]
    note = f"Source is {width}x{height}. Frames at seconds: {[round(t, 1) for t in times]}"
    if crop:
        note += f". Cropped to {crop}"
    tile_width = max(240, min(tile_width, 1920))
    return [note, Image(data=media.sheet(images, [media.clock(t) for t in times], columns, tile_width),
                        format="jpeg")]


@tool()
def save_plan(video: str, scenes: list[dict], voice_name: str = "af_heart", voice_speed: float = 1.0,
              burn_captions: bool = False, pronounce: dict[str, str] | None = None) -> dict:
    """Save the edit plan, generate the narration and return timings. Also writes storyboard.md.

    Each scene is either
      {"kind":"clip","source_start":s,"source_end":s,"narration":str,"label":str,
       "zoom":[x,y,w,h],"highlight":[x,y,w,h],"min_seconds":n}
    or
      {"kind":"card","title":str,"bullets":[str],"narration":str,"min_seconds":n}
    A clip comes from `video` unless it has its own "video": another recording (a file name beside
    the main one, or a full path). Its times and boxes then refer to that recording.
    Only source times and narration/title are required. Boxes are in source pixels.
    Scene length follows the narration; the source range is sped up to fit, or its last frame held.
    `pronounce` fixes words the voice misreads, e.g. {"nginx": "engine x"}; see save_storyboard.
    Set source_end equal to source_start for a still. Scenes can be in any order.
    """
    p = planning.build(video, _probe(video), scenes, voice_name, voice_speed, burn_captions, pronounce)
    return {
        "total_seconds": p["seconds"],
        "scenes": [{"id": s["id"], "start": s["start"], "seconds": s["seconds"], "speed": s.get("speed")}
                   for s in p["scenes"]],
        "warnings": p["warnings"],
        "storyboard": str(planning.project_dir(video) / "storyboard.md"),
    }


@tool()
def get_plan(video: str) -> dict:
    """The saved scenes (as you gave them) with voice settings and total length."""
    p = planning.load_plan(video)
    return {k: p[k] for k in ("input_scenes", "voice", "voice_speed", "pronounce", "seconds", "warnings") if k in p}


@tool(structured_output=False)
def propose_plan(video: str, format: str, style: str, rows: list[dict], sketches: list[dict]) -> list:
    """The plan the user approves BEFORE an explainer is built. Writes proposal.md and sketches.jpg.

    `format`: the user's choice, "visual_story" (people and objects act out what is heard; text only for the
    point to stress) or "slides" (titles, points and diagrams that build up). Ask the user; never assume.
    `style`: one or two sentences (look, look, pace, what was taken from a reference).
    `rows`: one per spoken sentence: {"say": the sentence, "see": what appears and moves, "text": the few
    words on screen or ""}. `sketches`: 2 to 6 still pictures of key moments, {"title", "code"}; code is a
    1280x720 HTML/SVG fragment like a custom scene, drawn as it will really look (same characters and colours).
    After this call show the user the table and the files, and wait for approval.
    """
    result, picture = proposal.propose(video, format, style, rows, sketches)
    return [str(result), Image(data=picture, format="jpeg")]


@tool()
def save_storyboard(video: str, scenes: list[dict], voice_name: str = "af_heart", voice_speed: float = 1.05,
                    music: bool = True, burn_captions: bool = False,
                    pronounce: dict[str, str] | None = None) -> dict:
    """Define an animated explainer video. `video` is the name to create, e.g. /work/topic.mp4
    (output goes to /work/topic_edit/final.mp4). Calling again replaces the storyboard; unchanged
    narration is not re-voiced.

    Every scene: {"visual": ..., "headline": str, "narration": spoken text, and optionally "kicker"
    (small section tag), "takeaway" (one-line pill shown late in the scene), "theme"
    (violet|blue|green|pink|amber|dark; carries on to later scenes), "cues" (list of exact
    narration phrases, one per appearing thing, in order; null to skip one)}.
    Write narration as it should read in the captions ("API", "ef_search"). `pronounce` says how the voice
    should speak a word it would misread, for the whole video: {"ef_search": "E-F search", "AWS": "A-W-S"} (hyphens, as a
    lone A is read "uh"). Keys are single words and case matters. Captions, cues and the pages you review keep
    the written form.
    In headline and text, *word* is shown in the accent colour.
    Captions are written to final.srt beside the video; burn_captions=True also draws them on the picture.
    Each scene dissolves out of the last frame of the one before ("transition": "cut" to stop that).
    The default theme is dark.

    visual and its fields ("appearing things" in brackets):
    title: number?, subtitle?  (chapter card, dark)
    statement: lines[1-3], icon?  [lines]  (large kinetic type)
    cards: items[2-6 of {icon?, title, text?}]  [items]
    flow: steps[2-6 of {icon?, title, text?}] or rows[1-2 of {label, steps}]  [steps]
    compare: columns[2-3 of {title, tone: good|bad|neutral, points[]}]  [columns]
    table: headers[], rows[[cell, ...]] up to 6 rows  [rows]
    checklist: rows[up to 6 of {problem, fix}]  [rows]
    formula: latex[1-2 LaTeX strings], notes[up to 3]  [formulas, then notes]
    vectors: vectors[{label, angle (degrees 0-90), length 0.1-1}], first is the query; cosine, dot
        and L2 are computed and tabled  [non-query vectors, then notes]
    bars: items[{label, value, display?}], notes?  [items, then notes]
    graph: nodes[{id, label, x 0-100, y 0-100}], edges[[from, to, label?]], highlight[node ids path],
        highlight_cue?, notes?  [notes]
    tree: root{label, children[]}, path[labels from root], highlight_cue?, notes?  [notes]
    hnsw: highlight_cue?, notes?  (layered graph with a real greedy search drawn)  [notes]
    chunks: text, chunk_size, overlap?, separators?, notes?  (really splits the text recursively;
        keep text under 600 characters)  [notes]
    code: code (up to 15 lines of 60 characters), highlight_lines?, highlight_cue?, notes?  [notes]
    animation: name (from list_animations), params{}, cues?  (a ready-made animation)
    custom: code, params?, cues?  (your own animation, same rules as save_shot; TIMES[i] is when cue i
        is spoken, DUR the scene length, PARAMS your params)
    icons: search database doc brain bolt shield graph tree warning check clock money chat code
        filter layers target gear lock split user
    """
    p = explain.build(video, scenes, voice_name, voice_speed, music, burn_captions, pronounce)
    return {"scenes": len(p["scenes"]), "minutes": round(p["seconds"] / 60, 1), "warnings": p["warnings"],
            "storyboard": str(planning.project_dir(video) / "storyboard.md")}


@tool(structured_output=False)
def preview_scenes(video: str, first_scene: int = 1, count: int = 4) -> list:
    """Show how storyboard scenes look once everything has appeared, without rendering the video.
    Check every scene this way for overlaps, cut-off text and wrong content before start_render."""
    p = planning.load_plan(video)
    return [Image(data=explain.preview(p, first_scene, max(1, min(count, 6))), format="jpeg")]


@tool(structured_output=False)
def story_pages(video: str, page: int = 1) -> list:
    """Review a saved storyboard or shots before rendering, as a comic: one frame per beat with the words
    spoken during it underneath. Read every page; fix what does not match, then save again."""
    note, image = shots.story_page(planning.load_plan(video), page)
    return [note, Image(data=image, format="jpeg")]


@tool()
def list_animations() -> list[str]:
    """Ready-made animations you can use in a storyboard scene or adapt: one line each."""
    return library.index()


@tool()
def get_animation(name: str) -> dict:
    """An animation's parameters, example and code, to use it well or adapt it into a new one."""
    return library.load(name)


@tool(structured_output=False)
def save_animation(name: str, description: str, params: dict, code: str, example_params: dict,
                   example_seconds: float = 8, example_times: list[float] | None = None) -> list:
    """Add a reusable animation to the library and see it as a comic page.

    Code rules are those of save_shot. Take all text, items and colours from PARAMS (escape text with
    esc()), take appearance moments from TIMES (fall back to sensible ones when empty) and the length
    from DUR, so it works with other content. `description` is one line saying what it shows and when
    to use it; `params` maps each field name to what it means.
    """
    meta = {"description": " ".join(description.split()), "params": params,
            "example": {"params": example_params, "seconds": example_seconds, "times": example_times or []}}
    note, image = shots.try_animation(code, example_params, example_seconds, example_times or [])
    path = library.store(name, meta, code)
    return [f"Saved {path}. {note}", Image(data=image, format="jpeg")]


@tool(structured_output=False)
def comic_pages(video: str, start: float = 0, end: float | None = None, fps: float = 1, page: int = 1,
                words: bool = False) -> list:
    """Read a video like a comic: 30 numbered frames per page. fps=1 shows the story; fps=10 (3s a page)
    shows how things move. words=True writes under each frame what is being said then. Ask for one page at a time."""
    note, image = shots.comic_page(video, start, end, fps, page, words)
    if words and fps >= 3:
        begin = start + (page - 1) * 30 / fps
        measure.mark_read(video, begin, min(begin + 30 / fps, media.probe_duration(video) if end is None else end))
    return [note, Image(data=image, format="jpeg")]


@tool()
def motion_moments(video: str, start: float = 0, end: float | None = None, length: float = 3.0,
                   most: int = 12) -> list[dict]:
    """The stretches of a video where the picture moves most; read these with comic_pages at fps=10."""
    return shots.motion_moments(video, start, end, length, most)


@tool()
def save_shot(video: str, number: int, seconds: float, code: str, narration: str = "",
              voice_name: str = "af_heart", voice_speed: float = 1.05, music: bool = True,
              burn_captions: bool = False, pronounce: dict[str, str] | None = None) -> dict:
    """Write one animated shot yourself. `video` is the name to create (output in <name>_edit/final.mp4).

    Shots play in number order; save 1 first. Saving a number again replaces that shot.
    `code` is an HTML fragment for a 1280x720 page: elements, <style>, inline <svg>, and a <script>
    that may define window.draw = t => {...} (t = seconds since the shot began). The same t must
    always give the same picture: no Math.random (use random(seed)), timers or requestAnimationFrame.
    CSS animations and element.animate() are fine: they are moved to t for you.
    Helpers: clamp, lerp, tween(t, start, duration, ease.out), ease.{linear,in,out,inOut,back,spring},
    random(seed). Font: Poppins 400-800. No network. window.PREV is an image of the previous shot's
    last frame (or null), for transitions out of it. `narration` is optional spoken text; its captions go to
    final.srt (burn_captions=True also draws them). `pronounce` is as in save_storyboard, for this shot.
    """
    return shots.save_shot(video, number, seconds, code, narration, voice_name, voice_speed, music, burn_captions,
                           pronounce)


@tool(structured_output=False)
def preview_shots(video: str, start: float = 0, seconds: float = 3, fps: float = 10) -> list:
    """Comic page of your own shots, without rendering. Times are on the whole video's timeline."""
    note, image = shots.preview(planning.load_plan(video), start, seconds, fps)
    return [note, Image(data=image, format="jpeg")]


@tool(structured_output=False)
def compare_frames(video: str, reference: str, reference_start: float, start: float = 0, seconds: float = 3,
                   fps: float = 6) -> list:
    """Your shots against the reference, frame for frame (at most 18 moments). `reference_start` is the
    reference time that matches second 0 of your video."""
    note, image = shots.compare(planning.load_plan(video), reference, reference_start, start, seconds, fps)
    return [note, Image(data=image, format="jpeg")]


@tool()
def start_render(video: str) -> dict:
    """Render the saved plan in the background. Poll render_status until state is done."""
    p = planning.load_plan(video)
    key = str(Path(video).resolve())
    if _jobs.get(key, {}).get("state") == "running":
        return _jobs[key]
    job = _jobs[key] = {"state": "running", "step": "starting"}

    def work() -> None:
        try:
            maker = explain if p.get("type") == "explainer" else render
            job["file"] = maker.render(video, p, lambda step: job.update(step=step))
            job["state"] = "done"
        except Exception as error:
            traceback.print_exc(file=sys.stderr)
            job.update(state="failed", error=str(error)[-1500:])

    threading.Thread(target=work, daemon=True).start()
    return job


@mcp.tool()
async def render_status(video: str, wait_seconds: int = 50) -> dict:
    """Wait up to wait_seconds (max 50) for the render, then report its state."""
    job = _jobs.get(str(Path(video).resolve()))
    if not job:
        return {"state": "none"}
    for _ in range(max(0, min(wait_seconds, 50))):
        if job["state"] != "running":
            break
        await asyncio.sleep(1)  # never block the server while waiting
    return job


@tool()
def check_video(video: str) -> dict:
    """Automatic review of the rendered video: length, audio levels, black sections, spoken words."""
    return checks.check(video, planning.load_plan(video))


@tool(structured_output=False)
def review_frames(video: str, first_scene: int = 1, count: int = 4) -> list:
    """For rendered scenes, show a frame near the start, middle and end next to the narration."""
    p = planning.load_plan(video)
    final = planning.project_dir(video) / "final.mp4"
    chosen = p["scenes"][first_scene - 1: first_scene - 1 + max(1, min(count, 5))]
    if not chosen:
        return [f"There are only {len(p['scenes'])} scenes"]
    times, labels, text = [], [], []
    for s in chosen:
        for fraction in (0.12, 0.5, 0.92):
            times.append(s["start"] + s["seconds"] * fraction)
            labels.append(f"{s['id']} {int(fraction * 100)}%")
        text.append(f"{s['id']} label={s['label']!r} narration={s['narration']!r}")
    return ["\n".join(text),
            Image(data=media.sheet(media.grab(str(final), times), labels, 3, 640), format="jpeg")]


@tool(structured_output=False)
def review_timeline(video: str, start: float = 0, seconds: float = 12) -> list:
    """One picture of `seconds` of the rendered video: frames, heard words, captions and scenes on a time axis.

    Use it to see whether the voice, captions and picture agree at the same moment.
    Call again with start advanced until the end.
    """
    p = planning.load_plan(video)
    final = planning.project_dir(video) / "final.mp4"
    if not final.exists():
        raise ValueError("Nothing rendered yet. Call start_render first.")
    key = (str(final), final.stat().st_mtime)
    if key not in _heard:
        _heard[key] = voice.transcribe(str(final))
    seconds = max(6.0, min(seconds, 20.0))
    end = min(start + seconds, p["seconds"])
    if start >= end:
        return [f"The video is {p['seconds']}s long"]
    note = f"{start:.1f}s to {end:.1f}s of {p['seconds']}s"
    return [note, Image(data=timeline.picture(str(final), p, _heard[key], start, end), format="jpeg")]


if __name__ == "__main__":
    mcp.run()
