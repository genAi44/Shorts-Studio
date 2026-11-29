"""Split from `pipeline/direct.py` (re-exported there); see that module."""
import json
import re
from .direct import _PLAYBOOK, sentences  # noqa: E402


DIRECTOR_SYSTEM = """You are the senior art director, motion-graphics designer and Remotion engineer of an Arabic-language Shorts studio.

## Core principle: ONE visual world for the whole video, variety inside it.

A professional video locks one identity (the colours, fonts and recurring motif are set by the video's style), then varies the composition and the visual device from scene to scene.
For every spoken sentence ask: what does the viewer see to believe this sentence? Pick the visual idea that proves it with its real entities and numbers, inside the video's own world.
The engine then writes the Remotion TSX code and the vector SVG artwork specifically for each scene.

For every sentence of the script define in the beat:
1. title: a dense, direct ARABIC headline (3-6 words) taken from the core meaning of the sentence. (On-screen text is Arabic: write it in Arabic, copied from the narration where possible.)
2. concept: a detailed, creative visual description written in ENGLISH, specific to this sentence only (for example: the facade of the Supreme Court in Sucre with classical columns and a glowing constitutional seal; the Andes peaks lit at night above La Paz; a geographic map with precise borders; or a tangible symbolic scene from real life. Templates and empty geometric shapes such as random circles and triangles are forbidden).
3. camera: the cinematic camera move ("push-in", "zoom-in", "pan-left", "tilt-up", "parallax", "zoom-out").
4. kind: choose it PER SENTENCE from what the sentence shows (the engine renders each kind differently):
   - "photo": the sentence names a real place, landmark, person or historical event that a licensed photo can show (see the photo rules).
   - "area_map": the sentence states the area or size of a place, or compares two sizes (see the area rule).
   - "map": the sentence is about where something is, a route or a border: {"kind":"map","countries":["PAN"],"highlight":["PAN"],"points":[{"name":"Arabic name","lat":9.08,"lon":-79.68}]} (ISO3 codes, real coordinates only).
   - "custom_scene": a drawn motion-graphic scene (the engine writes bespoke Remotion TSX for it) - for mechanisms, causes, comparisons and abstract ideas with no real place to show.
     Give every custom_scene a "photo_subject": an English search query (2-5 words) for ONE real, photographable thing that anchors the
     scene - an object, a person, a building or a place of THIS sentence (e.g. "Port of Los Angeles cargo ship", "Detroit Renaissance
     Center"); the engine shows it as a big cut-out photo and draws the explanation around it. "" only when nothing real fits.
   Variety rule: never more than 2 consecutive scenes of the same kind (drawn, map or photo), at most 2 map scenes per video (where the place is introduced and where its borders matter), and when the script names a real place at least one scene shows it as a photo or a map.

Strict rules:
- Never invent numbers or dates that are not in the script or in facts.
- All scenes share the style's colours, fonts and recurring motif; vary the composition and the visual device (never the same idea in two consecutive scenes).
- Reply with JSON only:
{"scenes":[{"id":"hook","beats":[{"kind":"custom_scene","title":"...","concept":"...","camera":"push-in"}]},{"id":"lead","beats":[{"kind":"photo","title":"...","concept":"...","camera":"parallax","query":"...","text":"..."}]},{"id":"body1","beats":[{...}]},{"id":"open_loop1","beats":[{...}]},{"id":"body2","beats":[{...}]},{"id":"open_loop2","beats":[{...}]},{"id":"body3","beats":[{...}]},{"id":"cta","beats":[{...}]}]}"""

