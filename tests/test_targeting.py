from earthquake.geo import H3GeoIndex
from earthquake.models import Channel, EarthquakeAlert, UserLocation
from earthquake.repositories import InMemoryLocationRepository
from earthquake.services import TargetingService


def test_targeting_returns_users_in_alert_cells():
    geo = H3GeoIndex(resolution=7)
    repo = InMemoryLocationRepository()
    taipei_cell = geo.cell_for_location(25.033, 121.5654)
    repo.upsert(UserLocation("taipei-user", "device-1", Channel.FCM, 25.033, 121.5654, taipei_cell))
    kaohsiung_cell = geo.cell_for_location(22.6273, 120.3014)
    repo.upsert(UserLocation("kaohsiung-user", "device-2", Channel.FCM, 22.6273, 120.3014, kaohsiung_cell))
    service = TargetingService(geo_index=geo, locations=repo)

    candidates = service.candidates_for_alert(EarthquakeAlert("a", 1, 5.0, 25.033, 121.5654, 30))

    assert [candidate.user_id for candidate in candidates] == ["taipei-user"]
