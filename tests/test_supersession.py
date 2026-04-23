from earthquake.geo import H3GeoIndex
from earthquake.models import Channel, EarthquakeAlert, OutboxStatus, UserConfig, UserLocation
from earthquake.repositories import (
    InMemoryConfigRepository,
    InMemoryLocationRepository,
    InMemoryOutboxRepository,
)
from earthquake.services import AlertEvaluationService, EligibilityPolicy, SupersessionStore, TargetingService


def build_service():
    geo = H3GeoIndex(resolution=7)
    locations = InMemoryLocationRepository()
    configs = InMemoryConfigRepository()
    outbox = InMemoryOutboxRepository()
    supersession = SupersessionStore()
    locations.upsert(
        UserLocation(
            user_id="user-1",
            device_id="device-1",
            channel=Channel.FCM,
            lat=25.033,
            lng=121.5654,
            cell_id=geo.cell_for_location(25.033, 121.5654),
        )
    )
    configs.upsert(UserConfig(user_id="user-1", min_magnitude=4.0, max_distance_km=100))
    service = AlertEvaluationService(
        targeting=TargetingService(geo, locations),
        eligibility=EligibilityPolicy(),
        configs=configs,
        outbox=outbox,
        supersession=supersession,
    )
    return service, outbox, supersession


def test_duplicate_same_version_is_deduped():
    service, outbox, _ = build_service()
    alert = EarthquakeAlert("alert-1", 1, 5.0, 25.033, 121.5654, 20)

    first = service.evaluate(alert)
    second = service.evaluate(alert)

    assert first.enqueued_notification_ids
    assert second.enqueued_notification_ids == []
    assert second.deduped_notification_ids == first.enqueued_notification_ids
    assert len(outbox.list_records()) == 1


def test_newer_version_cancels_older_non_terminal_records():
    service, outbox, _ = build_service()
    version_1 = EarthquakeAlert("alert-1", 1, 5.0, 25.033, 121.5654, 20)
    version_2 = EarthquakeAlert("alert-1", 2, 5.0, 25.033, 121.5654, 20)

    first = service.evaluate(version_1)
    second = service.evaluate(version_2)

    old_record = outbox.get(first.enqueued_notification_ids[0])
    assert old_record.status == OutboxStatus.CANCELLED_SUPERSEDED
    assert second.cancelled_superseded_notification_ids == first.enqueued_notification_ids
    assert second.enqueued_notification_ids


def test_out_of_order_stale_version_is_rejected():
    service, outbox, supersession = build_service()
    service.evaluate(EarthquakeAlert("alert-1", 2, 5.0, 25.033, 121.5654, 20))

    stale = service.evaluate(EarthquakeAlert("alert-1", 1, 5.0, 25.033, 121.5654, 20))

    assert stale.accepted is False
    assert stale.candidate_user_ids == []
    assert stale.enqueued_notification_ids == []
    assert len(outbox.list_records()) == 1
    assert supersession.latest_version("alert-1") == 2
