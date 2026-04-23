from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Channel(StrEnum):
    FCM = "fcm"
    APNS = "apns"


class OutboxStatus(StrEnum):
    ENQUEUED = "ENQUEUED"
    ATTEMPTED = "ATTEMPTED"
    FAILED = "FAILED"
    CANCELLED_SUPERSEDED = "CANCELLED_SUPERSEDED"


TERMINAL_OUTBOX_STATUSES = {
    OutboxStatus.ATTEMPTED,
    OutboxStatus.FAILED,
    OutboxStatus.CANCELLED_SUPERSEDED,
}


@dataclass(frozen=True)
class UserLocation:
    user_id: str
    device_id: str
    channel: Channel
    lat: float
    lng: float
    cell_id: str


@dataclass(frozen=True)
class UserConfig:
    user_id: str
    min_magnitude: float
    max_distance_km: float


@dataclass(frozen=True)
class EarthquakeAlert:
    alert_id: str
    version: int
    magnitude: float
    lat: float
    lng: float
    radius_km: float


@dataclass(frozen=True)
class OutboxRecord:
    notification_id: str
    alert_id: str
    version: int
    device_id: str
    channel: Channel
    status: OutboxStatus
