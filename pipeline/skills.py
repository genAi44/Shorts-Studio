"""Inject the rule sections of the repo's skills/*/SKILL.md into LLM system prompts (examples and tool how-tos left out)."""
import re
from pathlib import Path

SKILLS_DIR = Path(__file__).parent.parent / "skills"
_RULES = re.compile(r"^## (?:Core Rules|Rules|Mandatory[^\n]*)\n(.*?)(?=^---|^## |\Z)", re.M | re.S)
_SCRIPT_RULES = re.compile(r"^## Script Rules\n(.*?)(?=^---|^## |\Z)", re.M | re.S)

DESIGNER_SKILLS = ("geo-map-shorts-style", "animate", "motion-design-quality", "typography-components", "animated-charts", "icons-emoji-flags")
DIRECTOR_SKILLS = ("geo-map-shorts-style", "animate", "motion-design-quality", "transitions-and-effects")
SCRIPT_SKILLS = ("geo-map-shorts-style", "animate")

_NOTE = ("STUDIO SKILL RULES (from skills/*/SKILL.md). Tool and component names in them belong to the pipeline: you cannot call them, "
         "apply the intent of each rule with what you are allowed to use. Where a coordinate here differs from LAYOUT/your contract, the contract wins.")
_SCRIPT_NOTE = "CHANNEL STYLE (from skills/*/SKILL.md). The 8-part structure, word counts and JSON shape above win where they differ."


def rules(name: str, rx=_RULES) -> str:
    p = SKILLS_DIR / name / "SKILL.md"
    if not p.exists():
        return ""
    return "\n".join(m.strip() for m in rx.findall(p.read_text(encoding="utf-8")))


def skills_block(names, rx=_RULES, note=_NOTE) -> str:
    parts = [f"### {n}\n{r}" for n in names if (r := rules(n, rx))]
    return ("\n\n" + note + "\n\n" + "\n\n".join(parts)) if parts else ""


def script_block() -> str:
    return skills_block(SCRIPT_SKILLS, _SCRIPT_RULES, _SCRIPT_NOTE)


if __name__ == "__main__":
    for n in DESIGNER_SKILLS + DIRECTOR_SKILLS:
        assert rules(n), f"no rules section parsed from skills/{n}/SKILL.md"
    assert "colour means something" in skills_block(DIRECTOR_SKILLS).lower()
    assert "map-able" in script_block() and "map-able" not in skills_block(DIRECTOR_SKILLS)
    assert "Worked Examples" not in skills_block(DESIGNER_SKILLS)
    assert "one constant hero" in skills_block(DIRECTOR_SKILLS).lower() and "3.5 words per second" in script_block()
    print(skills_block(DESIGNER_SKILLS))
