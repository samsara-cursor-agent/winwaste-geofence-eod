"""WinWaste-styled HTML renderer for the geofence end-of-day report."""
from __future__ import annotations

import html
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from status import status_class


LOGO_PATH = Path(__file__).with_name("samsara_logo_datauri.txt")


def _logo_src() -> str:
    if LOGO_PATH.exists():
        return LOGO_PATH.read_text().strip()
    return ""


@dataclass
class AssetSnapshot:
    id: str
    name: str
    asset_type: str  # vehicle | trailer
    tags: list[str] = field(default_factory=list)
    latitude: float | None = None
    longitude: float | None = None
    gps_time: str | None = None
    reverse_geo: str = ""
    speed_mph: float | None = None
    geofence_ids: list[str] = field(default_factory=list)
    geofence_names: list[str] = field(default_factory=list)
    status: str = "Unknown"
    status_raw: str = "unknown"

    @property
    def primary_tag(self) -> str:
        return self.tags[0] if self.tags else self.asset_type.title()

    @property
    def tag_class(self) -> str:
        raw = self.primary_tag.replace(" ", "-")
        return "".join(ch if ch.isalnum() or ch == "-" else "" for ch in raw)


@dataclass
class GeofenceBucket:
    id: str
    name: str
    formatted_address: str = ""
    assets: list[AssetSnapshot] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.assets)


@dataclass
class ReportData:
    title: str
    subtitle: str
    generated_at: datetime
    snapshot_at: datetime
    timezone_label: str
    assets: list[AssetSnapshot]
    geofences: list[GeofenceBucket]
    outside: list[AssetSnapshot]
    filter_label: str = ""

    @property
    def total_assets(self) -> int:
        return len(self.assets)

    @property
    def inside_count(self) -> int:
        return sum(1 for a in self.assets if a.geofence_ids)

    @property
    def outside_count(self) -> int:
        return len(self.outside)

    @property
    def occupied_geofences(self) -> int:
        return sum(1 for g in self.geofences if g.count > 0)

    @property
    def empty_geofences(self) -> int:
        return sum(1 for g in self.geofences if g.count == 0)


