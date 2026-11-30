"""Per-video credits go to the job folder; the repo-root credits.json is never rewritten."""
import json
from pipeline import visual_tools
from pipeline.config import ROOT


def test_credits_written_to_job_only(tmp_path):
    root = ROOT / "credits.json"
    before = root.read_bytes()
    spec = {"scenes": [{"visuals": [{"kind": "flag", "spec": {"code": "PA"}}]}]}
    visual_tools.record_asset_credits(spec, str(tmp_path))
    assert root.read_bytes() == before
    assert json.loads((tmp_path / "credits.json").read_text(encoding="utf-8"))["usedAssets"][0]["id"] == "PA"
