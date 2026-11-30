"""Studio mode: the shot validator enforces the rules before any code, transitions follow the story links, the compiler
times slots from the anchor words, and the orchestration falls back loudly (no LLM, no render: gates=False)."""
import json
import os
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from pipeline import studio

TEXT = "في عام 1453 فتح العثمانيون القسطنطينية بجيش من ثمانين ألف جندي"
WORDS = [{"t": w, "s": round(0.4 * i, 2), "e": round(0.4 * i + 0.3, 2)} for i, w in enumerate(TEXT.split())]
CTX = {"id": "body1", "role": "body", "dur": 150, "sentence": TEXT, "sentences": [TEXT], "entities": [{"type": "number", "value": 80000}],
       "words": WORDS, "map_overlay": None}
STYLE = json.loads(Path("styles/atlas/style.json").read_text(encoding="utf-8"))["style"]


class TestValidator(unittest.TestCase):
    def test_good_number_shot_passes(self):
        shot = {"device": "number", "keyword": "عام الفتح", "keyword_at": "عام", "number": {"value": 1453, "year": True, "at": "1453"}}
        self.assertEqual(studio.validate_shot(shot, CTX, None, {}), [])

    def test_rules(self):
        errs = " | ".join(studio.validate_shot({"device": "number", "keyword": "كلمة مفتاحية طويلة جدا هنا", "number": {"value": 999, "at": "غائب"}},
                                               CTX, {"device": "number"}, {}))
        for needle in ("1-4 words", "not spoken", "not one of the spoken words", "previous scene already uses"):
            self.assertIn(needle, errs)

    def test_number_from_entities_and_icons_from_the_bundle(self):
        shot = {"device": "pinned", "keyword": "جيش ضخم", "number": {"value": 80000, "at": "ثمانين"}}
        self.assertEqual(studio.validate_shot(shot, CTX, None, {}), [])
        bad = {"device": "statement", "keyword": "سقوط", "hero_icon": "lucide:not-a-real-icon"}
        self.assertTrue(any("available_icons" in e for e in studio.validate_shot(bad, CTX, None, {})))

    def test_icon_budget(self):
        shot = {"device": "statement", "keyword": "سقوط", "hero_icon": "lucide:landmark"}
        prev = {"device": "number", "hero_icon": "lucide:landmark"}
        self.assertTrue(any("previous scene" in e for e in studio.validate_shot(shot, CTX, prev, {})))
        used = {}
        studio.count_use(used, {"device": "hub", "hero_icon": "lucide:landmark", "items": [{"icon": "lucide:landmark"}]})
        studio.count_use(used, {"device": "stack", "items": [{"icon": "lucide:landmark"}]})
        self.assertTrue(any("already used 2 times" in e for e in studio.validate_shot(shot, CTX, None, used)))
        once = {}
        studio.count_use(once, {"device": "statement", "hero_icon": "lucide:landmark"})
        self.assertTrue(any("hero of an earlier scene" in e for e in studio.validate_shot(shot, CTX, None, once)))

    def test_no_line_twice_on_screen(self):
        shot = {"device": "stack", "keyword": "انحسار", "tail": "حفر تبتلع الشواطئ",
                "items": [{"text": "سقوط", "icon": "lucide:landmark"}, {"text": "حفر تبتلع الشواطئ", "icon": "lucide:swords"}]}
        self.assertTrue(any("appears twice" in e for e in studio.validate_shot(shot, CTX, None, {})))

    def test_counter_value_not_repeated_in_a_label(self):
        shot = {"device": "versus", "keyword": "قبل وبعد", "sides": [{"label": "٨٠٠٠٠ جندي", "icon": "lucide:landmark", "value": 80000},
                                                                  {"label": "المدينة", "icon": "lucide:swords"}]}
        self.assertTrue(any("already shown by the counter" in e for e in studio.validate_shot(shot, CTX, None, {})))

    def test_map_scene_must_use_map_and_device_budget(self):
        ctx = dict(CTX, map_overlay={"waypoints": []})
        self.assertTrue(any("must be 'map'" in e for e in studio.validate_shot({"device": "number", "keyword": "x"}, ctx, None, {})))
        self.assertTrue(any("already used" in e for e in studio.validate_shot({"device": "steps", "keyword": "x"}, CTX, None, {"steps": 1})))


