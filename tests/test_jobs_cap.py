"""JOBS must not grow without bound: old finished jobs are dropped, running ones kept."""
import app


def test_jobs_capped_keeps_running(monkeypatch):
    monkeypatch.setattr(app, "JOBS", {})
    monkeypatch.setattr(app, "MAX_JOBS", 3)
    app.add_job({"id": "r", "state": "running"})
    for i in range(5):
        app.add_job({"id": f"d{i}", "state": "done"})
    assert list(app.JOBS) == ["r", "d3", "d4"]
