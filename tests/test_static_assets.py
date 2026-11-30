"""Every static file the renderer asks for by a literal path exists, and reaches each job's public dir."""
import re
from pathlib import Path

from pipeline import rem

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "remotion" / "public"


def test_literal_static_files_exist():
    literals = set()
    for f in (ROOT / "remotion" / "src").rglob("*.tsx"):
        literals |= set(re.findall(r"staticFile\(\s*'([^'`$]+)'\s*\)", f.read_text(encoding="utf-8")))
    for f in [*(ROOT / "remotion" / "src").rglob("*.tsx"), *(ROOT / "pipeline").glob("*.py")]:
        literals |= set(re.findall(r"[\"'](icons/[a-z_-]+/[a-z0-9_-]+\.svg)[\"']", f.read_text(encoding="utf-8")))
    missing = sorted(p for p in literals if not (PUBLIC / p).exists())
    assert literals and not missing, missing


def test_job_public_dir_gets_the_grain_texture(tmp_path):
    rem.make_public(str(tmp_path))
    assert (tmp_path / "grain.svg").exists()
