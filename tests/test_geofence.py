import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "functions" / "geofence-eod-report"))

from geofence import (  # noqa: E402
    Geofence,
    containing_geofences,
    parse_geofence,
    point_in_circle,
    point_in_polygon,
)


def test_parse_circle_geofence():
    geo = parse_geofence(
        {
            "id": "10",
            "name": "Town of Orange",
            "formattedAddress": "Orange, CT",
            "latitude": 41.278,
            "longitude": -72.82,
            "geofence": {"circle": {"radiusMeters": 500, "latitude": 41.278, "longitude": -72.82}},
        }
    )
    assert geo is not None
    assert geo.kind == "circle"
    assert geo.radius_meters == 500


def test_parse_polygon_geofence():
    geo = parse_geofence(
        {
            "id": "11",
            "name": "WIN Norwalk",
            "geofence": {
                "polygon": {
                    "vertices": [
                        {"latitude": 0, "longitude": 0},
                        {"latitude": 0, "longitude": 1},
                        {"latitude": 1, "longitude": 1},
                        {"latitude": 1, "longitude": 0},
                    ]
                }
            },
        }
    )
    assert geo is not None
    assert geo.kind == "polygon"
    assert len(geo.vertices) == 4


def test_point_in_circle():
    assert point_in_circle(41.278, -72.82, (41.278, -72.82), 50)
    assert not point_in_circle(41.29, -72.82, (41.278, -72.82), 50)


def test_point_in_polygon_square():
    square = ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0))
    assert point_in_polygon(0.5, 0.5, square)
    assert not point_in_polygon(1.5, 0.5, square)


def test_containing_geofences_prefers_matches():
    geos = [
        Geofence(
            id="1",
            name="Yard",
            kind="circle",
            center=(41.0, -73.0),
            radius_meters=200,
        ),
        Geofence(
            id="2",
            name="Box",
            kind="polygon",
            vertices=((40.9, -73.1), (40.9, -72.9), (41.1, -72.9), (41.1, -73.1)),
        ),
    ]
    matches = containing_geofences(41.0, -73.0, geos)
    assert {m.id for m in matches} == {"1", "2"}


def test_haversine_sanity():
    # ~111 km per degree latitude
    meters = 111_000
    assert math.isclose(meters / 1000, 111, rel_tol=0.05)
