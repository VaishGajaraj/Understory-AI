"""Small geometry helpers shared by the importers (no raster or projection dependencies)."""

from __future__ import annotations

import math

from shapely.geometry import GeometryCollection, MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry

EARTH_RADIUS_M = 6_378_137.0  # WGS84 semi-major axis


def polygon_parts(geometry: BaseGeometry) -> Polygon | MultiPolygon | None:
    """The polygonal part of a geometry, or None when it has no area.

    Clipping a polygon to an area can return a line or point where the two only
    touch, or a collection mixing those with polygons; only area is a label.
    """
    if isinstance(geometry, Polygon | MultiPolygon):
        return geometry if geometry.area > 0 else None
    if isinstance(geometry, GeometryCollection):
        parts: list[Polygon] = []
        for part in geometry.geoms:
            if isinstance(part, Polygon):
                parts.append(part)
            elif isinstance(part, MultiPolygon):
                parts.extend(part.geoms)
        kept = [p for p in parts if p.area > 0]
        if not kept:
            return None
        return kept[0] if len(kept) == 1 else MultiPolygon(kept)
    return None


def _ring_area_m2(coords: list[tuple[float, ...]]) -> float:
    """Spherical area of a lon/lat ring (Chamberlain and Duquette 2007), unsigned."""
    n = len(coords)
    if n < 3:
        return 0.0
    total = 0.0
    for i in range(n):
        lon1, lat1 = coords[i][0], coords[i][1]
        lon2, lat2 = coords[(i + 1) % n][0], coords[(i + 1) % n][1]
        total += math.radians(lon2 - lon1) * (
            2 + math.sin(math.radians(lat1)) + math.sin(math.radians(lat2))
        )
    return abs(total * EARTH_RADIUS_M**2 / 2.0)


def area_ha(geometry: Polygon | MultiPolygon) -> float:
    """Area of a lon/lat polygon in hectares, on a sphere (within about 0.5 %)."""
    polygons = [geometry] if isinstance(geometry, Polygon) else list(geometry.geoms)
    m2 = 0.0
    for polygon in polygons:
        m2 += _ring_area_m2(list(polygon.exterior.coords))
        m2 -= sum(_ring_area_m2(list(hole.coords)) for hole in polygon.interiors)
    return m2 / 10_000.0
