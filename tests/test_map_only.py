"""MAP_ONLY (default on): every scene of the video is a map."""
import pipeline.direct as direct
from pipeline.direct_apply import variety_reasons
from pipeline.scriptspec import scenes_of
from geodb_marker import needs_geodb


@needs_geodb
def test_map_only_turns_every_beat_into_a_map(monkeypatch):
    monkeypatch.setenv("MAP_ONLY", "1")
    from pipeline.geo import get_geo
    from pipeline.config import SAMPLE
    import json
    script = json.loads(SAMPLE.read_text(encoding="utf-8"))
    out = direct.auto_beats(script, get_geo())
    kinds = {b["kind"] for sc in scenes_of(out) for b in out[sc["id"]]["beats"]}
    assert kinds <= {"map", "map_pin", "area_map"}, kinds
    assert "Map-video rule" in direct.director_system(True)
    assert variety_reasons({i: [{"kind": "map"}] for i in "abcd"}, list("abcd")) == []


def test_map_only_off_keeps_mixed_scenes(monkeypatch):
    monkeypatch.setenv("MAP_ONLY", "0")
    assert "Map-video rule" not in direct.director_system(True)


def test_merged_map_scene_is_not_padded_with_drawings(monkeypatch):
    """The storyteller merges a scene into one beat; its other sentences were filled with generative_canvas drawings."""
    monkeypatch.setenv("MAP_ONLY", "1")
    from pipeline.geo import get_geo
    from pipeline.direct_guard import beats_for_scene
    scene = {"id": "body1", "role": "body", "narration": "نبدأ بوادي النيل في مصر. هنا يعيش معظم السكان. لماذا؟",
             "beats": [{"kind": "map", "countries": ["EGY"], "highlight": ["EGY"]}]}
    kinds = [b["kind"] for b in beats_for_scene(scene, get_geo())]
    assert len(kinds) >= 2 and set(kinds) == {"map"}, kinds


def test_map_pin_without_scene_visual_still_gets_a_map_view():
    """CTA with a text fallback visual: its map_pin beats rendered an empty frame for 3 s."""
    from pipeline import rem
    from pipeline.geo import get_geo
    scene = {"id": "cta", "role": "cta", "narration": "هل تنجح العاصمة الإدارية في مصر؟", "visual": {"type": "text", "text": "سؤال"},
             "beats": [{"kind": "map_pin", "countries": ["EGY"], "highlight": ["EGY"],
                        "points": [{"name": "العاصمة الإدارية", "x": 540, "y": 870}]}]}
    words = [{"t": w, "s": i * 0.4, "e": i * 0.4 + 0.3} for i, w in enumerate(scene["narration"].split())]
    beats = rem.scene_beats(scene, words, 90, get_geo())
    assert beats and all(b.get("view") for b in beats if b["kind"] == "map_pin")


def test_map_videos_get_the_satellite_look(monkeypatch):
    from pipeline import style as st
    monkeypatch.setenv("MAP_ONLY", "1")
    s = st.normalize({"bg": {"type": "paper"}, "palette": {"c1": [232, 182, 56]}})
    assert s["bg"]["type"] == "satellite" and s["dark"] and s["caption"]["mode"] == "plain"
    assert tuple(s["palette"]["c1"]) == st.SAT_PALETTE["c1"]
    monkeypatch.setenv("MAP_ONLY", "0")
    assert st.normalize({"bg": {"type": "paper"}})["bg"]["type"] == "paper"


def test_route_label_only_from_the_narration():
    from pipeline.rem import _route_label
    two = lambda: {"waypoints": [{}, {}]}
    for text, want in (("تبعد 2,440 كم عن", "2,440 كم"), ("طوله 5 آلاف كيلومتر", "5 آلاف كيلومتر"), ("مسافة 20,900 كلم حول", "20,900 كلم"),
                       ("كم عدد السكان؟", None), ("بعد 300 كمية", None)):
        o = two(); _route_label(o, text); assert o.get("route_label") == want, text
    o = {"waypoints": [{}]}; _route_label(o, "تبعد 2,440 كم"); assert "route_label" not in o  # no route, no label


def test_map_stickers_come_from_the_words():
    from pipeline import map_stickers
    o = {"viewport": {"w": 840, "h": 520}, "waypoints": [{"x": 100, "y": 80, "trigger_frame": 0}, {"x": -900, "y": 50, "trigger_frame": 30}]}
    words = [{"t": t, "s": i * 0.5} for i, t in enumerate("يعيش مئة مليون نسمة وفي 1869 مرت السفن ثم ذهب".split())]
    map_stickers.attach(o, words)
    assert [s["emoji"] for s in o["stickers"]] == ["1f465", "2693"]          # "ذهب" (went) is not gold
    assert all(s["x"] == 100 for s in o["stickers"])                            # never on a place outside the frame
    assert o["years"] == [{"text": "1869", "trigger_frame": 72}]


@needs_geodb  # ISO2 -> ISO3 is looked up in data/geodata.db
def test_iso2_country_codes_become_iso3():
    from pipeline.scriptspec import _vis
    v = _vis({"type": "map", "countries": ["PA", "EGY"], "highlight": ["pa"]})
    assert v["countries"] == ["PAN", "EGY"] and v["highlight"] == ["PAN"]  # Gemini wrote "PA" for Panama
