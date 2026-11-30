"""Every number on screen must be spoken: no made-up defaults in beats or renderer fallbacks."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline import direct


def test_story_beat_drops_unspoken_numbers():
    b = direct.normalize_beat({"kind": "subsurface_mine", "depth": "1200 م", "mineral": "الفضة"}, "مناجم الفضة العميقة")
    assert "depth" not in b and b["mineral"] == "الفضة"
    b = direct.normalize_beat({"kind": "subsurface_mine", "depth": "١٢٠٠ م"}, "على عمق 1200 متر")
    assert b["depth"] == "١٢٠٠ م"
    b = direct.normalize_beat({"kind": "money_waterfall", "amount": "100 مليار", "label": "الميزانية"}, "ميزانية ضخمة")
    assert "amount" not in b and b["label"] == "الميزانية"


def test_timeline_card_keeps_only_spoken_years():
    t = direct.normalize_beat({"kind": "timeline_card", "items": [{"year": "641", "label": "أ"}, {"year": "969", "label": "ب"}]},
                              "في عام 641 فتحت المدينة")
    assert [i["year"] for i in t["items"]] == ["641"]


def test_renderer_has_no_demo_numbers():
    demo = re.compile(r"\|\|\s*(560|1200|70|50)\b|١٠٠ مليار|١٢ مليون|٦٤١ م")
    for f in ("beatsMapPin.tsx", "visualStoryBeats.tsx", "visualStoryBeatsMore.tsx"):
        src = (ROOT / "remotion" / "src" / f).read_text(encoding="utf-8")
        assert not demo.search(src), f


def test_numbers_spoken_as_words_count():
    b = direct.normalize_beat({"kind": "subsurface_mine", "depth": "1825"}, "عام ألف وثمانمئة وخمسة وعشرين")
    assert b["depth"] == "1825"
    b = direct.normalize_beat({"kind": "stat", "number": "3.6 مليون", "label": "السكان"}, "ثلاثة ملايين وستمئة ألف نسمة")
    assert b["kind"] == "stat"


def test_stat_with_unspoken_number_is_not_shown():
    assert direct.normalize_beat({"kind": "stat", "number": "99%", "label": "x"}, "نسبة كبيرة جدا")["kind"] == "bigtext"
    y = direct.normalize_beat({"kind": "year_counter", "year": 1825, "to_year": 1900}, "في عام 1825 استقلت")
    assert y["year"] == 1825 and "to_year" not in y


def test_chat_edits_use_only_spoken_numbers():
    import json
    from pipeline import visual_tools
    from pipeline.config import SAMPLE
    sample = json.loads(Path(SAMPLE).read_text(encoding="utf-8"))
    r = visual_tools.apply_chat_visual_edit(sample, "use a bar chart here", scene_id="body1")
    chart = next(v for v in r["visuals"] if v["kind"] == "chart")
    assert [d["value"] for d in chart["spec"]["data"]] == [1825]
    r = visual_tools.apply_chat_visual_edit(sample, "use a bar chart here", scene_id="hook")  # no number spoken
    assert r["action"].startswith("draw_chart skipped")
    r = visual_tools.apply_chat_visual_edit(sample, "ارتفاع", scene_id="body1")
    assert r["action"].startswith("elevation_profile skipped")
    r = visual_tools.apply_chat_visual_edit(sample, "مقارنة", scene_id="body1")
    assert "value" not in r["script"]["body1"]["beats"][0]["left"]