class TestMechanisms(unittest.TestCase):
    SH = "تقلصت المساحة من تسعمئة وخمسين إلى ستمئة كيلومتر مربع"

    def ctx(self, text):
        w = [{"t": x, "s": round(0.4 * i, 2), "e": round(0.4 * i + 0.3, 2)} for i, x in enumerate(text.split())]
        return dict(CTX, sentence=text, sentences=[text], entities=[], words=w)

    def test_shrink_numbers_must_be_spoken_and_behavior_required(self):
        c = self.ctx(self.SH)
        good = {"device": "shrink", "keyword": "بحر ينكمش", "keyword_at": "تقلصت", "behavior": "the area shrinks",
                "mech": {"from": 950, "to": 600, "unit": "كم²", "change_at": "ستمئة"}}
        self.assertEqual(studio.validate_shot(good, c, None, {}), [])
        bad = dict(good, behavior="", mech=dict(good["mech"], to=500))
        errs = " | ".join(studio.validate_shot(bad, c, None, {}))
        self.assertIn("behavior", errs)
        self.assertIn("500", errs)

    def test_flow_and_level_shapes(self):
        c = self.ctx("تحوّل ثلاثة وتسعون بالمئة من مياه النهر إلى الري")
        flow = {"device": "flow", "keyword": "شريان مقطوع", "behavior": "the river splits",
                "mech": {"source": "النهر", "branches": [{"label": "الري", "share": 93}, {"label": "البحر", "share": 7}], "keep": 5}}
        errs = " | ".join(studio.validate_shot(flow, c, None, {}))
        self.assertNotIn("share 7", errs)    # 7 is not spoken, but 100 - 93 (spoken) = 7: derived, allowed
        self.assertIn("mech.keep", errs)
        lvl = {"device": "level", "keyword": "منسوب", "behavior": "drops", "mech": {"from": 0.5, "to": 0.52}}
        self.assertTrue(any("differ by at least" in e for e in studio.validate_shot(lvl, c, None, {})))

    def test_compiles_with_change_inside_the_scene(self):
        c = self.ctx(self.SH)
        code = studio.compile_shot({"device": "shrink", "keyword": "بحر ينكمش", "keyword_at": "تقلصت", "behavior": "x",
                                    "mech": {"from": 950, "to": 600, "unit": "كم²", "change_at": "مربع"}}, c, studio.design_system(STYLE, {}))
        self.assertIn("<Shrink from={950.0} to={600.0}", code)
        self.assertIn("change={3.0}", code)  # 'مربع' at 3.2 s - 0.1 = 3.1 s, capped at 5 s - 2 s so the change ends in the scene


class TestPhase2(unittest.TestCase):
    def ctx(self, text, **kw):
        w = [{"t": x, "s": round(0.4 * i, 2), "e": round(0.4 * i + 0.3, 2)} for i, x in enumerate(text.split())]
        return dict(CTX, sentence=text, sentences=[text], entities=[], words=w, **kw)

    @mock.patch.dict(os.environ, {"MAP_ONLY": "0"})
    def test_repeated_map_may_be_explained_by_a_mechanism(self):
        text = "قُطع ثلاثة وتسعون بالمئة من شريان حياته"
        shot = {"device": "flow", "keyword": "شريان مقطوع", "behavior": "split",
                "mech": {"source": "النهر", "branches": [{"label": "الري", "share": 93}, {"label": "البحر", "share": 7}], "keep": 1}}
        fresh = self.ctx(text, map_overlay={"waypoints": [{"name_ar": "الأردن"}]})
        self.assertTrue(any("must be 'map'" in e for e in studio.validate_shot(shot, fresh, None, {})))
        self.assertEqual(studio.validate_shot(shot, dict(fresh, map_seen=True), None, {}), [])  # 7 = 100 - 93 (derived)
        self.assertEqual(studio.map_places({"waypoints": [{"name_ar": "الأردن"}, {"name_en": "Jordan"}]}), frozenset({"الأردن", "Jordan"}))

    def test_derived_share_needs_the_other_shares_spoken(self):
        shot = {"device": "flow", "keyword": "تقسيم", "behavior": "split",
                "mech": {"source": "النهر", "branches": [{"label": "الري", "share": 60}, {"label": "البحر", "share": 40}]}}
        self.assertTrue(any("share 60" in e for e in studio.validate_shot(shot, self.ctx("يُقسم النهر بين الري والبحر"), None, {})))

    def test_filter_may_end_with_none_and_timeline_years_differ(self):
        c = self.ctx("أمامك أربعة وعشرون نوعاً من المربى فتشتري ولا شيء")
        f = {"device": "filter", "keyword": "ولا شيء", "behavior": "all fade", "mech": {"from": 24, "to": 0, "icon": "lucide:package"}}
        self.assertEqual(studio.validate_shot(f, c, None, {}), [])
        t = {"device": "timeline", "keyword": "x", "behavior": "x", "mech": {"events": [{"year": 2004, "label": "أ"}, {"year": 2004, "label": "ب"}]}}
        self.assertTrue(any("strictly ascending" in e for e in studio.validate_shot(t, self.ctx("في عام 2004 ثم بعد ذلك"), None, {})))

    def test_timeline_rules_and_timing(self):
        text = "سقطت القسطنطينية عام 1453 ثم وصلوا فيينا عام 1529"
        c = self.ctx(text)
        bad = {"device": "timeline", "keyword": "صعود", "behavior": "travel",
               "mech": {"events": [{"year": 1529, "label": "فيينا"}, {"year": 1453, "label": "الفتح"}, {"year": 1600, "label": "x"}]}}
        errs = " | ".join(studio.validate_shot(bad, c, None, {}))
        self.assertIn("ascending", errs)
        self.assertIn("1600", errs)
        good = {"device": "timeline", "keyword": "صعود", "keyword_at": "سقطت", "behavior": "travel",
                "mech": {"events": [{"year": 1453, "label": "الفتح", "at": "1453"}, {"year": 1529, "label": "فيينا", "at": "1529"}]}}
        self.assertEqual(studio.validate_shot(good, c, None, {}), [])
        code = studio.compile_shot(good, c, studio.design_system(STYLE, {}))
        self.assertIn("times={[1.1, 3.1]}", code)  # '1453' (word 4) at 1.2 s and '1529' (word 9) at 3.2 s, 0.1 s anticipation


