---
name: copy-motion
description: Recreate the animation style of a reference video by reading it as comic pages, writing each shot as code and comparing frame by frame, with the screencast MCP tools. Use when asked to copy, recreate or match the motion, transitions or look of a reference video.
---

# Copying motion from a reference

You cannot watch video. You read it as comic pages and write animation code to match.

## 1. Read

1. `comic_pages(reference, start, end, fps=1)` for the whole stretch: what is on screen, order, colours.
2. `comic_pages(..., fps=10)` over every part where something moves (`motion_moments` finds them; for a
   stretch of a minute or less, simply read all of it at 10). Stills that look alike at 1 fps can hide
   a transition.
3. `view_frames` with one or two times when you need exact layout, sizes or small text.

## 2. Plan

Write a shot list before any code. One shot per continuous picture: start and end time in the reference,
what is on screen with positions on a 1280x720 canvas, and every movement: what, from where to where,
when it starts, how long, the easing (fast then slow = ease.out, overshoot = back), stagger between items,
camera drift or zoom, and how the shot hands over to the next.

## 3. Write

- `save_shot` one shot at a time, with the same length as in the reference so the timelines stay aligned.
- Make assets yourself: HTML/CSS for panels and app screens, inline SVG for icons, maps, characters and
  illustrations. Nothing may come from the network.
- Draw detail. A flat box where the reference has a rich screen is what makes a copy look like slides:
  give panels sidebars, rows, charts and depth, and backgrounds gradients, grid and glow.
- Keep something moving at all times, as the reference does (slow drift, zoom, floating).
- Use the reference's style and motion, not its brand: invent your own names, logos and people.

## 4. Review

For each shot: `compare_frames` at the same moments. Look for a movement that is missing, too slow, too
fast or late; wrong size or position; empty space; overlap or cut-off text. Fix and save that shot again.
At most three rounds per shot, then move on and say what still differs.

## 5. Finish

`start_render`, poll `render_status`, then `check_video`. Report the file and, honestly, where the copy
still differs from the reference. Silent shots are reported as having no speech: that is expected.
