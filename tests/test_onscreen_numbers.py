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
