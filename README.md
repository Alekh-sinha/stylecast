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
pages, left to right and top to bottom, each stamped with its time, 30 to a page. Under each frame are
the words the voice says at that moment.

This is one real page from a promo made with the plugin: 10 seconds at 3 frames per second. Read it like
a comic. The pictures show what moves, and the words show whether it moves when the voice says it.

![One comic page: 30 frames covering 10 seconds, with the spoken words under each](docs/comic-page.jpg)

The agent reads a reference video this way, and reviews its own video this way.

### Teach the reasoning, not a layout

Fixed rules such as "title on top, three cards below" make every video look the same. So the skills explain
why a choice works and leave the choice to the agent. For each scene it asks:

- What should the viewer understand or feel here?
- What are several ways to show that, and which fits best, and why?
- How does this scene grow out of the one before and lead into the next?
- With the sound off, does the picture still say it?

The skill works through two examples, each marked as one scene of a video that would have many. The same
questions guide the review: the agent looks at its own frames as someone who has not read the script, and
corrects what does not come across.

### Plan first, you approve

For a new video the agent asks whether you want a visual story or animated slides, then shows what will be
said and what will be on screen, scene by scene. Nothing is built until you approve. After delivery, give
feedback in your own words; if the fix changes the story, you see the new plan first.

```mermaid
flowchart TD
    A[Topic, and a reference if you have one] --> B[Agent asks: visual story or slides]
    B --> C["Plan: voice and picture, scene by scene"]
    C -->|you ask for changes| C
    C -->|you approve| D[Voice, animation, render]
    D --> E["Review comic pages: does it come across?"]
    E -->|no| D
    E -->|yes| F[You watch and give feedback]
    F -->|small fix| D
    F -->|story or script changes| C
```

### Copying a reference's motion

When you ask to recreate a reference itself, the agent reads it twice and compares:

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
| No reference video | Uses the library, and writes new code where the idea needs it |
| The reference moves like a library animation | Reuses it with your content |
| It is close but different | Takes the library code and adapts it |
| Nothing like it | Writes a new animation |

A good new animation can be saved and reused in later videos.

### From topic to finished video

1. **Plan and approve:** the story, scene by scene, as above.
2. **Storyboard:** each scene gets narration, a picture and cue phrases.
3. **Voice:** speech is generated on your computer, and items appear as their words are spoken. Captions are
   saved as a subtitle file beside the video.
4. **Render:** a headless browser draws every frame at an exact time, at 1080p and 30 frames a second.
5. **Check:** the video is transcribed and compared with the script, and the agent reads its comic pages.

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
