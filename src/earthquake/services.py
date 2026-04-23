from __future__ import annotations

from earthquake.geo import GeoIndex, haversine_km
from earthquake.models import EarthquakeAlert, UserConfig, UserLocation
from earthquake.repositories import LocationRepository


class TargetingService:
    def __init__(self, geo_index: GeoIndex, locations: LocationRepository) -> None:
        self._geo_index = geo_index
        self._locations = locations

    def candidates_for_alert(self, alert: EarthquakeAlert) -> list[UserLocation]:
        cells = self._geo_index.cells_for_radius(alert.lat, alert.lng, alert.radius_km)
        return self._locations.users_in_cells(cells)


class EligibilityPolicy:
    def is_eligible(
        self,
        location: UserLocation,
        config: UserConfig | None,
        alert: EarthquakeAlert,
    ) -> bool:
        if config is None:
            return False
        if alert.magnitude < config.min_magnitude:
            return False
        distance = haversine_km(alert.lat, alert.lng, location.lat, location.lng)
        return distance <= config.max_distance_km
