"""Resolve Maintenance Status attribute values for the EOD report."""
from __future__ import annotations

from typing import Any

DEFAULT_STATUS_ATTRIBUTE_NAME = "Maintenance Status"

STATUS_LABELS = {
    "in service": "In service",
    "inservice": "In service",
    "in-service": "In service",
    "out of service": "Out of service",
    "outofservice": "Out of service",
    "out-of-service": "Out of service",
    "unknown": "Unknown",
    "": "Unknown",
}


def format_status(raw: str | None) -> str:
    if raw is None:
        return "Unknown"
    key = str(raw).strip()
    if not key:
        return "Unknown"
    normalized = " ".join(key.lower().replace("_", " ").replace("-", " ").split())
    compact = normalized.replace(" ", "")
    return (
        STATUS_LABELS.get(normalized)
        or STATUS_LABELS.get(compact)
        or key.strip().title()
    )


def status_class(label: str) -> str:
    normalized = " ".join(label.lower().replace("_", " ").replace("-", " ").split())
    if normalized == "in service":
        return "status-in-service"
    if normalized == "out of service":
        return "status-out-of-service"
    return "status-unknown"


def attribute_string_value(attributes: list[Any] | None, attribute_name: str) -> str | None:
    if not attributes or not attribute_name:
        return None
    wanted = attribute_name.strip().lower()
    for attr in attributes:
        if not isinstance(attr, dict):
            continue
        name = str(attr.get("name") or "").strip().lower()
        if name != wanted:
            continue
        values = attr.get("stringValues") or []
        if values:
            return str(values[0])
        number_values = attr.get("numberValues") or []
        if number_values:
            return str(number_values[0])
    return None


def resolve_attribute_status(raw: str | None) -> tuple[str, str]:
    if raw is None or str(raw).strip() == "":
        return "Unknown", "unknown"
    label = format_status(raw)
    return label, str(raw).strip()
