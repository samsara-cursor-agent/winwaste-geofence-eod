import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "functions" / "geofence-eod-report"))

from entrypoint import build_report  # noqa: E402


class FakeClient:
    def list_tags(self):
        return [
            {"id": "t1", "name": "WFT"},
            {"id": "t2", "name": "WFC"},
            {"id": "t3", "name": "POT Trailer"},
        ]

    def list_addresses(self, *, tag_ids=None):
        return [
            {
                "id": "g1",
                "name": "Town of Orange",
                "formattedAddress": "Orange, CT",
                "geofence": {
                    "circle": {
                        "latitude": 41.278,
                        "longitude": -72.82,
                        "radiusMeters": 1000,
                    }
                },
            },
            {
                "id": "g2",
                "name": "WIN Somers",
                "geofence": {
                    "circle": {
                        "latitude": 41.98,
                        "longitude": -72.45,
                        "radiusMeters": 500,
                    }
                },
            },
        ]

    def list_vehicles(self, *, tag_ids=None):
        return [{"id": "v1", "name": "Truck 1", "tags": [{"name": "WFT"}]}]

    def list_trailers(self, *, tag_ids=None):
        return [
            {"id": "tr1", "name": "POTR065001", "tags": [{"name": "POT Trailer"}]},
            {"id": "tr2", "name": "WFC448812", "tags": [{"name": "WFC"}]},
        ]

    def list_vehicle_gps(self, *, tag_ids=None, time_iso=None):
        return [
            {
                "id": "v1",
                "name": "Truck 1",
                "gps": {
                    "time": "2026-11-23T22:00:00Z",
                    "latitude": 41.278,
                    "longitude": -72.82,
                    "speedMilesPerHour": 0,
                    "reverseGeo": {"formattedLocation": "Orange, CT"},
                    "address": {"id": "g1", "name": "Town of Orange"},
                },
            }
        ]

    def list_trailer_gps(self, *, tag_ids=None, time_iso=None):
        return [
            {
                "id": "tr1",
                "name": "POTR065001",
                "gps": {
                    "time": "2026-11-23T22:01:00Z",
                    "latitude": 41.2781,
                    "longitude": -72.8201,
                    "speedMilesPerHour": 0,
                    "reverseGeo": {"formattedLocation": "Orange, CT"},
                },
            },
            {
                "id": "tr2",
                "name": "WFC448812",
                "gps": {
                    "time": "2026-11-23T22:02:00Z",
                    "latitude": 40.0,
                    "longitude": -70.0,
                    "speedMilesPerHour": 32,
                    "reverseGeo": {"formattedLocation": "Somewhere Else"},
                },
            },
        ]

    def list_assets(self, *, tag_ids=None, include_attributes=True, ids=None):
        return [
            {
                "id": "v1",
                "name": "Truck 1",
                "attributes": [
                    {
                        "id": "a1",
                        "name": "Maintenance Status",
                        "stringValues": ["In service"],
                    }
                ],
            },
            {
                "id": "tr1",
                "name": "POTR065001",
                "attributes": [
                    {
                        "id": "a1",
                        "name": "Maintenance Status",
                        "stringValues": ["Out of service"],
                    }
                ],
            },
            {
                "id": "tr2",
                "name": "WFC448812",
                "attributes": [
                    {
                        "id": "a1",
                        "name": "Maintenance Status",
                        "stringValues": ["In service"],
                    }
                ],
            },
        ]


def test_build_report_groups_assets_and_reads_attribute_status():
    report = build_report(
        client=FakeClient(),
        event={
            "TagNames": "WFT,WFC,POT Trailer",
            "IncludeVehicles": "1",
            "IncludeTrailers": "1",
            "IncludeEmptyGeofences": "1",
            "IncludeAssetStatus": "1",
            "StatusAttributeName": "Maintenance Status",
            "Timezone": "America/New_York",
        },
        now=datetime(2026, 11, 23, 22, 5, tzinfo=timezone.utc),
    )

    assert report.total_assets == 3
    assert report.inside_count == 2
    assert report.outside_count == 1
    orange = next(g for g in report.geofences if g.name == "Town of Orange")
    assert orange.count == 2
    assert {a.name for a in orange.assets} == {"Truck 1", "POTR065001"}
    assert report.outside[0].name == "WFC448812"
    assert report.occupied_geofences == 1
    assert report.empty_geofences == 1

    by_name = {a.name: a for a in report.assets}
    assert by_name["Truck 1"].status == "In service"
    assert by_name["POTR065001"].status == "Out of service"
    assert by_name["WFC448812"].status == "In service"
