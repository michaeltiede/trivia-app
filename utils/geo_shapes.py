"""Shared helpers for map mini games: load GeoJSON shapes, find which shape a point is in,
and pick a random point well inside one of the shapes."""

import json
import math
import random
from collections.abc import Callable
from pathlib import Path

# name -> list of polygons; each polygon is a list of rings; each ring is a list of (lon, lat).
Shapes = dict[str, list[list[list[tuple[float, float]]]]]


def load_shapes(path: Path, name_for_feature: Callable[[dict], str | None]) -> Shapes:
    """Load polygons from a GeoJSON file. Features whose name is None are skipped."""
    with path.open(encoding="utf-8") as shapes_file:
        features = json.load(shapes_file)["features"]

    shapes: Shapes = {}
    for feature in features:
        name = name_for_feature(feature)
        if name is None:
            continue
        geometry = feature["geometry"]
        polygons = (
            [geometry["coordinates"]]
            if geometry["type"] == "Polygon"
            else geometry["coordinates"]
        )
        shapes.setdefault(name, []).extend(
            [[(point[0], point[1]) for point in ring] for ring in polygon]
            for polygon in polygons
        )
    return shapes


def _point_in_ring(lon: float, lat: float, ring: list[tuple[float, float]]) -> bool:
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _point_in_polygon(lon: float, lat: float, rings: list[list[tuple[float, float]]]) -> bool:
    outer, *holes = rings
    return _point_in_ring(lon, lat, outer) and not any(
        _point_in_ring(lon, lat, hole) for hole in holes
    )


def _distance_to_segment(
    px: float, py: float, a: tuple[float, float], b: tuple[float, float]
) -> float:
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def distance_to_border(lon: float, lat: float, polygons: list[list[list[tuple[float, float]]]]) -> float:
    """Distance in degrees from the point to the nearest edge (border or coastline)."""
    return min(
        _distance_to_segment(lon, lat, ring[i], ring[(i + 1) % len(ring)])
        for rings in polygons
        for ring in rings
        for i in range(len(ring))
    )


def find_shape(shapes: Shapes, lon: float, lat: float) -> str | None:
    for name, polygons in shapes.items():
        if any(_point_in_polygon(lon, lat, rings) for rings in polygons):
            return name
    return None


def random_point_in_shapes(
    shapes: Shapes,
    sample_lon_lat: Callable[[random.Random], tuple[float, float]],
    min_border_distance: float,
    rng: random.Random | None = None,
) -> tuple[float, float, str]:
    """Keep sampling until a point lands inside a shape, at least min_border_distance from its edges.

    Bigger shapes are picked more often (chances follow land area)."""
    rng = rng or random.Random()
    while True:
        lon, lat = sample_lon_lat(rng)
        name = find_shape(shapes, lon, lat)
        if name and distance_to_border(lon, lat, shapes[name]) >= min_border_distance:
            return lon, lat, name


def random_point_in_random_shape(
    shapes: Shapes,
    min_border_distance: float,
    rng: random.Random | None = None,
    tries_per_shape: int = 300,
) -> tuple[float, float, str]:
    """Pick a shape at random (each equally likely), then a random point well inside it.

    Shapes too small to fit a point min_border_distance from every edge are effectively skipped."""
    rng = rng or random.Random()
    names = list(shapes)
    while True:
        name = rng.choice(names)
        polygons = shapes[name]
        lons = [lon for rings in polygons for lon, _ in rings[0]]
        lats = [lat for rings in polygons for _, lat in rings[0]]
        for _ in range(tries_per_shape):
            lon = rng.uniform(min(lons), max(lons))
            lat = rng.uniform(min(lats), max(lats))
            if (
                any(_point_in_polygon(lon, lat, rings) for rings in polygons)
                and distance_to_border(lon, lat, polygons) >= min_border_distance
            ):
                return lon, lat, name
