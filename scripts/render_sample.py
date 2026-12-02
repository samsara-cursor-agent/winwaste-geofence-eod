#!/usr/bin/env python3
"""Render a local sample HTML report using WinWaste-like fixture data."""
from __future__ import annotations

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
)


def main() -> None:
    tz = ZoneInfo("America/New_York")
    now = datetime(2026, 11, 23, 17, 5, tzinfo=tz)

    assets = [
        AssetSnapshot(
            id="1",
            name="POTR065001",
            asset_type="trailer",
            tags=["POT Trailer"],
            latitude=41.278,
            longitude=-72.82,
            gps_time="2026-11-23T22:01:00Z",
            reverse_geo="Orange, CT",
            geofence_ids=["g1"],
            geofence_names=["Town of Orange"],
            status="In service",
            status_raw="In service",
        ),
        AssetSnapshot(
            id="2",
            name="WFT992485",
            asset_type="trailer",
            tags=["WFT"],
            latitude=41.12,
            longitude=-73.42,
            gps_time="2026-11-23T22:02:00Z",
            reverse_geo="Norwalk, CT",
            geofence_ids=["g2"],
            geofence_names=["WIN Norwalk"],
            status="In service",
            status_raw="In service",
        ),
        AssetSnapshot(
            id="3",
            name="WFC448812",
            asset_type="trailer",
            tags=["WFC"],
            latitude=41.18,
            longitude=-73.13,
            gps_time="2026-11-23T22:03:00Z",
            reverse_geo="Bridgeport, CT",
            geofence_ids=["g3"],
            geofence_names=["Bridgeport WTE"],
            status="Out of service",
            status_raw="Out of service",
        ),
        AssetSnapshot(
            id="4",
            name="WFT991100",
            asset_type="trailer",
            tags=["WFT"],
            latitude=41.05,
            longitude=-73.55,
            gps_time="2026-11-23T22:04:00Z",
            reverse_geo="Stamford, CT",
            geofence_ids=[],
            geofence_names=[],
            status="Out of service",
            status_raw="Out of service",
        ),
        AssetSnapshot(
            id="5",
            name="WFC440001",
            asset_type="trailer",
            tags=["WFC"],
            latitude=41.2781,
            longitude=-72.8201,
            gps_time="2026-11-23T22:05:00Z",
            reverse_geo="Orange, CT",
            geofence_ids=["g1"],
            geofence_names=["Town of Orange"],
            status="In service",
            status_raw="In service",
        ),
    ]

    buckets = [
        GeofenceBucket(
            id="g1",
            name="Town of Orange",
            assets=[assets[0], assets[4]],
        ),
        GeofenceBucket(id="g2", name="WIN Norwalk", assets=[assets[1]]),
        GeofenceBucket(id="g3", name="Bridgeport WTE", assets=[assets[2]]),
        GeofenceBucket(id="g4", name="WIN Somers", assets=[]),
        GeofenceBucket(id="g5", name="Westchester WTE", assets=[]),
    ]

    report = ReportData(
        title="Geofence End of Day Report",
        subtitle="Assets currently inside each geofence at end of day, with totals by site.",
        generated_at=now,
        snapshot_at=now,
        timezone_label="America/New_York",
        assets=assets,
        geofences=buckets,
        outside=[assets[3]],
        filter_label="tags=WFT, WFC, POT Trailer",
    )

    out = ROOT / "samples" / "geofence-eod-sample.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_report(report), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
