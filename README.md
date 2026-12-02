# WinWaste Geofence End-of-Day Report (Samsara Function)

Samsara Function that builds an **end-of-day HTML report** summarizing which assets are inside each geofence, plus totals. Visual format and color scheme match the WinWaste WFT / WFC / POT Trailer operations report (`Archivo` / `Archivo Narrow`, ink `#1B1917`, signal `#FFAE10`, warm gray background).

## What it produces

On each run (manual, API, or schedule):

1. Resolves tags (default `WFT,WFC,POT Trailer`)
2. Loads Address geofences
3. Snapshots vehicle + trailer GPS
4. Assigns each asset to containing geofence(s)
5. Writes:
   - `geofence-eod/<YYYY-MM-DD>/geofence-eod-report.html`
   - `geofence-eod/<YYYY-MM-DD>/geofence-eod-report.json`
   - `geofence-eod/latest/...` copies
6. Optionally POSTs a summary to `WebhookUrl`

Open the HTML from **Functions → Storage** in the Samsara dashboard.

## Deploy

1. Bundle:

```bash
./scripts/bundle.sh
```

2. In Samsara: **Settings → Developer → Functions → Create**
   - Name: `geofence-eod-report` (≤ 35 chars, immutable)
   - Handler: `entrypoint.main`
   - Upload `dist/geofence-eod-report.zip`
   - Secret: `SAMSARA_API_TOKEN` (scopes: Read Vehicles, Read Trailer Statistics, Read Addresses, Read Tags)
   - Event parameters: copy from `functions/geofence-eod-report/import.metadata.json`
3. Enable a daily schedule (for example end of business day in `America/New_York`).

GitHub Importer can also load `functions/geofence-eod-report/` via `import.metadata.json`.

## Event parameters

| Parameter | Default | Purpose |
|-----------|---------|---------|
| `TagNames` | `WFT,WFC,POT Trailer` | Filter assets by tag name |
| `TagIds` | _(empty)_ | Optional explicit tag IDs (overrides names) |
| `AddressTagIds` | _(empty)_ | Limit which Address geofences are considered |
| `IncludeVehicles` | `1` | Include vehicle GPS snapshot |
| `IncludeTrailers` | `1` | Include trailer GPS snapshot |
| `IncludeEmptyGeofences` | `1` | Keep zero-count geofences in the report |
| `PreferApiAddress` | `1` | Prefer vehicle stats `gps.address` when present |
| `IncludeAssetStatus` | `1` | Include status column from the Maintenance Status attribute |
| `StatusAttributeName` | `Maintenance Status` | Attribute name to read (`In service` / `Out of service`) |
| `Timezone` | `America/New_York` | Display timezone |
| `SnapshotTime` | _(now)_ | Optional RFC 3339 historical snapshot |
| `ReportTitle` / `ReportSubtitle` | WinWaste-style copy | Report headings |
| `StoragePrefix` | `geofence-eod` | Storage key prefix |
| `WebhookUrl` | _(empty)_ | Optional JSON webhook |

## Local sample + tests

```bash
python3 scripts/render_sample.py
# opens samples/geofence-eod-sample.html

python3 -m pytest -q
```

## Membership logic

- **Vehicles:** use `gps.address` from `/fleet/vehicles/stats` when available; otherwise point-in-geofence.
- **Trailers:** compute point-in-circle / point-in-polygon against Address geofences from latest GPS.
- Overlapping geofences list every match.
- Assets with GPS but no geofence hit appear under **Outside geofence**.

## Status column

Status comes from the asset attribute named **Maintenance Status** (override with `StatusAttributeName`), loaded via `GET /assets?includeAttributes=true`.

Expected values:

- `In service`
- `Out of service`

Missing/blank values show as **Unknown**.

Token scopes: **Read Assets** (for attributes), plus Read Vehicles / Trailer Statistics / Addresses / Tags.
