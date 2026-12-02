"""Point-in-geofence helpers for circular and polygonal Samsara addresses."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable

try:
    from geopy import distance as _geopy_distance
except ImportError:  # pragma: no cover - local unit tests without geopy
    _geopy_distance = None


@dataclass(frozen=True)
class Geofence:
    id: str
    name: str
    kind: str  # "circle" | "polygon" | "unknown"
    center: tuple[float, float] | None = None
    radius_meters: float | None = None
    vertices: tuple[tuple[float, float], ...] = ()
    formatted_address: str = ""

    @property
    def slug(self) -> str:
        return "".join(ch if ch.isalnum() else "-" for ch in self.name).strip("-") or self.id


def parse_geofence(address: dict[str, Any]) -> Geofence | None:
    geo = address.get("geofence") or {}
    address_id = str(address.get("id") or "")
    name = str(address.get("name") or address_id or "Unnamed")
    formatted = str(address.get("formattedAddress") or "")

    circle = geo.get("circle")
    if isinstance(circle, dict) and circle.get("radiusMeters") is not None:
        lat = circle.get("latitude", address.get("latitude"))
        lon = circle.get("longitude", address.get("longitude"))
        if lat is None or lon is None:
            return None
        return Geofence(
            id=address_id,
            name=name,
            kind="circle",
            center=(float(lat), float(lon)),
            radius_meters=float(circle["radiusMeters"]),
            formatted_address=formatted,
        )

    polygon = geo.get("polygon") or {}
    vertices_raw = polygon.get("vertices") or []
    vertices: list[tuple[float, float]] = []
    for vertex in vertices_raw:
        if vertex is None:
            continue
        lat = vertex.get("latitude")
        lon = vertex.get("longitude")
        if lat is None or lon is None:
            continue
        vertices.append((float(lat), float(lon)))
    if len(vertices) >= 3:
        return Geofence(
            id=address_id,
            name=name,
            kind="polygon",
            vertices=tuple(vertices),
            formatted_address=formatted,
        )

    return None


def _haversine_meters(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def point_in_circle(
    lat: float, lon: float, center: tuple[float, float], radius_meters: float
) -> bool:
    if _geopy_distance is not None:
        meters = _geopy_distance.distance((lat, lon), center).meters
    else:
        meters = _haversine_meters((lat, lon), center)
    return meters <= radius_meters


def point_in_polygon(lat: float, lon: float, vertices: Iterable[tuple[float, float]]) -> bool:
    """Ray casting. Vertices are (lat, lon); adequate for yard-scale geofences."""
    pts = list(vertices)
    if len(pts) < 3:
        return False

    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        lat_i, lon_i = pts[i]
        lat_j, lon_j = pts[j]
        straddles = (lat_i > lat) != (lat_j > lat)
        if straddles:
            denom = (lat_j - lat_i) or 1e-15
            cross_lon = (lon_j - lon_i) * (lat - lat_i) / denom + lon_i
            if lon < cross_lon:
                inside = not inside
        j = i
    return inside


def containing_geofences(
    lat: float, lon: float, geofences: Iterable[Geofence]
) -> list[Geofence]:
    matches: list[Geofence] = []
    for geo in geofences:
        if geo.kind == "circle" and geo.center is not None and geo.radius_meters is not None:
            if point_in_circle(lat, lon, geo.center, geo.radius_meters):
                matches.append(geo)
        elif geo.kind == "polygon" and geo.vertices:
            if point_in_polygon(lat, lon, geo.vertices):
                matches.append(geo)
    return matches
