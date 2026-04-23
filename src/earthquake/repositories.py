from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from threading import RLock
from typing import Protocol

from earthquake.models import (
    TERMINAL_OUTBOX_STATUSES,
    OutboxRecord,
    OutboxStatus,
    UserConfig,
    UserLocation,
)


def notification_id_for(alert_id: str, version: int, device_id: str) -> str:
    raw = f"{alert_id}|{version}|{device_id}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class EnqueueResult:
    notification_id: str
    enqueued: bool
    deduped: bool


class LocationRepository(Protocol):
    def upsert(self, location: UserLocation) -> None:
        raise NotImplementedError

    def users_in_cells(self, cell_ids: set[str]) -> list[UserLocation]:
        raise NotImplementedError

    def get(self, user_id: str) -> UserLocation | None:
        raise NotImplementedError


class ConfigRepository(Protocol):
    def upsert(self, config: UserConfig) -> None:
        raise NotImplementedError

    def get(self, user_id: str) -> UserConfig | None:
        raise NotImplementedError


class OutboxRepository(Protocol):
    def enqueue(self, record: OutboxRecord) -> EnqueueResult:
        raise NotImplementedError

    def upsert(self, record: OutboxRecord) -> None:
        raise NotImplementedError

    def get(self, notification_id: str) -> OutboxRecord | None:
        raise NotImplementedError

    def list_records(self) -> list[OutboxRecord]:
        raise NotImplementedError

    def cancel_non_terminal_older_versions(self, alert_id: str, latest_version: int) -> list[str]:
        raise NotImplementedError


class InMemoryLocationRepository:
    def __init__(self) -> None:
        self._by_user: dict[str, UserLocation] = {}
        self._users_by_cell: dict[str, set[str]] = {}
        self._lock = RLock()

    def upsert(self, location: UserLocation) -> None:
        with self._lock:
            previous = self._by_user.get(location.user_id)
            if previous is not None:
                cell_users = self._users_by_cell.get(previous.cell_id)
                if cell_users is not None:
                    cell_users.discard(location.user_id)
            self._by_user[location.user_id] = location
            self._users_by_cell.setdefault(location.cell_id, set()).add(location.user_id)

    def users_in_cells(self, cell_ids: set[str]) -> list[UserLocation]:
        with self._lock:
            user_ids: set[str] = set()
            for cell_id in cell_ids:
                user_ids.update(self._users_by_cell.get(cell_id, set()))
            return [self._by_user[user_id] for user_id in sorted(user_ids)]

    def get(self, user_id: str) -> UserLocation | None:
        with self._lock:
            return self._by_user.get(user_id)


class InMemoryConfigRepository:
    def __init__(self) -> None:
        self._configs: dict[str, UserConfig] = {}
        self._lock = RLock()

    def upsert(self, config: UserConfig) -> None:
        with self._lock:
            self._configs[config.user_id] = config

    def get(self, user_id: str) -> UserConfig | None:
        with self._lock:
            return self._configs.get(user_id)


class InMemoryOutboxRepository:
    def __init__(self) -> None:
        self._records: dict[str, OutboxRecord] = {}
        self._lock = RLock()

    def enqueue(self, record: OutboxRecord) -> EnqueueResult:
        with self._lock:
            existing = self._records.get(record.notification_id)
            if existing is not None:
                return EnqueueResult(record.notification_id, enqueued=False, deduped=True)
            self._records[record.notification_id] = record
            return EnqueueResult(record.notification_id, enqueued=True, deduped=False)

    def upsert(self, record: OutboxRecord) -> None:
        with self._lock:
            self._records[record.notification_id] = record

    def get(self, notification_id: str) -> OutboxRecord | None:
        with self._lock:
            return self._records.get(notification_id)

    def list_records(self) -> list[OutboxRecord]:
        with self._lock:
            return list(self._records.values())

    def cancel_non_terminal_older_versions(self, alert_id: str, latest_version: int) -> list[str]:
        with self._lock:
            cancelled: list[str] = []
            for notification_id, record in list(self._records.items()):
                if record.alert_id != alert_id:
                    continue
                if record.version >= latest_version:
                    continue
                if record.status in TERMINAL_OUTBOX_STATUSES:
                    continue
                self._records[notification_id] = replace(
                    record,
                    status=OutboxStatus.CANCELLED_SUPERSEDED,
                )
                cancelled.append(notification_id)
            return cancelled
