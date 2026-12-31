# stylecast

A Claude Code plugin that makes videos. The skills tell the agent how to work; a bundled MCP server does
everything that touches video: reading frames, drawing, voice, subtitles, music, rendering and checking.

| You give | You ask | You get |
|---|---|---|
| A reference video and a topic | "Make a video teaching X in the style of this video" | A new video on X with similar pacing, look and movement |
| Only a topic | "Make an explainer on X" | A plan to approve, then a video using library or new animations |
| A reference video | "Recreate the first 30 seconds of this animation" | A shot-by-shot copy of the motion, with invented names |
| A silent screen recording | "Edit demo.mp4 into a two minute narrated demo" | A trimmed, narrated demo with subtitles |

Output goes to `<name>_edit/`. Your recording and reference are never changed.

## Install

Needs [Claude Code](https://claude.com/claude-code), [uv](https://docs.astral.sh/uv/) and Python 3.12 or 3.13.

```bash
claude plugin marketplace add Alekh-sinha/stylecast
```

```bash
claude plugin install stylecast@stylecast
```

Start a new Claude Code session, then ask for a video, for example:

> Make a 3 minute video explaining database indexing for backend engineers, in the style of reference.mp4.

The first run downloads the Python packages, voice and speech models and a headless browser
(under 1 GB in total), so it is slow. If the `stylecast` server fails to
connect that first time, start Claude Code once with `MCP_TIMEOUT=300000 claude` so the download can finish. See "What it downloads and sends" below.

## Plan, approve, then build

For a new video the agent asks whether you want a visual story or animated slides, and calls `propose_plan`
to show the voice-over and the picture for each scene. It builds only after you approve. Later feedback is
applied to the part that failed; a change to the story or script is shown as a new plan first.

The skills explain the reasoning behind a scene (what the viewer should understand, several ways to show
it, how it connects to its neighbours, whether it works with the sound off) rather than fixing layouts, so
different topics get different videos.

## How it reads a video: comic pages

A model cannot watch a video, but it can read a comic. The reference is laid out as pages of frames in
reading order, 30 to a page, each stamped with its time, with the spoken words under each frame on request.

1. **Story pass, 1 frame per second.** One page is 30 seconds. The agent learns what appears, in what
   order, the colours, layouts and how long shots last.
2. **Motion pass, 10 frames per second.** One page is 3 seconds. Read only where the picture changes
   (`motion_moments` finds those places by comparing frames), so the agent sees what moves, from where,
   how fast and how one shot becomes the next.
3. **Write.** The agent writes animation code in HTML, CSS, SVG and JavaScript.
4. **Compare.** `compare_frames` puts reference and result frames on alternate rows at the same moments.
   The agent fixes what differs and compares again.

Without step 2 the movement is guessed, and the result looks like slides.

## Reuse or write: where the animation comes from

```
Is there a reference video?
 |- no  -> use the library; write new code where the idea needs it
 '- yes -> read it as comic pages, then per scene:
            same movement in the library  -> reuse it
            close but different           -> take its code and adapt it
            nothing like it               -> write new code
```

The library is a starting point, never a limit. A new animation that is worth keeping is saved with
`save_animation` to `~/.stylecast/library/` (change with `STYLECAST_LIBRARY`) and is offered in
later videos. To share one with everybody, copy its `.html` and `.json` into `server/library/`.

## Animation library

| Animation | What it shows |
|---|---|
| `before-after-metrics` | A wipe turns the "before" state into the "after" state while metrics count from old to new values; use to show the effect of a change. |
| `big-board` | Large readable rows (table) or cards that fill the frame, revealed one by one; use for comparisons, checklists, steps and tables. |
| `chapter-number-card` | Chapter opener: a huge gradient number in spinning arcs, kicker, title, subtitle and topic chips that pop in per cue; use to start each section. |
| `code-walkthrough` | Code types itself into an editor, then line ranges light up one per cue with a note beside them; use to explain a function or config (up to about 30 lines). |
| `dashboard-assemble` | Panels with live charts fly in from all sides and assemble into a dashboard per cue; use for monitoring, metrics or an overview of a product (2-8 panels). |
| `doc-chunking` | A document is scanned and breaks into overlapping chunks that fly out as cards, the shared overlap marked; use to show splitting text for retrieval or any batching. |
| `embed-nearest` | Chunks turn into points in a vector space, a query flies in and links its k nearest neighbours with scores; use to show embeddings, similarity search or clustering. |
| `kinetic-headline` | Large kinetic type: 1-4 lines whose words fly in per cue with accent words, over scrolling outline words; use for a key claim or question. |
| `layer-flythrough` | A deep 3D stack of app windows flies in and the camera travels through it, lifting one layer per cue with its explanation; use for architecture layers or levels (3-8). |
| `orbit-hub` | Items pop in around a rotating dotted sphere with links carrying pulses; use for parts, sources, users or causes around one central idea (2-10 items). |
| `pipeline-follow` | Data packets stream through a pipeline while the camera follows, lighting one stage per cue with its detail, then (up to 5 stages) pulls back to the whole; use for any multi-step flow (3-8). |
| `rank-reorder` | A ranked list gets new scores and its rows fly into their new order, marking the top k; use for reranking, score fusion or reprioritising (3-8 items). |
| `reveal-cta` | A logo or icon assembles from shards, the name and tagline wipe in, then a button gets clicked and the link types; use to introduce a tool or to close with a call to action. |
| `tilted-screen-popout` | A tilted app screen flies in, then one panel pops forward and fills with details per cue; use to show a UI, a trace viewer or a log with one thing that matters. |
| `trace-failure-fix` | A request is traced stage by stage with green checks until the broken stage turns red, then the fix is applied and the re-run goes green; use for debugging stories (3-7 stages). |
| `zoom-into-component` | Shows a whole system with traffic flowing, then the camera dives into one component and reveals its inner parts per cue; use to go from architecture to detail. |

Each is a self-contained page that takes its content from `PARAMS`, its appearance moments from `TIMES`
(taken from the words of the narration) and its length from `DUR`.

## Pipeline

1. **Storyboard.** A list of scenes: narration, a picture (library, custom code or a typed visual such as
   formulas, vector and HNSW search, chunking, graphs, trees, code) and cue phrases.
2. **Voice and timing.** Speech is generated per scene, and the voice model reports when each word is said.
   Items appear on those words.
3. **Render.** Headless Chromium draws every frame at an exact time (`seek(t)`), so motion is smooth at
   30 fps and the same every run. 1920x1080, with generated background music. Captions go to `final.srt` beside the video (ask for burned-in
   captions if you want them on the picture). Each scene dissolves out of the one before.
4. **Review.** The agent reads the storyboard as a comic, one frame per beat with the words said during it
   underneath, and is warned about too many words on screen, long still stretches and background flips. These are places
   to look, not verdicts.
5. **Check.** The video is transcribed again and compared with the script; loudness and caption timing are
   measured; the agent looks at frames.

For screen recordings the steps are: analyse and view frames, plan cuts, zooms and narration, render, check.

## Writing your own animation

`window.draw = t => { ... }` draws the picture at `t` seconds on a 1280x720 page. Helpers: `clamp`, `lerp`,
`tween`, `ease`, `random(seed)`, `esc`. CSS animations are also moved to the right time. Keep the bottom
70 px free in case captions are burned in. Nothing may be loaded from the network.

## Measured cost

Claude Sonnet 5.6 at API list prices, one run each, so treat them as examples:

| Job | Cost | Time on an 8 core, 3 GB machine |
|---|---|---|
| 30 second copy of a reference, no library | $1.08 | 7 min |
| Building 15 library animations (already done) | $1.81 | 8 min |
| 14 minute explainer using the library | $3.23 | 51 min |

## Limits

- Motion graphics only: no filmed people, photo-real scenes or presenters.
- A similar style, not the same quality as a studio. Detail, depth and 3D are simpler.
- Do not copy another brand, logo, wording or artwork. Use a reference for motion and feel, and check you
  have the right to publish anything closely modelled on it.
- One English synthetic voice family. It can mispronounce acronyms; listen before publishing, and ask the agent to
  correct a word with `pronounce` (the captions keep the normal spelling).
- The automatic check does not hear tone or judge facts. Watch the whole video once.
- Developed and tested on Linux (WSL2). macOS and Windows are untested.

## What it downloads and sends

- Python packages from PyPI on first start.
- On first use: the Kokoro voice model (about 355 MB, from the kokoro-onnx GitHub releases), the Whisper
  `base.en` model (about 150 MB, from Hugging Face) and headless Chromium (about 130 MB). On Linux,
  Chromium may also need system libraries: `uvx playwright install-deps chromium`.
- Voice, transcription and rendering run on your computer. The server does not upload your video. Frames
  the agent looks at are sent to the model provider as part of the conversation.

## Other agents

Run `server/server.py` as a stdio MCP server and give the agent the files in `skills/` as instructions.
Tested with Claude Code only.

## Licence and third-party notes

MIT (`LICENSE`). Fonts: Poppins, SIL Open Font License (`server/stage/fonts/OFL.txt`). ffmpeg comes from the
`imageio-ffmpeg` package. Kokoro pronunciation uses `espeak-ng` and `phonemizer`, which are GPL licensed.
