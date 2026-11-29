"""MAP_ONLY (default on): every scene of the video is a map."""
import pipeline.direct as direct
from pipeline.direct_apply import variety_reasons
from pipeline.scriptspec import scenes_of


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
