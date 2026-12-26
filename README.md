# stylecast

**Give your coding agent a topic and a video whose style you like. Get a narrated, animated explainer.**

![A video about RAG made with stylecast](docs/demo.gif)

A Claude Code plugin. You give it a topic, and optionally a video whose style you like. You get a
narrated, animated explainer with subtitles. It can also turn a silent screen recording into a narrated demo.

## How it works

### The problem

A coding agent cannot watch a video. Given a few scattered screenshots, it can tell what a video
*shows*, but not how things *move*. It then guesses the movement, and the result looks like slides.

### The idea: read the video like a comic

A model can read pictures in order. So the video is cut into frames, and the frames are laid out on
pages, left to right and top to bottom, each stamped with its time, 30 to a page.

This is one real page: 3 seconds of video at 10 frames per second. Read it like a comic and you can see
the first card grow and light up, its description fade in, and dots flow along the line.

![One comic page: 30 frames covering 3 seconds](docs/comic-page.jpg)

### Two readings, then code

```mermaid
flowchart TD
    A[Reference video] --> B["Story pass: 1 frame a second<br/>one page = 30 seconds"]
    B --> C["Motion pass: 10 frames a second<br/>only where the picture changes"]
    C --> D[Agent writes each animation as code]
    D --> E[Compare reference and result frame by frame]
    E -->|something differs| D
    E -->|close enough| F[Add voice and music, then render]
```

1. **Story pass.** What appears, in what order, which colours and layouts, how long each shot lasts.
2. **Motion pass.** What moves, from where to where, how fast, and how one shot becomes the next. Only
   the stretches that change are read this closely, which keeps the cost down.
3. **Write.** The agent recreates the movement as HTML, CSS, SVG and JavaScript, not as generated video.
   Text stays sharp and exact, and any line can be changed.
4. **Compare.** Reference and result frames are placed on alternate rows at the same moments. The agent
   fixes what differs.

### Reuse first, write when needed

Writing animation costs money every time, so the plugin ships with 16 ready-made animations.

| Your situation | What the agent does |
|---|---|
| No reference video | Builds the video from the library |
| The reference moves like a library animation | Reuses it with your content |
| It is close but different | Takes the library code and adapts it |
| Nothing like it | Writes a new animation |

A good new animation can be saved and reused in later videos.

### From topic to finished video

1. **Plan the lesson:** which concepts, in which order, with one running example.
2. **Storyboard:** each scene gets narration, a picture and cue phrases.
3. **Voice:** speech is generated on your computer, and items appear as their words are spoken. Captions are
   saved as a subtitle file beside the video.
4. **Render:** a headless browser draws every frame at an exact time, at 1080p and 30 frames a second.
5. **Check:** the video is transcribed and compared with the script, and the agent looks at frames.

The skills tell the agent how to do these steps. A bundled MCP server does the video work.

### What to expect

It makes motion graphics, not filmed or photo-real footage, and the result is simpler than a studio's.
The 14 minute video at the top cost about $3.23 with Claude Sonnet 5.6 at API prices and took 51 minutes
on an 8 core machine. Listen to it once before you publish: the voice can mispronounce acronyms.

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
connect that first time, start Claude Code once with `MCP_TIMEOUT=300000 claude` so the download can finish. See [what it downloads and sends](plugins/stylecast/README.md#what-it-downloads-and-sends).

How it works, the animation library, costs and limits: [plugin README](plugins/stylecast/README.md).

MIT licence.
