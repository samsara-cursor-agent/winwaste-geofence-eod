import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "functions" / "geofence-eod-report"))

from status import (  # noqa: E402
    attribute_string_value,
    format_status,
    resolve_attribute_status,
    status_class,
)


def test_format_status_labels():
    assert format_status("In service") == "In service"
    assert format_status("in service") == "In service"
    assert format_status("OUT OF SERVICE") == "Out of service"
    assert format_status("out-of-service") == "Out of service"
    assert format_status(None) == "Unknown"


def test_attribute_string_value():
    attrs = [
        {"id": "1", "name": "Ownership", "stringValues": ["Owned"]},
        {"id": "2", "name": "Maintenance Status", "stringValues": ["In service"]},
    ]
    assert attribute_string_value(attrs, "Maintenance Status") == "In service"
    assert attribute_string_value(attrs, "Missing") is None


def test_resolve_attribute_status():
    label, raw = resolve_attribute_status("Out of service")
    assert label == "Out of service"
    assert raw == "Out of service"
    label, raw = resolve_attribute_status(None)
    assert label == "Unknown"
    assert raw == "unknown"


def test_status_class():
    assert status_class("In service") == "status-in-service"
    assert status_class("Out of service") == "status-out-of-service"
    assert status_class("Unknown") == "status-unknown"
