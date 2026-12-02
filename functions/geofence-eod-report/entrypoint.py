"""Samsara Function: end-of-day geofence membership report (WinWaste styling)."""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from client import SamsaraApiError, SamsaraClient
from geofence import Geofence, containing_geofences, parse_geofence
from report_html import (
    AssetSnapshot,
    GeofenceBucket,
    ReportData,
    dumps_summary,
    render_report,
)
from samsarafnlogs import log, setup_logger_once
from samsarafnregion import get_region
from samsarafnsecrets import get_secrets
from status import (
    DEFAULT_STATUS_ATTRIBUTE_NAME,
    attribute_string_value,
    resolve_attribute_status,
)

try:
    from samsarafnstorage import get_storage
except Exception:  # pragma: no cover - local dry runs without AWS
    get_storage = None  # type: ignore


DEFAULT_TAG_NAMES = "WFT,WFC,POT Trailer"


def _truthy(value: str | None, default: bool = True) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "yes", "y", "on", "t" "rue"}


def _csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def _api_token(secrets: dict[str, str]) -> str:
    for key in ("SAMSARA_API_TOKEN", "SAMSARA_KEY", "SAMSARA_API_KEY"):
        token = secrets.get(key)
        if token:
            return token
    raise RuntimeError(
        "Missing Samsara API token secret. Configure SAMSARA_API_TOKEN on the Function."
    )


def _resolve_tag_ids(client: SamsaraClient, event: dict[str, str]) -> tuple[list[str], str]:
    explicit = _csv(event.get("TagIds"))
    names = _csv(event.get("TagNames", DEFAULT_TAG_NAMES))
    if explicit:
        return explicit, f"tagIds={','.join(explicit)}"

    if not names:
        return [], "all assets"

    tags = client.list_tags()
    by_name = {str(tag.get("name", "")).strip().lower(): str(tag.get("id")) for tag in tags}
    resolved: list[str] = []
    missing: list[str] = []
    for name in names:
        tag_id = by_name.get(name.lower())
        if tag_id:
            resolved.append(tag_id)
        else:
            missing.append(name)
    if missing:
        log(f"Tag names not found and will be skipped: {missing}", level="warn")
    if not resolved:
        raise RuntimeError(f"None of the requested tag names resolved: {names}")
    return resolved, f"tags={', '.join(names)}"


def _tag_names_for_entity(entity: dict[str, Any]) -> list[str]:
    tags = entity.get("tags") or []
    names: list[str] = []
    for tag in tags:
        if isinstance(tag, dict) and tag.get("name"):
            names.append(str(tag["name"]))
        elif isinstance(tag, str):
            names.append(tag)
    return names


def _gps_fields(entity: dict[str, Any]) -> tuple[float | None, float | None, str | None, str, float | None, list[str], list[str]]:
    gps = entity.get("gps") or {}
    if isinstance(gps, list):
        gps = gps[0] if gps else {}

    lat = gps.get("latitude")
    lon = gps.get("longitude")
    gps_time = gps.get("time")
    reverse = ""
    reverse_geo = gps.get("reverseGeo") or {}
    if isinstance(reverse_geo, dict):
        reverse = str(reverse_geo.get("formattedLocation") or "")
    speed = gps.get("speedMilesPerHour")

    # Vehicle stats may already include Address/geofence membership.
    address = gps.get("address") or {}
    geo_ids: list[str] = []
    geo_names: list[str] = []
    if isinstance(address, dict) and address.get("id"):
        geo_ids.append(str(address["id"]))
        if address.get("name"):
            geo_names.append(str(address["name"]))

    return (
        float(lat) if lat is not None else None,
        float(lon) if lon is not None else None,
        str(gps_time) if gps_time else None,
        reverse,
        float(speed) if speed is not None else None,
        geo_ids,
        geo_names,
    )


def _tag_index(entities: list[dict[str, Any]]) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for entity in entities:
        entity_id = str(entity.get("id") or "")
        if not entity_id:
            continue
        index[entity_id] = _tag_names_for_entity(entity)
    return index


def _snapshots_from_stats(
    rows: list[dict[str, Any]],
    *,
    asset_type: str,
    geofences: list[Geofence],
    prefer_api_address: bool,
    tags_by_id: dict[str, list[str]] | None = None,
) -> list[AssetSnapshot]:
    snapshots: list[AssetSnapshot] = []
    by_id = {g.id: g for g in geofences}
    tags_by_id = tags_by_id or {}

    for row in rows:
        asset_id = str(row.get("id") or "")
        name = str(row.get("name") or asset_id)
        lat, lon, gps_time, reverse, speed, api_ids, api_names = _gps_fields(row)

        geo_ids: list[str] = []
        geo_names: list[str] = []
        if prefer_api_address and api_ids:
            geo_ids = api_ids
            geo_names = api_names or [by_id[i].name for i in api_ids if i in by_id]
        elif lat is not None and lon is not None:
            matches = containing_geofences(lat, lon, geofences)
            geo_ids = [m.id for m in matches]
            geo_names = [m.name for m in matches]

        tags = _tag_names_for_entity(row) or tags_by_id.get(asset_id, [])
        snapshots.append(
            AssetSnapshot(
                id=asset_id,
                name=name,
                asset_type=asset_type,
                tags=tags,
                latitude=lat,
                longitude=lon,
                gps_time=gps_time,
                reverse_geo=reverse,
                speed_mph=speed,
                geofence_ids=geo_ids,
                geofence_names=geo_names,
                status="Unknown",
                status_raw="unknown",
            )
        )
    return snapshots