class TestNumbers(unittest.TestCase):
    def test_arabic_number_words(self):
        for text, n in (("سبعة عشر مليون وثمانون ألف ومئتان واثنان وأربعون كيلومترًا", 17080242),
                        ("بطول عشرون ألف ومئتان وواحد وأربعون كيلومترًا.", 20241), ("ثلاث مئة عام", 300), ("في ألفين وعشرين", 2020),
                        ("بحلول ألفين وأربعة وثلاثين، وثلاثة", 2034), ("متراً بألفين وخمسين، مخلفة", 2050),
                        ("تتوقع اثني عشر فاصل ستة أمتار", 12.6)):
            self.assertIn(n, studio.word_numbers(text))

    def test_rest_of_a_spoken_percentage_is_derived(self):
        c = dict(CTX, sentence="كيف قُطع ٩٣٪ من شريان حياته", entities=[])
        self.assertEqual([studio.number_ok(v, c) for v in (93, 7, 100, 8)], [True, True, True, False])
        self.assertFalse(studio.number_ok(7, dict(c, sentence="قُطع 93 كيلومتراً")))  # not a percentage: no rest

    def test_numbers_inside_any_text_must_be_spoken(self):
        ctx = dict(CTX, sentence="حدود بطول عشرون ألف ومئتان وواحد وأربعون كيلومترًا", entities=[])
        ok = {"device": "statement", "keyword": "حدود طويلة", "lead": "20,241 كم", "hero_icon": "lucide:landmark"}
        self.assertEqual(studio.validate_shot(ok, ctx, None, {}), [])
        bad = dict(ok, lead="30,000 كم")
        self.assertTrue(any("30,000" in e for e in studio.validate_shot(bad, ctx, None, {})))


class TestDirection(unittest.TestCase):
    def test_transitions_follow_links_and_never_three_in_a_row(self):
        tr = studio.transitions_for(["continue", "continue", "continue", "continue", "contrast", "next_step"])
        self.assertEqual(tr[0]["type"], "none")
        types = [t["type"] for t in tr]
        self.assertNotEqual(types[1:4], ["fade"] * 3)
        self.assertEqual(types[4], "flip")
        self.assertEqual(tr[5]["direction"], "from-left")
        self.assertTrue(all(t["durationInFrames"] <= 12 for t in tr))

    def test_anchor_timing_with_anticipation_and_hero_cap(self):
        code = studio.compile_shot({"device": "number", "keyword": "عام الفتح", "keyword_at": "عام",
                                    "number": {"value": 1453, "year": True, "at": "جندي"}}, CTX, studio.design_system(STYLE, {}))
        # keyword 'عام' at 0.4 s -> KeyLine delay 0.4 - 0.1 - 0.12; 'جندي' at 4.0 s is capped at 25 % of 5 s = 1.25 s
        self.assertIn("delay={0.18}", code)
        self.assertIn("delay={1.25}", code)
        self.assertIn("opacity: interpolate(k.frame, [34, 40]", code)  # the counter is hidden until its word (no '0' on screen)
        self.assertIn("year", code)

    def test_map_shot_does_not_repeat_a_number_its_title_says(self):
        ds = studio.design_system(STYLE, {})
        said = studio.compile_shot({"device": "map", "keyword": "عشرة آلاف عام", "number": {"value": 10000, "at": "جندي"}}, CTX, ds)
        self.assertNotIn("<Counter", said)
        self.assertNotIn("opacity: 0, y: 56", said)  # hard cut, no fade-in double exposure
        other = studio.compile_shot({"device": "map", "keyword": "أقدم عاصمة", "number": {"value": 10000, "at": "جندي"}}, CTX, ds)
        self.assertIn("<Counter to={10000}", other)


