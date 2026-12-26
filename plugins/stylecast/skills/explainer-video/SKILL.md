---
name: explainer-video
description: Make a narrated, animated explainer video on any topic (motion graphics, diagrams, maths, subtitles, music) with the stylecast MCP tools. Use when asked for an explainer, a tutorial video, or a video "like" a motion-graphics reference, without screen footage.
---

# Animated explainer video

You write the storyboard; the tools draw, voice, caption and score it. Captions go to a subtitle file, not onto
the picture. Animations come ready-made from the
library; you write animation code only when a scene needs a look or movement the library does not have.
Tools: `save_storyboard` (its description lists every visual and its fields), `preview_scenes`, `story_pages`,
`list_animations`, `get_animation`, `save_animation`, `comic_pages`, `motion_moments`, `preview_shots`, `compare_frames`,
`start_render`, `render_status`, `check_video`, `review_frames`, `review_timeline`.

## Teach like a very good teacher

Plan the learning before the pictures.

- Name the viewer and what they can do afterwards. Write the concept list in dependency order: nothing is used before it has been introduced.
- Carry one running example (one product, one user question, one failure) through the whole video.
- For each concept: the problem that forces it, then the intuition, then the mechanism, then the maths or code, then what goes wrong with it in production. Name the term only after the idea is understood.
- Open each chapter by saying what is still unsolved; close it with a one-line recap. Now and then ask a question, leave a second, and answer it.
- One new idea per scene. Short spoken sentences. Say what to look at on screen.
- For engineers, give the number, the default, the symptom and the fix, and check facts against sources.

## One thing to look at, always moving forward

The viewer is listening. The screen shows what the voice is talking about; it is not a second script to read.

- **One evolving picture per idea or chapter, not a row of slides.** Build it up: the thing already on screen
  moves, splits, fills or gets a new neighbour as the voice goes on. Something new every 3 to 6 seconds.
- **One thing to read at a time.** The new item is bright; what has been explained fades back (opacity about
  0.3) or leaves. Aim for at most 15 to 20 bright words on screen. Labels of one to four words, never the
  narration's sentences. Picture first: a shape, a cut, a movement, a count; then its label.
- Code, a formula or a table stays whole so it can be followed, with only the current line lit.
- **Connected:** when the next scene continues the same picture, start it in the exact state the last one
  ended (same positions, colours, sizes), then change it. Scenes dissolve into each other by default.
- **One background** for the whole video (dark by default). Library animations with `light` must all agree.
- Leave air: after a question or a hard idea, end the sentence and let the next beat wait about a second.
- A card per idea, side by side, filled with sentences, is a slide. Do not build that. If the library only
  offers that for your idea, write a `custom` scene.

## Decide where the look comes from

**No reference video: the library is the default look, and you must use it.** Call `list_animations` first and
build the video from those animations. Use a typed visual (formula, vectors, hnsw, chunks, table, code, ...)
where numbers must be computed or exact, and write your own code only where neither can show the idea.

**The user gave a reference video: its style leads.** Study it before planning (at most 5 minutes of it in
total; ask which part if it is longer):

1. `comic_pages(reference, start, end, fps=1)`: pages of frames read in order, like a comic. Note colours,
   layouts, how much text is on screen, how chapters open and how long a shot lasts.
2. `comic_pages(..., fps=10)` where things move (`motion_moments` finds those stretches): what moves, from
   where to where, how fast, and how one shot hands over to the next.
3. List its movements and compare them with `list_animations`. Then, for each scene of your video:
   - a library animation moves the same way and fits the look: reuse it;
   - close, but colours, layout or movement differ: `get_animation`, adapt the code, use it as a `custom` scene;
   - nothing like it: write a `custom` scene from scratch (rules under `save_shot` and `save_animation`).
4. `compare_frames` the finished scenes against the reference moments they borrow from.

Match its motion and feel, never its brand, wording, logos or people. Say what you could not reproduce
(filmed people, presenters, its music). If the user wants the reference itself recreated shot by shot,
follow the copy-motion skill instead.

## Choose how each scene is drawn

1. **Show the idea happening** where you can: `{"visual":"animation","name":...,"params":{...},"cues":[...]}`.
   `get_animation` shows an animation's parameters and an example. Give every parameter your own content.
2. Tables and card grids (`big-board`, `table`, `cards`) are the weakest scenes: they look like slides. Keep
   them to about one scene in six, and prefer a picture of the mechanism.
3. If a new animation is reusable, keep it with `save_animation`, so later videos cost less.

Do not use the same animation more than a few times; change its content, or draw something new. Cue the
appearances so the picture moves when the words are said, and never leave the screen waiting on an empty
layout. Check every coded scene with `preview_scenes` and, for movement, `preview_shots`.

## Structure
- each chapter opens with a short numbered title (`chapter-number-card`);
- the voice runs in passages of 20 to 40 seconds (about 50 to 100 words) per scene, with a cue for a change
  every 3 to 6 seconds; a new scene only when the picture really has to change;
- little text on screen: the voice explains, the picture shows;
- open with the pain before naming the solution, close with a recap.

## Writing the script
- Plan the chapters first, against what the audience must be able to DO afterwards.
- Every mechanism gets a picture and a worked example with numbers. "Why it works" beats "what it is".
- Teach trade-offs and failure cases, not only the happy path. Say when not to use a thing.
- Spoken style: short sentences, plain words. Write symbols as they are said ("cosine of theta",
  "order log n"), since the voice reads the text literally.
- `cues` tie each appearing item to the words that introduce it. Use them on scenes with two or more
  items; each cue is an exact phrase of that scene's narration.

- The voice mispronounces acronyms and symbols (IVF can come out as "if"). In narration, write them as they should be heard ("I V F", "H N S W", "top k"); on screen keep the normal spelling.

## Accuracy
The video will be trusted, so check it before rendering. Verify anything version-specific, numeric or
attributed (algorithm details, default parameters, paper claims) with web search if you have it;
otherwise leave the number out. Present figures you choose for illustration as examples. The `vectors`,
`hnsw` and `chunks` visuals compute their own numbers: make the narration agree with what
`preview_scenes` shows, not with what you expected.

## Workflow
1. `save_storyboard` with all scenes. Fix every warning.
2. `story_pages`, every page: each frame has the words spoken during it written underneath. For each one ask:
   is the picture showing what is being said at that moment; is there only one thing to read; does it grow
   out of the frame before? Fix the cues or the picture where not. After rendering, `comic_pages(final.mp4,
   fps=10, words=True)` over any stretch that moves or looked doubtful.
3. `preview_scenes` over ALL scenes (6 at a time). Fix overlaps, tiny or cut text, misleading
   diagrams, and narration that disagrees with the picture. Save again and re-preview what changed.
4. `start_render`, then `render_status` until done (about two minutes of work per minute of video).
5. `check_video`; then `review_timeline` over a few stretches, including a diagram scene.
6. Report: path, length, chapters, what you verified and how, what you did not, and that a person
   should listen to the voice and watch once before publishing.
