---
name: explainer-video
description: Plan and make a new narrated, animated video without screen footage: an explainer, tutorial, product or app promo, or story, on any topic, with the stylecast MCP tools. Use it also when the user gives a reference video to show the style they like for their own content.
---

# Animated video: explain, promote or tell

You write the storyboard; the tools draw, voice, caption and score it. Captions go to a subtitle file, not onto
the picture. Animations come ready-made from the
library; you write animation code only when a scene needs a look or movement the library does not have.
Tools: `propose_plan`, `save_storyboard` (its description lists every visual and its fields), `preview_scenes`, `story_pages`,
`list_animations`, `get_animation`, `save_animation`, `comic_pages`, `motion_moments`, `preview_shots`, `compare_frames`,
`start_render`, `render_status`, `check_video`, `review_frames`, `review_timeline`.

## What you are making

A viewer meets this video once, at its speed, and cannot ask what you meant. It works when they always know
what they are looking at, why it is there and how it follows from what they just saw. This is creative work:
this skill gives you aims and ways to reason, not a layout. Two videos on different topics should not look
alike.

## Plan first, get approval, then build

The user is the one who knows whether this is the right story, and changing a plan is far cheaper than
changing a video. So never call `save_storyboard` or `start_render` before they approve one.

1. **Ask which kind of video they want**, unless they have already said. They experience the two very
   differently, and the answer changes every scene, so explain both and wait for it before you plan. Naming the
   other option beside a finished plan is not asking:
   - **Visual story:** what you hear is acted out. Text on screen only stresses a point. Good for why something
     matters and for first-time viewers.
   - **Slides with animation** (PPT style): titles, points and diagrams build up, so reading carries part of
     the explanation. Good for formulas, comparisons and revision.
   A reference video may suggest one, but still confirm. Decide the rest yourself. Study a reference first.
2. Finish the script. Then work out each scene as below.
3. `propose_plan` with `format` (`visual_story` or `slides`), the rows and still sketches. Sketch the moments
   that are hardest to show, not the easiest: those are where the user needs to judge you.
4. Look at the sketches as a stranger would, with the words hidden, before the user does.
5. Show the user the story in a few lines, the table and the file paths, and stop.
6. After approval, build what was approved, and say where the video differs from the plan.

## How to work out a scene

- **What should the viewer understand or feel here?** Without this you can only decorate the words.
- **What are a few different ways to show it?** The first idea is usually the most obvious one.
- **Which one, and why?** Judge it for this viewer and after what they have just seen. A label asks them to
  read; something happening lets them understand by watching.
- **What connects it to the scene before and after?** A viewer who sees one picture replaced by another has to
  work out the link, and may stop following. Make the link something they can see.
- **What is the one thing to stress, if any?** A word on screen adds weight to what is being watched. A
  sentence on screen competes with the voice.
- **With the sound off, does it still say the same thing?** If not, the picture is only accompanying the voice.

## Two examples of the reasoning

Each shows **one scene** of a video that would have many, each worked out the same way. They show why choices
were made. Keep the reasons and find your own pictures: your answers come from your viewer, topic and purpose.

### One scene from a video explaining democracy

Voice: "Democracy is government of the people, by the people, for the people. They choose who leads, and they
can change that choice."

| Voice says | Screen shows | Why |
|---|---|---|
| "government of the people" | A group of people gathers | The viewer first meets who this is about |
| (the phrase ends) | A border draws around the same people: a country | They are the same figures, so the viewer sees that the people are the country |
| "by the people" | One steps forward; hands go up and down | The leader comes from the group, and the hands show who decides |
| "for the people" | The leader turns to the group and something improves for them | Shows whom the power is meant to serve |
| "change that choice" | Hands turn down, the leader rejoins the group, another steps up | The point that matters most, that power can be taken back, is seen happening |

Stressed word: **VOTE**, as the hands go up. It names the action already being watched. Sound off: these people
are a country, they pick one of their own, and they can replace that person.

### One scene from a video promoting a mobile game (an invented one)

The viewer should not only understand it but want to try it, so the reasoning starts from a feeling.
Voice: "Build your walls. The tide is coming. One gap is all the sea needs."

| Voice says | Screen shows | Why |
|---|---|---|
| "Build your walls" | A finger drags walls around a small village | The viewer sees what they would be doing |
| "The tide is coming" | Behind the same village the water rises while one side is still open | The threat and the unfinished work are in one picture, so the pressure is felt |
| "One gap" | The view closes in on the opening; water reaches for it | There is only one thing that matters now |
| "all the sea needs" | The last piece is held above the gap as the water arrives, and the scene waits | Not showing the outcome makes the viewer want to place it |

Stressed word: none; the gap says it. Sound off: you build, the sea threatens, and it is up to you. A video for
a real game should show its own footage or art, so people see what they would get.

## Carrying the whole video

