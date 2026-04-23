from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

import h3


EARTH_RADIUS_KM = 6371.0088


class GeoIndex(Protocol):
    @property
    def resolution(self) -> int:
        raise NotImplementedError

    def cell_for_location(self, lat: float, lng: float) -> str:
        raise NotImplementedError

    def cells_for_radius(self, lat: float, lng: float, radius_km: float) -> set[str]:
        raise NotImplementedError


def validate_lat_lng(lat: float, lng: float) -> None:
    if not -90 <= lat <= 90:
        raise ValueError("latitude must be between -90 and 90")
    if not -180 <= lng <= 180:
        raise ValueError("longitude must be between -180 and 180")


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    validate_lat_lng(lat1, lng1)
    validate_lat_lng(lat2, lng2)
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _destination_point(lat: float, lng: float, distance_km: float, bearing_deg: float) -> tuple[float, float]:
    lat_rad = math.radians(lat)
    lng_rad = math.radians(lng)
    bearing = math.radians(bearing_deg)
    angular_distance = distance_km / EARTH_RADIUS_KM

    dest_lat = math.asin(
        math.sin(lat_rad) * math.cos(angular_distance)
        + math.cos(lat_rad) * math.sin(angular_distance) * math.cos(bearing)
    )
    dest_lng = lng_rad + math.atan2(
        math.sin(bearing) * math.sin(angular_distance) * math.cos(lat_rad),
        math.cos(angular_distance) - math.sin(lat_rad) * math.sin(dest_lat),
    )

    normalized_lng = (math.degrees(dest_lng) + 540) % 360 - 180
    return math.degrees(dest_lat), normalized_lng


@dataclass(frozen=True)
class H3GeoIndex:
    resolution: int = 7
    circle_segments: int = 36

    def __post_init__(self) -> None:
        if not 0 <= self.resolution <= 15:
            raise ValueError("resolution must be between 0 and 15")
        if self.circle_segments < 12:
            raise ValueError("circle_segments must be at least 12")

    def cell_for_location(self, lat: float, lng: float) -> str:
        validate_lat_lng(lat, lng)
        return h3.latlng_to_cell(lat, lng, self.resolution)

    def cells_for_radius(self, lat: float, lng: float, radius_km: float) -> set[str]:
        validate_lat_lng(lat, lng)
        if radius_km <= 0:
            raise ValueError("radius_km must be positive")

        step = 360 // self.circle_segments
        ring = [
            _destination_point(lat, lng, radius_km, bearing)
            for bearing in range(0, 360, step)
        ]
        poly = h3.LatLngPoly(ring)
        cells = set(h3.h3shape_to_cells(poly, self.resolution))
        cells.add(self.cell_for_location(lat, lng))
        return cells
