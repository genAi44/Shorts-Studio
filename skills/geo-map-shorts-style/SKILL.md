---
name: geo-map-shorts-style
description: Direction, camera and motion-graphics style for vertical "map explainer" Shorts (GeoGlobeTales-like) - one continuous map camera flight, glowing region highlights, drawn route lines, icon pins, big counters. Injected into the director and designer LLM prompts by pipeline/skills.py; references/ holds the full frame-by-frame analysis.
---

# Geo Map Shorts Style

Adapted for shorts-studio from a frame analysis of 4 top map Shorts. Repo rules win over the original analysis:
no satellite photos, no photo cut-outs of people, no real footage inserts. The map is our vector/relief map only.

## Rules
- The map is the only set. Prefer continuous camera moves (zoom, pan, tilt) between scenes over hard cuts; neighbouring scenes continue from where the previous view ended.
- The map never stands still: a slow push-in (3-8% per beat), drift or tilt is always running. Ease-in/ease-out on every move; no shake, no whip pans.
- One sentence = one visual event on the map: a region lights up, a line draws, an icon pops, a number counts. Never two unrelated new graphics at once.
- Hook in the first second with the most dramatic visual (danger icon, giant percentage, glowing country outline, bold red claim).
- Every place name gets its label on screen the moment it is spoken. Labels: bold white heavy sans, uppercase for countries, oversized, may crop at the frame edge.
- Colour means something and stays the same for the whole video: yellow = route / measurement / counter; red = danger, prohibition, enemy, headline tag; green glow = focus or hazard zone; cyan = water or a positive statistic; orange = the subject country; blue = neighbour; grey = other.
- To focus a place, darken/desaturate the rest of the map; danger scenes get a dark vignette.
- Journeys: thick yellow route line drawn progressively (rounded caps, slight glow, dots at stops); the camera follows the head of the line; drawing speed follows the narration, slowing at obstacles.
- Distances: yellow dashed measurement line with its label ("709 km"). Directions/intentions: dashed white arrow.
- Counters and percentages: giant numerals that scale in (~0.2 s), hold 1-2 s, then drift with the camera; unit word smaller beneath. Only numbers that are spoken in the narration.
- Icons: flat white glyph inside a red (or palette-coloured) circle badge; pop in 0 -> 110% -> 100% in ~0.25 s, groups staggered 0.05-0.1 s. Overshoot only on icons and stamps; everything else eases.
- Region fill/outline animates in over 0.3-0.6 s when the name is spoken.
- Rhythm: a new visual event every 1-3 s.
- Include at least one deep zoom (continent -> local detail) and end on a wide pull-back (continent or globe) with the route/result still visible.
- Keep key content inside the centre 80% of the 9:16 frame; captions never cover the key graphic.
- Number card (overlay on the map, never a separate scene): one giant numeral rolls up to its value, the unit/label sits small beneath, a short accent bar or chip snaps in last; it stays anchored near the place it describes and leaves before the next event.
- Stamped pin: a teardrop pin drops onto its point with a hard landing (fast ease-in, tiny squash, no bounce loop), then its label appears as a small white tag with a dark outline beside it.
- Growing route between pins: pins land first, then a dashed line grows along a gentle curve from pin to pin in narration order, one segment per spoken place; the finished line stays visible.
- Source chip: when a sentence cites a source or year, a small muted chip (source name or year only, no long text) slides in at a corner of the map and fades out after 1-2 s; never a full-screen text card.

## Script Rules
- Pick an angle with a map-able surprise: an extreme distance, a danger zone, an odd border or enclave, or "why is X like this on the map".
- HOOK: state the surprising claim or number that the opening map visual can show at once (a glowing country, a giant percentage, a danger zone).
- LEAD: say where and what the rule or problem is, naming the region so the camera can fly to it.
- BODY 1-3: each part moves to a new place, number or obstacle; numbers accumulate (years, km, %) and each one is concrete and drawable.
- BODY 3 is the twist: the hidden exception, the workaround or the real geographic reason.
- Every sentence carries one visual event: a place name, a distance, a number, a border or a route. Name a place in the same sentence as its fact, so its label appears as it is spoken.
- Journeys and distances: name both ends (from A to B) so a route or measurement line can be drawn.
- Short declarative sentences; one new place or number per sentence.
- End on the outcome at the widest scale (continent or world), so the video can close on a pull-back.