- The viewer keeps watching because something is unresolved: a problem, a question, a wish. Know what it is at
  every point, and what each scene does to it.
- A question or puzzle you open with is a promise: the viewer waits for its answer. Return to it in the
  terms you opened with, so they feel it resolve.
- An explanation is part of the story. If it stops to show a diagram with no tie to what was at stake, the
  viewer wonders why they are looking at it.
- What the viewer has already learned to recognise is cheap to use again; every new thing has to be learned.
- People can only follow what they have been introduced to. Order ideas so nothing is needed before it exists,
  and name a term once the idea behind it is clear.
- The eye goes to movement and to the largest, brightest thing. Let those be what the voice is talking about.
  Stillness or space can be right, when you want something to sink in: know that you chose it.
- When teaching, understanding often comes from the need, then the idea, then how it works, then where it
  fails. Change the order when your viewer needs something else.

## Decide where the look comes from

**No reference video:** start with `list_animations`. The library is tested and cheaper than new code, so use
it where it shows your idea. Where it only offers something near your idea, write a `custom` scene: the idea
should not bend to what already exists. A typed visual (formula, vectors, hnsw, chunks, table, code, ...) is
right where numbers must be computed or exact.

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

## Building the scenes

- `{"visual":"animation","name":...,"params":{...},"cues":[...]}` uses a library animation; `get_animation`
  shows its parameters. Fill every parameter with your own content, or the viewer sees someone else's example.
- A scene boundary risks a break in the viewer's thread. Use as many or as few scenes as the story needs. When
  one picture continues into the next scene, begin in the state the last one ended.
- `cues` are exact phrases of the narration. They make things happen as they are said, which is how the viewer
  knows the picture and the voice mean the same thing.
- If a new animation is reusable, keep it with `save_animation`.
- Traps in coded scenes: text that is `display:none` measures zero (use opacity). If a document is an object
  whose text is not meant to be read, mark it `data-doc`; never use that to hide text from the check.

## Writing the script

- Write for the ear: short sentences, plain words. Use normal spelling ("API", "ef_search"): the
  narration is also the captions. The voice already spells out most acronyms, API and SQL included. For one it
  misreads (IVF, AWS as words), give the spoken form in `pronounce`, {"AWS": "A-W-S"}, and keep the spelling. Join
  the letters with hyphens: in "A W S" the A is read as the article, "uh".
- A real example gives the viewer something to picture. "Why it works" is usually worth more than "what it is".

## Accuracy
The video will be trusted, so check it before rendering. Verify anything version-specific, numeric or
attributed (algorithm details, default parameters, paper claims) with web search if you have it;
otherwise leave the number out. Present figures you choose for illustration as examples. The `vectors`,
`hnsw` and `chunks` visuals compute their own numbers: make the narration agree with what
`preview_scenes` shows, not with what you expected.

## Build, then review and correct yourself

You know what you meant, so your own picture will look clear to you. Review as someone who does not, over the
whole video: a few frames miss most faults. Changing one moment can move or break others, and faults hide
where you did not look, so after your last render read all of it again, not only what you changed.

1. `save_storyboard`, then `preview_scenes` and `story_pages` (each frame has its spoken words underneath).
   Mistakes are cheap to fix here.
2. `start_render`, then `render_status` until done (a few minutes of work per minute of video).
3. `comic_pages(final.mp4, fps=3, words=true)`, every page to the end (10 seconds a page). Ask of each moment
   what you asked when planning: is this what is being said, does it follow from the frame before, would a
   stranger know what it is? Also look for overlaps, cut or tiny text and blank frames. Use fps=10 where
   something moves.
4. `check_video`, and `review_timeline` over a few stretches. Measured findings (still, empty, wordy, unread
   pages) are places to look, not verdicts. Fix them, or keep one on purpose and say why. Read unread pages.
5. You cannot forget what you meant, but a fresh pair of eyes never knew it. So if you can start a subagent,
   do this before reporting: give it only frames, no script or words. Ask it to retell the story and say
   where it lost the thread or did not know why something appeared.
6. Correct what you and it found. Ask why it failed before redrawing: often the idea is wrong, not the
   drawing, and another of your options works. Then render and check again, including with a fresh subagent.
7. Report: path, length, what you verified and how, what is still weak after you tried to fix it, what you did
   not check, and that a person should listen to the voice and watch once. "Looks fine" without the pages read
   is not a review.

## When the user comes back with feedback

A comment usually names a symptom: "this part is boring", "too much text". Work out what the viewer failed to
understand or feel there before changing anything, because doing only the literal fix can leave the cause in
place. What they did not mention they have already watched and let stand, so keep it: a redesign they did not
ask for takes away something that worked. A scene is also not alone. Changing it can break how the one before
hands over to it and it to the next, or move the timing, so review the new render whole, as before. If the
fix changes the story or the script, that is a new plan: show it and wait for approval. Then say what you
changed, what you left alone and why.
