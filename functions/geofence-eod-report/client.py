"""Thin Samsara REST client used by the geofence EOD report Function."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from samsarafnlogs import log


class SamsaraApiError(RuntimeError):
    def __init__(self, status_code: int, body: str, path: str):
        self.status_code = status_code
        self.body = body
        self.path = path
        super().__init__(f"Samsara API {status_code} on {path}: {body[:500]}")


class SamsaraClient:
    def __init__(self, token: str, api_base: str, sleep: Callable[[float], None] = time.sleep):
        self.token = token
        self.api_base = api_base.rstrip("/")
        self.sleep = sleep

    def request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        timeout: int = 60,
    ) -> dict[str, Any]:
        params: list[tuple[str, str]] = []
        if query:
            for key, value in query.items():
                if value is None or value == "":
                    continue
                if isinstance(value, (list, tuple)):
                    params.append((key, ",".join(str(v) for v in value)))
                else:
                    params.append((key, str(value)))

        url = f"{self.api_base}{path}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"

        data = None
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        }
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            raise SamsaraApiError(exc.code, raw, path) from exc

    def paginate(
        self,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        data_key: str = "data",
        limit: int = 512,
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        after: str | None = None
        base_query = dict(query or {})
        base_query["limit"] = limit

        while True:
            page_query = dict(base_query)
            if after:
                page_query["after"] = after
            payload = self.request("GET", path, query=page_query)
            chunk = payload.get(data_key) or []
            items.extend(chunk)
            pagination = payload.get("pagination") or {}
            if not pagination.get("hasNextPage"):
                break
            after = pagination.get("endCursor")
            if not after:
                break
            # Stay well under typical Tier-1 rate limits.
            self.sleep(0.05)

        log(f"Fetched {len(items)} items from {path}")
        return items

    def list_tags(self) -> list[dict[str, Any]]:
        return self.paginate("/tags")

    def list_addresses(self, *, tag_ids: list[str] | None = None) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if tag_ids:
            query["tagIds"] = tag_ids
        return self.paginate("/addresses", query=query)

    def list_vehicle_gps(
        self,
        *,
        tag_ids: list[str] | None = None,
        time_iso: str | None = None,
        include_engine_states: bool = True,
    ) -> list[dict[str, Any]]:
        types = "gps,engineStates" if include_engine_states else "gps"
        query: dict[str, Any] = {"types": types}
        if tag_ids:
            query["tagIds"] = tag_ids
        if time_iso:
            query["time"] = time_iso
        return self.paginate("/fleet/vehicles/stats", query=query)

    def list_asset_status_readings(
        self,
        *,
        entity_ids: list[str] | None = None,
        as_of_time: str | None = None,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {
            "readingIds": "assetStatus",
            "entityType": "asset",
        }
        if as_of_time:
            query["asOfTime"] = as_of_time
        if not entity_ids:
            return self.paginate("/readings/latest", query=query)

        rows: list[dict[str, Any]] = []
        # Keep URL length reasonable; batch entity IDs.
        batch_size = 50
        for i in range(0, len(entity_ids), batch_size):
            batch = entity_ids[i : i + batch_size]
            batch_query = dict(query)
            batch_query["entityIds"] = batch
            rows.extend(self.paginate("/readings/latest", query=batch_query))
        return rows

    def list_trailer_gps(
        self,
        *,
        tag_ids: list[str] | None = None,
        time_iso: str | None = None,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"types": "gps"}
        if tag_ids:
            query["tagIds"] = tag_ids
        if time_iso:
            query["time"] = time_iso
        # Beta trailer snapshot endpoint.
        return self.paginate("/beta/fleet/trailers/stats", query=query)

    def list_vehicles(self, *, tag_ids: list[str] | None = None) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if tag_ids:
            query["tagIds"] = tag_ids
        return self.paginate("/fleet/vehicles", query=query)

    def list_trailers(self, *, tag_ids: list[str] | None = None) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if tag_ids:
            query["tagIds"] = tag_ids
        return self.paginate("/fleet/trailers", query=query)