CSS = """
    :root {
      --ink: #1B1917;
      --white: #FFFFFF;
      --signal: #FFAE10;
      --bg: #F3F2F0;
      --panel: #FFFFFF;
      --muted: #6B6762;
      --line: #E3E1DC;
      --line-strong: #1B1917;
      --header: #1B1917;
      --row-hover: #FFF8EB;
      --wft: #1B1917;
      --wfc: #3D3A36;
      --pot: #5C5852;
      --vehicle: #1B1917;
      --trailer: #3D3A36;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      color: var(--ink);
      background: var(--bg);
      font-family: "Archivo", "Helvetica Neue", Arial, sans-serif;
      font-size: 15px;
      line-height: 1.45;
      -webkit-font-smoothing: antialiased;
    }
    .topbar {
      background: var(--header);
      color: var(--white);
      border-bottom: 4px solid var(--signal);
    }
    .topbar-inner {
      max-width: 1280px;
      margin: 0 auto;
      padding: 18px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 14px;
    }
    .brand-logo {
      display: block;
      height: 32px;
      width: auto;
    }
    .brand-divider {
      width: 1px;
      height: 18px;
      background: rgba(255,255,255,0.28);
      align-self: center;
    }
    .brand-product {
      font-size: 0.82rem;
      letter-spacing: 0.04em;
      color: rgba(255,255,255,0.78);
      text-transform: uppercase;
    }
    .topbar-meta {
      font-size: 0.82rem;
      color: rgba(255,255,255,0.72);
      text-align: right;
    }
    .topbar-meta strong { color: var(--signal); font-weight: 600; }
    main { max-width: 1280px; margin: 0 auto; padding: 36px 24px 72px; }
    .hero {
      display: grid;
      gap: 12px;
      margin-bottom: 28px;
      padding-bottom: 24px;
      border-bottom: 1px solid var(--line);
    }
    .eyebrow {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--muted);
    }
    .eyebrow::before {
      content: "";
      width: 10px;
      height: 10px;
      background: var(--signal);
    }
    h1 {
      margin: 0;
      font-family: "Archivo Narrow", "Archivo", sans-serif;
      font-weight: 700;
      font-size: clamp(1.9rem, 3.4vw, 2.6rem);
      letter-spacing: -0.01em;
      line-height: 1.1;
    }
    .sub {
      margin: 0;
      max-width: 62ch;
      color: var(--muted);
      font-size: 1rem;
    }
    .meta {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 8px;
    }
    .chip {
      display: inline-flex;
      gap: 6px;
      align-items: center;
      padding: 6px 10px;
      background: var(--white);
      border: 1px solid var(--line);
      font-size: 0.8rem;
      color: var(--muted);
    }
    .chip strong { color: var(--ink); font-weight: 600; }
    .cards {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 12px;
      margin: 0 0 32px;
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--line);
      border-top: 3px solid var(--signal);
      padding: 16px 18px;
    }
    .card .label {
      font-size: 0.7rem;
      font-weight: 700;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--muted);
    }
    .card .value {
      margin-top: 6px;
      font-family: "Archivo Narrow", "Archivo", sans-serif;
      font-size: 1.85rem;
      font-weight: 700;
      color: var(--ink);
      letter-spacing: -0.02em;
    }
    .tag-summaries {
      display: grid;
      gap: 14px;
      margin: 0 0 36px;
    }
    .tag-summaries > .section-label {
      margin: 4px 0 0;
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--muted);
    }
    .tag-summary {
      background: var(--panel);
      border: 1px solid var(--line);
      border-left: 4px solid var(--signal);
      padding: 16px 18px 14px;
    }
    .tag-summary.empty {
      opacity: 0.72;
      border-left-color: var(--line);
    }
    .tag-summary-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--line);
    }
    .tag-summary-count {
      font-size: 0.8rem;
      color: var(--muted);
    }
    .asset-pills {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .asset-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 6px 10px;
      background: var(--bg);
      border: 1px solid var(--line);
      font-size: 0.82rem;
    }
    .asset-pill strong { font-weight: 600; }
    .section-head {
      display: flex;
      align-items: flex-end;
      justify-content: space-between;
      gap: 16px;
      margin: 8px 0 12px;
      flex-wrap: wrap;
    }
    h2 {
      margin: 0;
      font-family: "Archivo Narrow", "Archivo", sans-serif;
      font-size: 1.25rem;
      font-weight: 700;
      letter-spacing: 0.02em;
      text-transform: uppercase;
    }
    .section-tools {
      display: flex;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      margin-left: auto;
    }
    .search {
      display: flex;
      align-items: center;
      gap: 8px;
      background: var(--white);
      border: 1px solid var(--line);
      padding: 8px 12px;
      min-width: min(320px, 100%);
    }
    .search:focus-within { border-color: var(--ink); box-shadow: inset 0 -2px 0 var(--signal); }
    .search label {
      font-size: 0.68rem;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      white-space: nowrap;
    }
    .search input {
      border: 0;
      outline: 0;
      width: 100%;
      min-width: 140px;
      font: inherit;
      font-size: 0.92rem;
      color: var(--ink);
      background: transparent;
    }
    .search input::placeholder { color: #9A9690; }
    .filter-count {
      font-size: 0.8rem;
      color: var(--muted);
      white-space: nowrap;
    }
    .filter-count strong { color: var(--ink); }
    tr[hidden] { display: none; }
    .hint { font-size: 0.8rem; color: var(--muted); font-weight: 400; }
    .table-wrap {
      border: 1px solid var(--line);
      background: var(--panel);
      overflow: auto;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.9rem;
      min-width: 920px;
    }
    th, td {
      padding: 12px 14px;
      text-align: left;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
    }
    th {
      position: sticky;
      top: 0;
      z-index: 1;
      background: var(--ink);
      color: rgba(255,255,255,0.78);
      font-size: 0.68rem;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      cursor: pointer;
      user-select: none;
      white-space: nowrap;
    }
    th:hover { color: var(--white); }
    th[aria-sort="ascending"]::after,
    th[aria-sort="descending"]::after {
      color: var(--signal);
      margin-left: 4px;
    }
    th[aria-sort="ascending"]::after { content: " ↑"; }
    th[aria-sort="descending"]::after { content: " ↓"; }
    th:not([aria-sort])::after { content: " ↕"; opacity: 0.35; margin-left: 4px; }
    tr:last-child td { border-bottom: 0; }
    tr:hover td { background: var(--row-hover); }
    .asset-cell { display: flex; flex-direction: column; gap: 6px; }
    .asset-name { font-weight: 600; }
    .tag {
      display: inline-flex;
      width: fit-content;
      align-items: center;
      gap: 6px;
      padding: 2px 8px;
      font-size: 0.68rem;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--white);
      background: var(--ink);
      border-left: 3px solid var(--signal);
      white-space: nowrap;
    }
    .tag.WFT { background: var(--wft); }
    .tag.WFC { background: var(--wfc); }
    .tag.POT-Trailer { background: var(--pot); }
    .tag.Vehicle { background: var(--vehicle); }
    .tag.Trailer { background: var(--trailer); }
    .status {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 2px 8px;
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      border: 1px solid var(--line);
      background: var(--bg);
      color: var(--ink);
      white-space: nowrap;
    }
    .status::before {
      content: "";
      width: 8px;
      height: 8px;
      background: var(--muted);
    }
    .status.status-active::before { background: var(--signal); }
    .status.status-idle::before { background: #C48A1A; }
    .status.status-stopped::before { background: var(--ink); }
    .status.status-unknown::before { background: #9A9690; }
    .num { font-variant-numeric: tabular-nums; white-space: nowrap; font-weight: 600; }
    .muted { color: var(--muted); }
    .note {
      margin-top: 18px;
      padding: 14px 16px;
      background: var(--white);
      border: 1px solid var(--line);
      border-left: 3px solid var(--signal);
      color: var(--muted);
      font-size: 0.85rem;
    }
    footer {
      max-width: 1280px;
      margin: 0 auto;
      padding: 0 24px 40px;
      color: var(--muted);
      font-size: 0.75rem;
    }
    footer a { color: var(--ink); }
    @media (max-width: 900px) {
      .cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .topbar-meta { text-align: left; }
    }
"""


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _fmt_dt(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S %Z")


def _fmt_coord(lat: float | None, lon: float | None) -> str:
    if lat is None or lon is None:
        return "—"
    return f"{lat:.5f}, {lon:.5f}"


def render_report(data: ReportData) -> str:
    logo = _logo_src()
    occupied = [g for g in data.geofences if g.count > 0]
    empty = [g for g in data.geofences if g.count == 0]

    cards = [
        ("Assets", data.total_assets),
        ("Inside geofence", data.inside_count),
        ("Outside geofence", data.outside_count),
        ("Geofences occupied", data.occupied_geofences),
        ("Empty geofences", data.empty_geofences),
    ]
    cards_html = "".join(
        f"""<div class="card">
          <div class="label">{_esc(label)}</div>
          <div class="value">{_esc(value)}</div>
        </div>"""
        for label, value in cards
    )

    summary_blocks: list[str] = []
    for bucket in occupied:
        pills = "".join(
            f"""<span class="asset-pill"><span class="tag {_esc(a.tag_class)}">{_esc(a.primary_tag)}</span><strong>{_esc(a.name)}</strong><span class="status {status_class(a.status)}">{_esc(a.status)}</span></span>"""
            for a in sorted(bucket.assets, key=lambda x: x.name.lower())
        ) or '<span class="muted">No assets</span>'
        summary_blocks.append(
            f"""<article class="tag-summary">
          <div class="tag-summary-head">
            <span class="tag">{_esc(bucket.name)}</span>
            <span class="tag-summary-count">{bucket.count} asset{"s" if bucket.count != 1 else ""}</span>
          </div>
          <div class="asset-pills">{pills}</div>
        </article>"""
        )

    for bucket in empty:
        summary_blocks.append(
            f"""<article class="tag-summary empty">
          <div class="tag-summary-head">
            <span class="tag">{_esc(bucket.name)}</span>
            <span class="tag-summary-count">0 assets</span>
          </div>
          <div class="muted">No assets inside this geofence at snapshot time.</div>
        </article>"""
        )

    if data.outside:
        pills = "".join(
            f"""<span class="asset-pill"><span class="tag {_esc(a.tag_class)}">{_esc(a.primary_tag)}</span><strong>{_esc(a.name)}</strong><span class="status {status_class(a.status)}">{_esc(a.status)}</span></span>"""
            for a in sorted(data.outside, key=lambda x: x.name.lower())
        )
        summary_blocks.append(
            f"""<article class="tag-summary">
          <div class="tag-summary-head">
            <span class="tag">Outside geofence</span>
            <span class="tag-summary-count">{len(data.outside)} asset{"s" if len(data.outside) != 1 else ""}</span>
          </div>
          <div class="asset-pills">{pills}</div>
        </article>"""
        )

    detail_rows: list[str] = []
    ordered_assets = sorted(
        data.assets,
        key=lambda a: (
            (a.geofence_names[0].lower() if a.geofence_names else "zzz"),
            a.name.lower(),
        ),
    )
    for asset in ordered_assets:
        geo_label = ", ".join(asset.geofence_names) if asset.geofence_names else "Outside geofence"
        detail_rows.append(
            f"""<tr
          data-asset="{_esc(asset.name.lower())}"
          data-geofence="{_esc(geo_label.lower())}"
          data-status="{_esc(asset.status.lower())}"
          data-type="{_esc(asset.asset_type)}"
          data-lat="{asset.latitude if asset.latitude is not None else ''}"
          data-gps="{_esc(asset.gps_time or '')}">
          <td>
            <div class="asset-cell">
              <span class="tag {_esc(asset.tag_class)}">{_esc(asset.primary_tag)}</span>
              <span class="asset-name">{_esc(asset.name)}</span>
            </div>
          </td>
          <td>{_esc(geo_label)}</td>
          <td><span class="status {status_class(asset.status)}">{_esc(asset.status)}</span></td>
          <td class="num">{_esc(asset.asset_type)}</td>
          <td class="num">{_esc(asset.gps_time or '—')}</td>
          <td class="num">{_esc(_fmt_coord(asset.latitude, asset.longitude))}</td>
          <td class="muted">{_esc(asset.reverse_geo or '—')}</td>
        </tr>"""
        )

    filter_chip = (
        f'<span class="chip"><strong>Filter</strong> {_esc(data.filter_label)}</span>'
        if data.filter_label
        else ""
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Samsara · {_esc(data.title)}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Archivo:ital,wght@0,400;0,600;0,700;1,400&family=Archivo+Narrow:wght@600;700&display=swap" rel="stylesheet" />
  <style>
{CSS}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <img class="brand-logo" src="{_esc(logo)}" alt="Samsara" width="220" height="32" />
        <div class="brand-divider" aria-hidden="1"></div>
        <div class="brand-product">Operations report</div>
      </div>
      <div class="topbar-meta">
        End of day geofence snapshot<br />
        <strong>{_esc(data.timezone_label)}</strong>
      </div>
    </div>
  </header>

  <main>
    <section class="hero">
      <div class="eyebrow">Fleet intelligence</div>
      <h1>{_esc(data.title)}</h1>
      <p class="sub">{_esc(data.subtitle)}</p>
      <div class="meta">
        <span class="chip"><strong>Snapshot</strong> {_esc(_fmt_dt(data.snapshot_at))}</span>
        <span class="chip"><strong>Generated</strong> {_esc(_fmt_dt(data.generated_at))}</span>
        <span class="chip"><strong>Assets</strong> {data.total_assets}</span>
        <span class="chip"><strong>Inside</strong> {data.inside_count}</span>
        {filter_chip}
      </div>
    </section>

    <section class="cards">{cards_html}</section>

    <section class="tag-summaries">
      <div class="section-label">By geofence</div>
      {"".join(summary_blocks) if summary_blocks else '<div class="muted">No geofence membership data.</div>'}
    </section>

    <div class="section-head">
      <div>
        <h2>Asset detail</h2>
        <div class="hint">Click column headers to sort</div>
      </div>
      <div class="section-tools">
        <div class="search">
          <label for="asset-search">Search</label>
          <input id="asset-search" type="search" placeholder="Filter by asset or geofence…" autocomplete="off" />
        </div>
        <div class="filter-count" id="filter-count"><strong>{data.total_assets}</strong> shown</div>
      </div>
    </div>
    <div class="table-wrap">
      <table id="asset-table">
        <thead>
          <tr>
            <th data-type="text" data-key="asset">Asset</th>
            <th data-type="text" data-key="geofence">Geofence</th>
            <th data-type="text" data-key="status">Status</th>
            <th data-type="text" data-key="type">Type</th>
            <th data-type="text" data-key="gps">Last GPS</th>
            <th data-type="text" data-key="lat">Coordinates</th>
            <th data-type="text" data-key="revgeo">Reverse geo</th>
          </tr>
        </thead>
        <tbody>
          {"".join(detail_rows)}
        </tbody>
      </table>
    </div>
    <p class="note">
      Membership is computed from each asset's latest GPS fix against Address geofences
      (circle radius or polygon). Overlapping geofences list every match. Status uses
      Readings assetStatus when available, then vehicle engine state, then GPS speed.
      Use search to filter by asset, geofence, or status. Click a column header to sort;
      click again to reverse.
    </p>
  </main>

  <footer>
    The Samsara name and logos are trademarks of Samsara Inc. and its affiliates.
    Report generated for internal customer operations use.
    <a href="https://www.samsara.com">samsara.com</a>
  </footer>

  <script>
    (function () {{
      const table = document.getElementById("asset-table");
      if (!table) return;
      const tbody = table.tBodies[0];
      const headers = [...table.tHead.rows[0].cells];
      const search = document.getElementById("asset-search");
      const countEl = document.getElementById("filter-count");
      const attrFor = {{
        asset: "data-asset", geofence: "data-geofence", status: "data-status",
        type: "data-type", gps: "data-gps", lat: "data-lat",
      }};
      let activeKey = null, asc = 1;

      function visibleRows() {{
        return [...tbody.rows].filter((row) => !row.hidden);
      }}

      function updateCount() {{
        const n = visibleRows().length;
        const total = tbody.rows.length;
        countEl.innerHTML = n === total
          ? `<strong>${{n}}</strong> shown`
          : `<strong>${{n}}</strong> of ${{total}} shown`;
      }}

      function applyFilter() {{
        const q = (search.value || "").trim().toLowerCase();
        [...tbody.rows].forEach((row) => {{
          const asset = row.getAttribute("data-asset") || "";
          const geo = row.getAttribute("data-geofence") || "";
          const status = row.getAttribute("data-status") || "";
          row.hidden = Boolean(q) && !(asset.includes(q) || geo.includes(q) || status.includes(q));
        }});
        updateCount();
      }}

      search.addEventListener("input", applyFilter);

      headers.forEach((th) => {{
        th.addEventListener("click", () => {{
          const key = th.getAttribute("data-key");
          const type = th.getAttribute("data-type") || "text";
          if (activeKey === key) asc = !asc; else {{ activeKey = key; asc = type === "text" ? 1 : 0; }}
          headers.forEach((h) => h.removeAttribute("aria-sort"));
          th.setAttribute("aria-sort", asc ? "ascending" : "descending");
          const attr = attrFor[key];
          if (!attr) return;
          const rows = [...tbody.rows];
          rows.sort((a, b) => {{
            const av = a.getAttribute(attr) || "";
            const bv = b.getAttribute(attr) || "";
            const cmp = type === "number" ? Number(av) - Number(bv) : av.localeCompare(bv);
            return asc ? cmp : -cmp;
          }});
          rows.forEach((row) => tbody.appendChild(row));
        }});
      }});

      updateCount();
    }})();
  </script>
</body>
</html>
"""


def report_to_summary_dict(data: ReportData) -> dict[str, Any]:
    return {
        "title": data.title,
        "generatedAt": data.generated_at.isoformat(),
        "snapshotAt": data.snapshot_at.isoformat(),
        "timezone": data.timezone_label,
        "totals": {
            "assets": data.total_assets,
            "insideGeofence": data.inside_count,
            "outsideGeofence": data.outside_count,
            "geofencesOccupied": data.occupied_geofences,
            "emptyGeofences": data.empty_geofences,
        },
        "geofences": [
            {
                "id": g.id,
                "name": g.name,
                "assetCount": g.count,
                "assets": [
                    {
                        "id": a.id,
                        "name": a.name,
                        "type": a.asset_type,
                        "tags": a.tags,
                        "status": a.status,
                        "statusRaw": a.status_raw,
                        "gpsTime": a.gps_time,
                        "latitude": a.latitude,
                        "longitude": a.longitude,
                    }
                    for a in g.assets
                ],
            }
            for g in data.geofences
        ],
        "outsideGeofence": [
            {
                "id": a.id,
                "name": a.name,
                "type": a.asset_type,
                "tags": a.tags,
                "status": a.status,
                "statusRaw": a.status_raw,
                "gpsTime": a.gps_time,
                "latitude": a.latitude,
                "longitude": a.longitude,
            }
            for a in data.outside
        ],
    }


def dumps_summary(data: ReportData) -> str:
    return json.dumps(report_to_summary_dict(data), indent=2)
