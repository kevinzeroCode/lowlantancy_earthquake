from __future__ import annotations

from dataclasses import dataclass
from threading import RLock

from earthquake.geo import GeoIndex, haversine_km
from earthquake.models import EarthquakeAlert, OutboxRecord, OutboxStatus, UserConfig, UserLocation
from earthquake.repositories import ConfigRepository, LocationRepository, OutboxRepository, notification_id_for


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


@dataclass(frozen=True)
class VersionDecision:
    accepted: bool
    previous_latest: int | None
    latest_version: int


class SupersessionStore:
    def __init__(self) -> None:
        self._latest_versions: dict[str, int] = {}
        self._lock = RLock()

    def accept_version(self, alert_id: str, version: int) -> VersionDecision:
        if version < 0:
            raise ValueError("version must be non-negative")
        with self._lock:
            previous = self._latest_versions.get(alert_id)
            if previous is not None and version < previous:
                return VersionDecision(False, previous_latest=previous, latest_version=previous)
            if previous is None or version > previous:
                self._latest_versions[alert_id] = version
            latest = self._latest_versions[alert_id]
            return VersionDecision(True, previous_latest=previous, latest_version=latest)

    def latest_version(self, alert_id: str) -> int | None:
        with self._lock:
            return self._latest_versions.get(alert_id)


@dataclass(frozen=True)
class AlertEvaluationResult:
    alert_id: str
    version: int
    accepted: bool
    candidate_user_ids: list[str]
    eligible_user_ids: list[str]
    enqueued_notification_ids: list[str]
    deduped_notification_ids: list[str]
    cancelled_superseded_notification_ids: list[str]


class AlertEvaluationService:
    def __init__(
        self,
        targeting: TargetingService,
        eligibility: EligibilityPolicy,
        configs: ConfigRepository,
        outbox: OutboxRepository,
        supersession: SupersessionStore,
    ) -> None:
        self._targeting = targeting
        self._eligibility = eligibility
        self._configs = configs
        self._outbox = outbox
        self._supersession = supersession

    def evaluate(self, alert: EarthquakeAlert) -> AlertEvaluationResult:
        decision = self._supersession.accept_version(alert.alert_id, alert.version)
        if not decision.accepted:
            return AlertEvaluationResult(alert.alert_id, alert.version, False, [], [], [], [], [])

        cancelled: list[str] = []
        if decision.previous_latest is None or alert.version > decision.previous_latest:
            cancelled = self._outbox.cancel_non_terminal_older_versions(alert.alert_id, alert.version)

        candidates = self._targeting.candidates_for_alert(alert)
        eligible = [
            location
            for location in candidates
            if self._eligibility.is_eligible(location, self._configs.get(location.user_id), alert)
        ]

        enqueued: list[str] = []
        deduped: list[str] = []
        for location in eligible:
            notification_id = notification_id_for(alert.alert_id, alert.version, location.device_id)
            result = self._outbox.enqueue(
                OutboxRecord(
                    notification_id=notification_id,
                    alert_id=alert.alert_id,
                    version=alert.version,
                    device_id=location.device_id,
                    channel=location.channel,
                    status=OutboxStatus.ENQUEUED,
                )
            )
            if result.enqueued:
                enqueued.append(result.notification_id)
            if result.deduped:
                deduped.append(result.notification_id)

        return AlertEvaluationResult(
            alert_id=alert.alert_id,
            version=alert.version,
            accepted=True,
            candidate_user_ids=[location.user_id for location in candidates],
            eligible_user_ids=[location.user_id for location in eligible],
            enqueued_notification_ids=enqueued,
            deduped_notification_ids=deduped,
            cancelled_superseded_notification_ids=cancelled,
        )