def _status_index_from_assets(
    rows: list[dict[str, Any]],
    *,
    attribute_name: str,
) -> dict[str, str]:
    index: dict[str, str] = {}
    for row in rows:
        entity_id = str(row.get("id") or "")
        if not entity_id:
            continue
        value = attribute_string_value(row.get("attributes") or [], attribute_name)
        if value is not None and str(value).strip() != "":
            index[entity_id] = str(value)
    return index


def _apply_attribute_status(
    assets: list[AssetSnapshot],
    status_by_id: dict[str, str],
) -> None:
    for asset in assets:
        raw = status_by_id.get(asset.id)
        label, status_raw = resolve_attribute_status(raw)
        asset.status = label
        asset.status_raw = status_raw


def build_report(
    *,
    client: SamsaraClient,
    event: dict[str, str],
    now: datetime | None = None,
) -> ReportData:
    now = now or datetime.now(timezone.utc)
    tz_name = event.get("Timezone") or "America/New_York"
    try:
        tz = ZoneInfo(tz_name)
    except Exception as exc:
        raise RuntimeError(f"Invalid Timezone '{tz_name}'") from exc

    snapshot_raw = (event.get("SnapshotTime") or "").strip()
    if snapshot_raw:
        snapshot_at = datetime.fromisoformat(snapshot_raw.replace("Z", "+00:00"))
        if snapshot_at.tzinfo is None:
            snapshot_at = snapshot_at.replace(tzinfo=timezone.utc)
    else:
        snapshot_at = now

    tag_ids, filter_label = _resolve_tag_ids(client, event)
    include_vehicles = _truthy(event.get("IncludeVehicles"), True)
    include_trailers = _truthy(event.get("IncludeTrailers"), True)
    include_empty = _truthy(event.get("IncludeEmptyGeofences"), True)
    prefer_api_address = _truthy(event.get("PreferApiAddress"), True)

    address_tag_ids = _csv(event.get("AddressTagIds"))
    addresses = client.list_addresses(tag_ids=address_tag_ids or None)
    geofences = [g for g in (parse_geofence(a) for a in addresses) if g is not None]
    log(f"Loaded {len(geofences)} geofences from {len(addresses)} addresses")

    assets: list[AssetSnapshot] = []
    snapshot_iso = snapshot_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

    if include_vehicles:
        vehicle_tags = _tag_index(client.list_vehicles(tag_ids=tag_ids or None))
        vehicle_rows = client.list_vehicle_gps(
            tag_ids=tag_ids or None,
            time_iso=snapshot_iso if snapshot_raw else None,
        )
        assets.extend(
            _snapshots_from_stats(
                vehicle_rows,
                asset_type="vehicle",
                geofences=geofences,
                prefer_api_address=prefer_api_address,
                tags_by_id=vehicle_tags,
            )
        )

    if include_trailers:
        trailer_tags = _tag_index(client.list_trailers(tag_ids=tag_ids or None))
        trailer_rows = client.list_trailer_gps(
            tag_ids=tag_ids or None,
            time_iso=snapshot_iso if snapshot_raw else None,
        )
        assets.extend(
            _snapshots_from_stats(
                trailer_rows,
                asset_type="trailer",
                geofences=geofences,
                prefer_api_address=False,  # trailer GPS typically lacks address book id
                tags_by_id=trailer_tags,
            )
        )

    # De-dupe by asset id if an entity somehow appears twice.
    deduped: dict[str, AssetSnapshot] = {}
    for asset in assets:
        deduped[asset.id or asset.name] = asset
    assets = list(deduped.values())

    include_status = _truthy(event.get("IncludeAssetStatus"), True)
    status_attribute_name = (
        event.get("StatusAttributeName") or DEFAULT_STATUS_ATTRIBUTE_NAME
    ).strip() or DEFAULT_STATUS_ATTRIBUTE_NAME
    if include_status and assets:
        try:
            asset_rows = client.list_assets(
                tag_ids=tag_ids or None,
                include_attributes=True,
                ids=[a.id for a in assets if a.id],
            )
            status_by_id = _status_index_from_assets(
                asset_rows,
                attribute_name=status_attribute_name,
            )
            _apply_attribute_status(assets, status_by_id)
            log(
                f"Applied '{status_attribute_name}' attribute for "
                f"{len(status_by_id)}/{len(assets)} assets"
            )
        except SamsaraApiError as exc:
            log(
                f"Unable to load '{status_attribute_name}' attribute "
                f"({exc.status_code}); leaving status as Unknown",
                level="warn",
            )

    buckets: dict[str, GeofenceBucket] = {
        g.id: GeofenceBucket(
            id=g.id,
            name=g.name,
            formatted_address=g.formatted_address,
        )
        for g in geofences
    }
    outside: list[AssetSnapshot] = []
    for asset in assets:
        if not asset.geofence_ids:
            outside.append(asset)
            continue
        for geo_id, geo_name in zip(asset.geofence_ids, asset.geofence_names):
            bucket = buckets.get(geo_id)
            if bucket is None:
                bucket = GeofenceBucket(id=geo_id, name=geo_name)
                buckets[geo_id] = bucket
            bucket.assets.append(asset)

    geofence_list = sorted(buckets.values(), key=lambda b: (-b.count, b.name.lower()))
    if not include_empty:
        geofence_list = [b for b in geofence_list if b.count > 0]

    title = event.get("ReportTitle") or "Geofence End of Day Report"
    subtitle = event.get("ReportSubtitle") or (
        "Assets currently inside each geofence at end of day, with totals by site."
    )

    return ReportData(
        title=title,
        subtitle=subtitle,
        generated_at=now.astimezone(tz),
        snapshot_at=snapshot_at.astimezone(tz),
        timezone_label=tz_name,
        assets=sorted(assets, key=lambda a: a.name.lower()),
        geofences=geofence_list,
        outside=sorted(outside, key=lambda a: a.name.lower()),
        filter_label=filter_label,
    )


