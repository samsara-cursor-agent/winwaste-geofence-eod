"""Resolve and display current asset status for the EOD report."""
from __future__ import annotations

from typing import Any


STATUS_LABELS = {
    "movementstart": "Moving",
    "movementend": "Stopped",
    "stopped": "Stopped",
    "none": "Unknown",
    "equipmenton": "Equipment on",
    "equipmentoff": "Equipment off",
    "on": "Engine on",
    "off": "Engine off",
    "idle": "Idling",
    "running": "Engine on",
    "idling": "Idling",
    "moving": "Moving",
    "unknown": "Unknown",
}


def format_status(raw: str | None) -> str:
    if not raw:
        return "Unknown"
    key = str(raw).strip()
    return STATUS_LABELS.get(key.lower(), key.replace("_", " ").title())


def status_class(label: str) -> str:
    normalized = label.lower().replace(" ", "-")
    if "moving" in normalized or normalized in {"equipment-on", "engine-on"}:
        return "status-active"
    if "idle" in normalized or normalized == "idling":
        return "status-idle"
    if "stop" in normalized or normalized.endswith("off"):
        return "status-stopped"
    if normalized.endswith("-on") or normalized.endswith(" on"):
        return "status-active"
    return "status-unknown"


def reading_value(row: dict[str, Any]) -> str | None:
    for key in ("value", "stringValue", "enumValue", "symbol"):
        if row.get(key) is not None and row.get(key) != "":
            return str(row[key])
    value = row.get("value")
    if isinstance(value, dict):
        for key in ("stringValue", "enumValue", "symbol", "value"):
            if value.get(key) is not None and value.get(key) != "":
                return str(value[key])
    return None


def engine_state_from_stats(row: dict[str, Any]) -> str | None:
    engine = row.get("engineStates") or row.get("engineState")
    if isinstance(engine, list):
        engine = engine[0] if engine else None
    if not isinstance(engine, dict):
        return None
    value = engine.get("value")
    return str(value) if value is not None and value != "" else None


def status_from_speed(speed_mph: float | None) -> str | None:
    if speed_mph is None:
        return None
    return "Moving" if speed_mph >= 0.5 else "Stopped"


def resolve_asset_status(
    *,
    reading_status: str | None = None,
    engine_state: str | None = None,
    speed_mph: float | None = None,
) -> tuple[str, str]:
    """
    Return (display_label, raw_value) using readings first, then engine state, then speed.
    """
    if reading_status:
        return format_status(reading_status), reading_status
    if engine_state:
        return format_status(engine_state), engine_state
    derived = status_from_speed(speed_mph)
    if derived:
        return derived, derived.lower()
    return "Unknown", "unknown"
