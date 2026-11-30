---
name: animate
description: Story, frame, motion and timing craft rules for short animated videos, adapted for map-only Remotion shorts. Injected into the scriptwriter, director and designer prompts by pipeline/skills.py.
source: https://github.com/cth9191/animate (MIT, plugins/animate/skills/animate/craft.md). Paraphrased and trimmed; canvas/Playwright tooling, screenshots and logos left out (this repo is vector maps only, rendered in Remotion).
---

# Animate craft rules (`animate`)

## Script Rules

1. Follow the real events in their real order; each beat must follow from the one before. Pace by meaning, not by fixed seconds.
2. Give the piece one device you can say in one sentence (e.g. "one river, followed from source to sea").
3. Put a short quiet beat right before the payoff line, then deliver the payoff as the strongest line.
4. End by coming back to the opening place or image, changed by what the story produced (loop-friendly).
5. Verify every date and number. Write "a" instead of "the first" unless a source says "the first".
6. Keep speech at or under 3.5 words per second; leave about 0.3 s after a sentence before the next beat starts.

## Rules

1. **One constant hero**: keep one thing the eye can track in every scene (the same map region, route, or marker) while everything else changes.
2. **Colour means one thing**: give each accent colour a single meaning for the whole video (e.g. red = conflict, teal = water). Never use colour as decoration.
3. **Something new every 2–4 s**: a camera move, reveal, cut, or new label. Held shots still need small idle motion (pulsing pin, drifting route dash, slow push-in).
4. **Avoid generic AI-video defaults**: no centred title on a gradient, no everything-fades-in, no corner labels or frame borders, no glow on UI chrome, no generic particle bursts.
5. **Vary scale**: mix wide (continent), medium (country) and at least one extreme close-up (city/landmark) per video.
6. **Readable on a phone**: anything important is at least ~100 px on a 1080-wide frame; captions at least 50 px; keep 9:16 content inside x 60–940, y 250–1500.
7. **Springs for anything with mass**: tiny overshoot on small UI (pins, badges), none on large type. Each changing value gets its own spring, not a restarted ease.
8. **Camera**: move toward the subject (push-in to the target), never zoom about an arbitrary point — that drops the subject under the captions. Pull any push-in back before a transition so the next scene's anchor is in frame.
9. **Finished frames on cuts**: a hard cut lands on a fully drawn shot; what existed before a step is on screen from its first frame, and only the step's own new element animates.
10. **Transitions**: chronologies join scenes from inside the picture (the map zooms/pans to the next place, a shape continues); list or catalogue pieces cut hard on the beat. In a scene-joined video use at most one hard cut, on the payoff.
11. **Captions** stay on screen at least 1.25 s. In shots under ~1 s, skip pop-in labels or show them already finished.
12. **Rhythm**: the busiest stretch comes just before the quiet beat; the loudest hit is the turn; then decay to the ending.
13. **Distinct eras**: if scenes differ only in motion they look identical in a still. Give each scene a still-visible signature (zoom level, accent colour, overlay type).
