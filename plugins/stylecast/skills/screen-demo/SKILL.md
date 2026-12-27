---
name: screen-demo
description: Turn a silent or rough screen recording into a short narrated demo video. Use whenever the user wants to edit, trim, shorten, narrate, add voiceover or captions to a screen recording or product demo.
---

# Screen recording demo

Do all video work with the `stylecast` MCP tools. Do not run shell commands or write scripts.
If a tool cannot do something, say so.

## 1. Understand before cutting
- `analyze_video`, then `view_frames` across the whole recording (about 16 frames per call, every 8-10 seconds).
- Look closer wherever the screen changes: typing, dialogs, errors, the end of the recording.
  A short ending often holds an important point, so view the last minute every 2-3 seconds.
- Write down the story in order, the points the user wants highlighted, and where on the
  recording each point is visibly proven. Never claim in narration what the frames do not show.

## 2. Plan
- With more than one recording, analyze and view each. The plan belongs to the main one; a clip from
  another names it in `video`. Order scenes by the story, and check that nothing on screen gives away
  a change the video has not reached yet.
- If the recording is one example of what a general product can do, narrate the capability, not the
  example's subject, so any viewer can apply it to their own case. Mention the subject only if asked.
- Unless the user says otherwise, aim for 2 to 2.5 minutes: viewers of a demo want the result, not the whole session.
- A viewer watches patiently when they know what they are about to see and why, and remembers what you bring
  together at the end. Decide how your opening and closing do that.
- Let each scene carry one idea and follow from the one before, so the demo reads as one story, not a list of clicks.
- Cut waiting, repeated scrolling, validation errors, empty results and accidental menus.
- Narration: plain spoken English, one or two short sentences per scene. About 2.5 words per second,
  so budget roughly 320 words for two and a half minutes. Spell out what a voice would mangle
  ("VS Code", "features dot M D" is worse than "the features file").
- Labels: 2 to 6 words naming the highlight, only on scenes that prove it.
- Zoom whenever the point is in small text. Find the box with `view_frames` using `columns=1`,
  `tile_width=1920`, then confirm it by viewing the same box with `crop`. Keep zoom boxes at least
  800 pixels wide on a 1920 recording so text stays sharp. Labels get their own bar and never cover the recording. Captions are written to `final.srt`;
  they are drawn on the video only with `burn_captions`.
- A range sped up more than 8x reads as a jump; for typing or a form keep it under 4x, or show a still.
- Each scene's frames must match its words for the whole scene. Check the first and last moment of
  every source range with `view_frames` before rendering.

## 3. Render
`save_plan`, then `start_render`, then `render_status` until done.

## 4. Review before handing over
1. `check_video`: every item in `problems` must be fixed or explained.
2. `review_frames` for all scenes. For each ask: does the picture show what the voice says?
   Is the label true? Is the important text readable? Does a highlight box sit on the right thing?
   Does a caption or label hide something important?
3. `review_timeline` from start to end. At each moment do the heard words, the caption and the frame
   agree? Does the voice mention something before it is on screen, or talk on over a still picture?
4. Score each highlight the user asked for: shown clearly, shown weakly, or missing.
5. Fix, re-render and re-check. At most 3 rounds, then report what is still weak.

Finish with the output path, its length, what was cut, and what only a person can judge
(how the voice sounds, pacing).