def _maybe_store(report: ReportData, html: str, summary_json: str, event: dict[str, str]) -> dict[str, str]:
    if get_storage is None or not os.environ.get("SamsaraFunctionStorageName"):
        log("Storage unavailable; skipping artifact upload", level="warn")
        return {}

    stamp = report.snapshot_at.strftime("%Y-%m-%d")
    prefix = (event.get("StoragePrefix") or "geofence-eod").strip().strip("/")
    html_key = f"{prefix}/{stamp}/geofence-eod-report.html"
    json_key = f"{prefix}/{stamp}/geofence-eod-report.json"
    latest_html = f"{prefix}/latest/geofence-eod-report.html"
    latest_json = f"{prefix}/latest/geofence-eod-report.json"

    storage = get_storage()
    storage.put(Key=html_key, Body=html.encode("utf-8"), ContentType="text/html; charset=utf-8")
    storage.put(Key=json_key, Body=summary_json.encode("utf-8"), ContentType="application/json")
    storage.put(Key=latest_html, Body=html.encode("utf-8"), ContentType="text/html; charset=utf-8")
    storage.put(Key=latest_json, Body=summary_json.encode("utf-8"), ContentType="application/json")
    log(f"Stored report artifacts at {html_key} and {json_key}")
    return {
        "htmlKey": html_key,
        "jsonKey": json_key,
        "latestHtmlKey": latest_html,
        "latestJsonKey": latest_json,
    }


def _maybe_webhook(event: dict[str, str], summary: dict[str, Any], artifact_keys: dict[str, str]) -> None:
    url = (event.get("WebhookUrl") or "").strip()
    if not url:
        return
    payload = {
        "message": (
            f"Geofence EOD: {summary['totals']['assets']} assets, "
            f"{summary['totals']['insideGeofence']} inside, "
            f"{summary['totals']['outsideGeofence']} outside, "
            f"{summary['totals']['geofencesOccupied']} geofences occupied"
        ),
        "summary": summary,
        "artifacts": artifact_keys,
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        log(f"Webhook posted status={response.status}")


def main(event, _):
    setup_logger_once(event)
    corr = event.get("SamsaraFunctionCorrelationId", "")
    log(f"Geofence EOD report started ({event.get('SamsaraFunctionTriggerSource')})")

    secrets = get_secrets()
    token = _api_token(secrets)
    client = SamsaraClient(token=token, api_base=get_region().to_api_url())

    report = build_report(client=client, event=event)
    html = render_report(report)
    summary_json = dumps_summary(report)
    summary = json.loads(summary_json)

    artifact_keys = _maybe_store(report, html, summary_json, event)
    _maybe_webhook(event, summary, artifact_keys)

    result = {
        "correlationId": corr,
        "totals": summary["totals"],
        "artifacts": artifact_keys,
        "timezone": report.timezone_label,
        "snapshotAt": report.snapshot_at.isoformat(),
    }
    log("Geofence EOD report finished", result)
    return result