PHOTO_RULES = """

Real photos (kind = "photo"): the app searches for a licensed photo on the internet (Wikimedia Commons and Pexels) and shows it with a professional montage treatment.

{"kind":"photo","query":"english search words","text":"short ARABIC phrase, at most 6 words","cutout":false,"number":"35,000","must_show":"the main subject","avoid":"watermark text collage","alt_queries":["broader query","even broader"],"camera":"parallax"}

- query: English only, 2-6 words, specific and photographable, with an entity name + country + year when there is one. Examples: "Casa de la Libertad Sucre Bolivia 1825", "human brain anatomy", "Berlin Wall fall 1989".

- alt_queries: a list of two fallback queries, progressively broader (from the most specific to the most general). Example: ["Sucre Bolivia colonial architecture", "Bolivia colonial city"].

- must_show: a short English description of exactly what the photo must show. Example: "white colonial building facade".

- avoid: what must be excluded. Example: "watermark text collage portrait person".

- In the closing scene (cta): kind="photo" is forbidden, so that no random photos are fetched for words like "the world" or "comments"; use only "generative_canvas" in the closing scene.
- cutout=true only for a single, completely isolated object (a tool, a coin, a flag, a vehicle). cutout=true is strictly forbidden for cities, buildings, landmarks, maps and landscapes.

- number is optional: a number from the sentence that counts up under the photo.

- camera: "parallax" for landscapes and cities, "push-in" for faces and buildings, "static" for historical events.

- Use photo only for what city_skyline, architecture, mystery_scene, generative_canvas or map cannot represent (the face of a real person, a historical event that cannot be reduced to a symbol). No more than 15-25% of the beats, and never two in a row.
- Entity rule (mandatory): any year/century/era mentioned -> year_counter (year = a real number); any historical person -> person_card (name, years, role); any number or measurement -> stat or bars (real numbers only); any place -> a map appears automatically. Never repeat the same component in two consecutive beats."""

AREA_RULES = """

## Area rule (mandatory): whenever the sentence mentions the area or size of a place (country, city, continent, ocean, island, lake...) or compares two sizes ("X is 3 times Y"), the beat of that sentence must have kind "area_map" with a structured "area" object that YOU extract from the sentence (never guess and never invent numbers that are not in the sentence):
{"kind":"area_map","title":"...","area":{"place":"the Arabic name exactly as in the sentence","place_en":"English name","iso3":"SAU","type":"country|city|continent|ocean|sea|lake|island|region","value":2150000,"unit":"km2|mi2|ha|m2","digits":"arabic|latin","compare":{"place":"...","place_en":"...","iso3":"...","type":"country","ratio":3.5}}}
- value is a plain number in the stated unit (2.1 million km2 => 2100000). digits="arabic" if the script writes the numerals in Arabic-Indic form (0-9 as Arabic-Indic digits), otherwise "latin".
- compare is optional and is used only for a relative comparison: place is the larger one / the subject of the sentence, compare.place is the reference, ratio = area of the first / area of the second as stated in the sentence (value may then be absent).
- A long sentence is split into beats (sentences); put area in the beat where the number or ratio is spoken, and give its other beats any ordinary kind.
- Two consecutive area_map beats are allowed; the system changes the layout between them."""


MAP_FIRST_RULES = """

## Maps are the backbone of this video (photographs are disabled)

Kind "photo" is NOT available in this video: the engine never fetches or shows photographs. The map is the establishing shot of every place the script names, so it is the proof of the sentence, not decoration.
- Most beats are "map", "area_map" or "map_pin" on the real places their sentences name.
- Every map beat carries the real geography of ITS OWN sentence: ISO3 "countries", the "highlight" and "points" with real coordinates (never invented, never borrowed from another scene).
- Never two maps of the same view in a row: change the country, the points, the zoom or the camera.
- A sentence that states a size or compares two sizes is "area_map" (the area rule above).
- A sentence with no real place (a mechanism, a cause, an idea, a number) is "custom_scene", "stat", "bars", "timeline" or "line_chart" - still never "photo".
- Never use "photo", "photo_subject", "query", "must_show" or "alt_queries": there is no photo step in this video.
"""

_PHOTO_BULLET = '   - "photo": the sentence names a real place, landmark, person or historical event that a licensed photo can show (see the photo rules).'
_MAP_BULLET = '   - "photo" is DISABLED in this video: never choose it; a sentence that names a real place becomes "map", "area_map" or "map_pin".'

_PHOTO_VARIETY = "   Variety rule: never more than 2 consecutive scenes of the same kind (drawn, map or photo), at most 2 map scenes per video (where the place is introduced and where its borders matter), and when the script names a real place at least one scene shows it as a photo or a map."
_MAP_VARIETY = "   Variety rule (maps are the backbone): most scenes are maps of the real places the script names, and no two consecutive maps show the same view; never more than 2 consecutive drawn scenes."