class TestOrchestration(unittest.TestCase):
    @mock.patch.dict(os.environ, {"MAP_ONLY": "0"})
    def test_invalid_designs_fall_back_and_bible_is_written(self):
        scenes = [{"id": "hook", "role": "hook", "dur": 150, "words": WORDS, "entity_plan": [], "map_overlay": None, "beats": [{"kind": "x"}]},
                  {"id": "body1", "role": "body", "dur": 150, "words": WORDS, "entity_plan": [], "map_overlay": None, "beats": [{"kind": "y"}]}]
        spec = {"style": STYLE, "scenes": scenes}
        good = {"device": "number", "keyword": "عام الفتح", "keyword_at": "عام", "number": {"value": 1453, "year": True, "at": "1453"}}

        def ask(system, user, temperature):
            if "creative director" in system:
                return {"world": "أطلس يرسم", "scenes": [{"id": "hook", "function": "question", "link": "continue"},
                                                         {"id": "body1", "function": "quantity", "link": "contrast"}]}
            brief = json.loads(user.split("\n\n")[0])
            seen.append(brief["story_so_far"])
            return good if brief["scene"]["id"] == "hook" else {"device": "nope"}

        seen = []
        with tempfile.TemporaryDirectory() as tmp:
            out = studio.direct_spec(spec, {"title": "t"}, tmp, log=lambda *_: None, ask=ask, gates=False)
            bible = json.loads((Path(tmp) / "production.json").read_text(encoding="utf-8"))
        self.assertEqual(out["scenes"][0]["beats"][0]["kind"], "authored")
        self.assertEqual(out["scenes"][1]["beats"], [{"kind": "y"}])  # legacy beats kept
        self.assertEqual(bible["fallback"], ["body1"])
        self.assertEqual(bible["shots"]["body1"]["tries"], studio.MAX_DESIGN_TRIES)
        self.assertEqual(out["scenes"][1]["transition"]["type"], "flip")  # contrast link
        self.assertEqual(seen[0], [])            # the designer sees the story so far (direction comes from it)
        self.assertEqual(seen[-1], [TEXT])



@mock.patch.dict(os.environ, {"MAP_ONLY": "1"})
class TestMapOnly(unittest.TestCase):
    """Map videos: studio may not turn a map scene into a statement/versus (seen on an Egypt video: 4 of 8 scenes)."""

    def test_a_seen_map_must_stay_a_map(self):
        ctx = dict(CTX, map_overlay={"waypoints": [{"name_ar": "مصر"}]}, map_seen=True)
        errs = studio.validate_shot({"device": "statement", "keyword": "سقوط", "hero_icon": "lucide:landmark"}, ctx, None, {})
        self.assertTrue(any("must be 'map'" in e for e in errs))

    def test_scene_without_overlay_keeps_its_map_beats(self):
        beats = [{"kind": "map", "countries": ["EGY"]}]
        spec = {"style": STYLE, "scenes": [{"id": "hook", "role": "hook", "dur": 150, "words": WORDS, "entity_plan": [],
                                            "map_overlay": None, "beats": beats}]}
        asked = []

        def ask(system, user, temperature):
            if "creative director" in system:
                return {"world": "أطلس", "scenes": [{"id": "hook", "function": "question", "link": "continue"}]}
            asked.append(user)
            return {"device": "statement"}

        with tempfile.TemporaryDirectory() as tmp:
            out = studio.direct_spec(spec, {"title": "t"}, tmp, log=lambda *_: None, ask=ask, gates=False)
        self.assertEqual(out["scenes"][0]["beats"], beats)
        self.assertEqual(asked, [])  # no shot was designed for it


if __name__ == "__main__":
    unittest.main()
