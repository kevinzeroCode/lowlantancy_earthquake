from earthquake.models import Channel, EarthquakeAlert, UserConfig, UserLocation
from earthquake.services import EligibilityPolicy


def make_location() -> UserLocation:
    return UserLocation(
        user_id="user-1",
        device_id="device-1",
        channel=Channel.FCM,
        lat=25.033,
        lng=121.5654,
        cell_id="cell-1",
    )


def test_missing_config_is_ineligible():
    policy = EligibilityPolicy()

    assert policy.is_eligible(make_location(), None, EarthquakeAlert("a", 1, 5.0, 25.0, 121.5, 100)) is False


def test_magnitude_below_threshold_is_ineligible():
    policy = EligibilityPolicy()
    config = UserConfig(user_id="user-1", min_magnitude=6.0, max_distance_km=100)

    assert policy.is_eligible(make_location(), config, EarthquakeAlert("a", 1, 5.0, 25.0, 121.5, 100)) is False


def test_user_beyond_max_distance_is_ineligible():
    policy = EligibilityPolicy()
    config = UserConfig(user_id="user-1", min_magnitude=4.0, max_distance_km=10)

    assert policy.is_eligible(make_location(), config, EarthquakeAlert("a", 1, 5.0, 23.9911, 121.6112, 200)) is False


def test_user_within_magnitude_and_distance_is_eligible():
    policy = EligibilityPolicy()
    config = UserConfig(user_id="user-1", min_magnitude=4.0, max_distance_km=150)

    assert policy.is_eligible(make_location(), config, EarthquakeAlert("a", 1, 5.0, 23.9911, 121.6112, 200)) is True
