import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "functions" / "geofence-eod-report"))

from report_html import (  # noqa: E402
    AssetSnapshot,
    GeofenceBucket,
    ReportData,
    render_report,
    report_to_summary_dict,
)


def _sample_report() -> ReportData:
    tz = ZoneInfo("America/New_York")
    now = datetime(2026, 11, 23, 17, 0, tzinfo=tz)
    inside = AssetSnapshot(
        id="1",
        name="WFT992485",
        asset_type="trailer",
        tags=["WFT"],
        latitude=41.1,
        longitude=-73.4,
        gps_time="2026-11-23T22:00:00Z",
        geofence_ids=["g1"],
        geofence_names=["WIN Norwalk"],
        status="In service",
        status_raw="In service",
    )
    outside = AssetSnapshot(
        id="2",
        name="WFC100",
        asset_type="trailer",
        tags=["WFC"],
        latitude=41.0,
        longitude=-73.5,
        gps_time="2026-11-23T22:00:00Z",
        status="Out of service",
        status_raw="Out of service",
    )
    return ReportData(
        title="Geofence End of Day Report",
        subtitle="Assets currently inside each geofence at end of day, with totals by site.",
        generated_at=now,
        snapshot_at=now,
        timezone_label="America/New_York",
        assets=[inside, outside],
        geofences=[
            GeofenceBucket(id="g1", name="WIN Norwalk", assets=[inside]),
            GeofenceBucket(id="g2", name="WIN Somers", assets=[]),
        ],
        outside=[outside],
        filter_label="tags=WFT, WFC, POT Trailer",
    )


def test_render_contains_winwaste_palette_and_structure():
    html = render_report(_sample_report())
    assert "--signal: #FFAE10;" in html
    assert "--ink: #1B1917;" in html
    assert "Archivo Narrow" in html
    assert "Operations report" in html
    assert "By geofence" in html
    assert "WIN Norwalk" in html
    assert "Outside geofence" in html
    assert "WFT992485" in html
    assert 'id="asset-table"' in html
    assert ">Status<" in html
    assert "status-in-service" in html
    assert "In service" in html
    assert "Out of service" in html


def test_summary_totals():
    summary = report_to_summary_dict(_sample_report())
    assert summary["totals"]["assets"] == 2
    assert summary["totals"]["insideGeofence"] == 1
    assert summary["totals"]["outsideGeofence"] == 1
    assert summary["totals"]["geofencesOccupied"] == 1
    assert summary["totals"]["emptyGeofences"] == 1
