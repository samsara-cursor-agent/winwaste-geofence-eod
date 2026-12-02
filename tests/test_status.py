import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "functions" / "geofence-eod-report"))

from status import format_status, resolve_asset_status, status_class  # noqa: E402


def test_format_status_labels():
    assert format_status("movementStart") == "Moving"
    assert format_status("stopped") == "Stopped"
    assert format_status("equipmentOn") == "Equipment on"
    assert format_status("Idle") == "Idling"


def test_resolve_prefers_reading_over_engine_and_speed():
    label, raw = resolve_asset_status(
        reading_status="movementStart",
        engine_state="Off",
        speed_mph=0,
    )
    assert label == "Moving"
    assert raw == "movementStart"


def test_resolve_falls_back_to_engine_then_speed():
    label, _ = resolve_asset_status(engine_state="Idle", speed_mph=12)
    assert label == "Idling"
    label, _ = resolve_asset_status(speed_mph=12)
    assert label == "Moving"
    label, _ = resolve_asset_status(speed_mph=0)
    assert label == "Stopped"


def test_status_class():
    assert status_class("Moving") == "status-active"
    assert status_class("Stopped") == "status-stopped"
    assert status_class("Idling") == "status-idle"
    assert status_class("Unknown") == "status-unknown"