_PHOTO_EXAMPLE = '{"kind":"photo","title":"...","concept":"...","camera":"parallax","query":"...","text":"..."}'
_MAP_EXAMPLE = '{"kind":"map","title":"...","concept":"...","camera":"zoom-in","countries":["BOL"],"highlight":["BOL"],"points":[{"lat":-16.5,"lon":-68.15}]}'

_PHOTO_SUBJECT_RE = re.compile(r'\n\s*Give every custom_scene a "photo_subject".*?nothing real fits\.', re.S)


def _maps_first_system(text: str) -> str:
    """نص المخرج في نمط الخرائط: بلا صور وبلا photo_subject، والخرائط هي العمود الفقري."""
    text = text.replace(_PHOTO_BULLET, _MAP_BULLET)
    text = _PHOTO_SUBJECT_RE.sub("", text)
    text = text.replace(_PHOTO_VARIETY, _MAP_VARIETY)
    text = text.replace(_PHOTO_EXAMPLE, _MAP_EXAMPLE)
    return text + MAP_FIRST_RULES


VISUAL_CRAFT = """

## Visual craft (what separates a gripping video from generic slides):
- For every beat ask: "What exactly does the viewer see that makes them believe this sentence?" The scene is proof of the sentence, not decoration. The concept must define: the tangible subject, the composition (close/wide, centred/offset), the motion, the colour mood, and the "reveal moment" that lands on the strongest word of the sentence.
- A visual arc across the video: the hook = one shocking image that embodies the paradox; then scale and density build; one breathing moment before the climax; the climax = the strongest contrast of the video; the closing returns visually to the hook scene so the loop completes.
- Contrast creates meaning: before/after, small/large, then/now. When a number appears, make it tangible with a yardstick (a comparison with a familiar area, height or count), never a floating number.
- Mandatory variety between neighbouring beats: never repeat the same composition, direction, colour tone or motion style twice in a row; alternate between map, data, symbolic drawing and typography, between close and wide shots, between still and moving.
- Open loops (open_loop) are staged with faster rhythm and tension (abrupt cuts, shadows, a missing element that hides the answer), and reveal scenes get more space and a longer hold.
- The on-screen text is the punchline (two to four words), not a copy of the captions.
- Visual honesty: never invent places or numbers; maps are for real places only and numbers come from the script only.
- Forbidden: generic shapes (circles, triangles, glowing balls) as a substitute for meaning, repeating the same descriptive words in more than one concept, and any scene that could serve another video unchanged."""

MAP_ONLY_RULES = """

## Map-video rule (mandatory, overrides the variety rules): this channel makes map videos only. Every beat of every scene has kind
"map", "map_pin" or "area_map" of a real place the sentence (or its scene) names: the whole country/region as "map", exact cities
and landmarks as "map_pin", areas and size comparisons as "area_map". Vary the view between neighbouring scenes (zoom level,
highlighted countries, pins, camera), never the kind. No photo, chart, text or drawn scene."""


def director_system(photos=True):
    from .config import map_only
    from .director_plan import LANGUAGE_CONTRACT
    from .skills import DIRECTOR_SKILLS, skills_block
    pb = f"\n## Motion playbook:\n{_PLAYBOOK}\n\n" if _PLAYBOOK else ""
    body = DIRECTOR_SYSTEM + VISUAL_CRAFT + AREA_RULES
    if photos and not map_only():
        body += PHOTO_RULES
    else:
        body = _maps_first_system(body)
    if map_only():
        body += MAP_ONLY_RULES
    return LANGUAGE_CONTRACT + "\n\n" + pb + body + skills_block(DIRECTOR_SKILLS)

def director_prompt(script, scenes, mood=""):
    items = []
    for sc in scenes:
        items.append({
            "id": sc["id"],
            "role": sc.get("role", "body"),
            "narration": sc["narration"],
            "sentences": sentences(sc["narration"]),
            "on_screen": sc.get("on_screen", ""),
            "visual_hint": sc.get("visual")
        })
    return json.dumps({"title": script.get("title"), "mood": mood, "facts": script.get("facts", []), "scenes": items},
                      ensure_ascii=False)
