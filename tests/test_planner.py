import asyncio
import json
import os
from pathlib import Path

import pytest

import planner
import server
from evaluate import measure
from forecast import project
from telemetry import dataset, history


def test_north():
    assert project(history("north"))["days"] == 10
    assert project(history("north"), 2)["days"] == 5


def test_stable_and_spike():
    assert project(history("south"))["days"] is None
    assert project(history("east"))["daily"] == 2


def test_gaps():
    rows = history("north")
    rows[1]["used_gb"] = None
    assert project(rows[:4])["daily"] == 3
    assert project(rows[:3])["status"] == "Insufficient data"
    rows[-1]["used_gb"] = 100
    assert project(rows)["days"] == 0
    with pytest.raises(ValueError):
        project(rows[::-1])


@pytest.mark.parametrize(
    "q", ["double growth", "org-22", "org-99", "50% increase", "south", "-3x"]
)
def test_invalid(q):
    with pytest.raises(ValueError):
        planner.validate("scenario", "north", 3, q)


def test_access(monkeypatch):
    monkeypatch.setenv("CAPACITY_SCOPE", "north")
    with pytest.raises(PermissionError):
        server.usage("south")
    with pytest.raises(PermissionError):
        server.fleet_risk()
    monkeypatch.setenv("CAPACITY_SCOPE", "org-01")
    assert json.loads(server.usage("org-01"))["rows"][-1]["date"] == "2026-04-30"


def test_report():
    assert (
        measure(dataset(), 120, 60)
        == json.loads(Path("evaluation/report.json").read_text())["test"]
    )


def test_mcp_and_notes(tmp_path, monkeypatch):
    monkeypatch.setattr(planner, "HOME", tmp_path)
    result = asyncio.run(planner.run("north"))
    assert result["verified"] and result["scenario"]["days"] == 5
    with pytest.raises(PermissionError):
        planner.save_note(result, False)
    assert planner.save_note(result, True) == 1 and planner.save_note(result, True) == 0
    assert len(planner.notes()) == 1


def test_fleet():
    result = asyncio.run(planner.run("fleet", intent="fleet"))
    assert result["rows"] and all(r["days"] <= 14 for r in result["rows"])


@pytest.mark.skipif(os.getenv("MODEL_TEST") != "1", reason="Requires downloaded model")
def test_question():
    result = asyncio.run(
        planner.run("north", question="What if daily storage growth doubles?")
    )
    assert result["intent"] == "scenario" and result["verified"]


def test_ui():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=90
    ).run()
    assert not app.exception and [m.value for m in app.metric][-2:] == [
        "10 days",
        "5 days",
    ]
    assert app.button[0].disabled
