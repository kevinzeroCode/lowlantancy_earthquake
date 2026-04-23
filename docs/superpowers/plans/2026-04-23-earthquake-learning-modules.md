# Earthquake Learning Modules Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first-phase earthquake notification learning modules with H3 targeting, eligibility filtering, outbox idempotency, supersession versioning, and thin FastAPI demo endpoints.

**Architecture:** Core business rules live in small Python library modules under `src/earthquake`. FastAPI uses dependency injection providers and only handles request parsing, response formatting, and service wiring. In-memory repositories are concurrency-safe and implement interfaces that can later be backed by Redis or PostgreSQL.

**Tech Stack:** Python 3.11+, FastAPI, pytest, httpx, h3-py 4.x, standard-library dataclasses, protocols, enums, `threading.RLock`, and SHA-256.

---

## File Structure

Create these files:

- `pyproject.toml`: Package metadata, runtime dependencies, pytest config.
- `src/earthquake/__init__.py`: Package marker and public version.
- `src/earthquake/models.py`: Domain dataclasses and enums.
- `src/earthquake/geo.py`: `GeoIndex` interface, H3 implementation, validation, Haversine distance.
- `src/earthquake/repositories.py`: Repository protocols and concurrency-safe in-memory implementations.
- `src/earthquake/services.py`: Targeting, eligibility, supersession-aware alert evaluation.
- `src/earthquake/api.py`: FastAPI app factory, dependency providers, request and response models.
- `tests/test_geo.py`: H3 resolution, candidate lookup, and Haversine tests.
- `tests/test_eligibility.py`: Magnitude and distance policy tests.
- `tests/test_outbox.py`: SHA-256 idempotency, terminal-state, and concurrency tests.
- `tests/test_supersession.py`: Out-of-order and cancellation tests.
- `tests/test_api.py`: Thin FastAPI endpoint behavior and DI provider behavior tests.

Do not implement Redis, PostgreSQL, Redis Streams, real APNs, real FCM, or JWT authentication in this phase.

---

### Task 1: Project Scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `src/earthquake/__init__.py`
- Test: `tests/test_project_scaffold.py`

- [ ] **Step 1: Write the failing scaffold test**

Create `tests/test_project_scaffold.py`:

```python
from importlib.metadata import version


def test_package_imports():
    import earthquake

    assert earthquake.__version__ == "0.1.0"
    assert version("earthquake-learning-modules") == "0.1.0"
```

- [ ] **Step 2: Run the scaffold test to verify it fails**

Run:

```bash
pytest tests/test_project_scaffold.py -q
```

Expected: FAIL because the package and project metadata do not exist yet.

- [ ] **Step 3: Add project metadata**

Create `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=69", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "earthquake-learning-modules"
version = "0.1.0"
description = "Learning modules for earthquake notification system design"
requires-python = ">=3.11"
dependencies = [
  "fastapi>=0.110,<1.0",
  "h3>=4.0,<5.0",
  "uvicorn[standard]>=0.29,<1.0",
]

[project.optional-dependencies]
dev = [
  "httpx>=0.27,<1.0",
  "pytest>=8.0,<9.0",
]

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
addopts = "-q"
```

- [ ] **Step 4: Add the package marker**

Create `src/earthquake/__init__.py`:

```python
__version__ = "0.1.0"
```

- [ ] **Step 5: Install the package in editable mode**

Run:

```bash
python -m pip install -e ".[dev]"
```

Expected: package installs successfully. If dependency download fails because of network sandboxing, rerun the same command with escalation.

- [ ] **Step 6: Run the scaffold test to verify it passes**

Run:

```bash
pytest tests/test_project_scaffold.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml src/earthquake/__init__.py tests/test_project_scaffold.py
git commit -m "chore: scaffold earthquake learning package"
```

---

### Task 2: Domain Models And Geo Index

**Files:**
- Create: `src/earthquake/models.py`
- Create: `src/earthquake/geo.py`
- Test: `tests/test_geo.py`

- [ ] **Step 1: Write failing geo tests**

Create `tests/test_geo.py`:

```python
import math

import pytest

from earthquake.geo import H3GeoIndex, haversine_km


def test_h3_resolution_is_configurable():
    geo = H3GeoIndex(resolution=7)

    cell = geo.cell_for_location(25.033, 121.5654)

    assert isinstance(cell, str)
    assert geo.resolution == 7


def test_invalid_coordinates_are_rejected():
    geo = H3GeoIndex(resolution=7)

    with pytest.raises(ValueError, match="latitude"):
        geo.cell_for_location(91.0, 121.5654)

    with pytest.raises(ValueError, match="longitude"):
        geo.cell_for_location(25.033, 181.0)


def test_invalid_resolution_is_rejected():
    with pytest.raises(ValueError, match="resolution"):
        H3GeoIndex(resolution=16)


def test_radius_cells_include_center_cell():
    geo = H3GeoIndex(resolution=7)

    center = geo.cell_for_location(25.033, 121.5654)
    cells = geo.cells_for_radius(25.033, 121.5654, radius_km=10)

    assert center in cells


def test_radius_cells_reject_non_positive_radius():
    geo = H3GeoIndex(resolution=7)

    with pytest.raises(ValueError, match="radius"):
        geo.cells_for_radius(25.033, 121.5654, radius_km=0)


def test_haversine_distance_between_taipei_and_hualien_is_reasonable():
    distance = haversine_km(25.033, 121.5654, 23.9911, 121.6112)

    assert math.isclose(distance, 115.9, rel_tol=0.05)
```

- [ ] **Step 2: Run geo tests to verify they fail**

Run:

```bash
pytest tests/test_geo.py -q
```

Expected: FAIL because `earthquake.geo` does not exist.

- [ ] **Step 3: Implement domain models**

Create `src/earthquake/models.py`:

```python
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
```

- [ ] **Step 4: Implement H3 geo index and Haversine distance**

Create `src/earthquake/geo.py`:

```python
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

        ring = [
            _destination_point(lat, lng, radius_km, bearing)
            for bearing in range(0, 360, 360 // self.circle_segments)
        ]
        poly = h3.LatLngPoly(ring)
        cells = set(h3.h3shape_to_cells(poly, self.resolution))
        cells.add(self.cell_for_location(lat, lng))
        return cells
```

- [ ] **Step 5: Run geo tests to verify they pass**

Run:

```bash
pytest tests/test_geo.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/earthquake/models.py src/earthquake/geo.py tests/test_geo.py
git commit -m "feat: add h3 geo index"
```

---

### Task 3: In-Memory Repositories And Outbox Idempotency

**Files:**
- Create: `src/earthquake/repositories.py`
- Test: `tests/test_outbox.py`

- [ ] **Step 1: Write failing outbox tests**

Create `tests/test_outbox.py`:

```python
from concurrent.futures import ThreadPoolExecutor

from earthquake.models import Channel, OutboxRecord, OutboxStatus
from earthquake.repositories import InMemoryOutboxRepository, notification_id_for


def make_record(version: int = 1, status: OutboxStatus = OutboxStatus.ENQUEUED) -> OutboxRecord:
    return OutboxRecord(
        notification_id=notification_id_for("alert-1", version, "device-1"),
        alert_id="alert-1",
        version=version,
        device_id="device-1",
        channel=Channel.FCM,
        status=status,
    )


def test_notification_id_is_deterministic_sha256():
    first = notification_id_for("alert-1", 1, "device-1")
    second = notification_id_for("alert-1", 1, "device-1")

    assert first == second
    assert len(first) == 64
    assert first != notification_id_for("alert-1", 2, "device-1")


def test_duplicate_enqueue_creates_one_record():
    repo = InMemoryOutboxRepository()
    record = make_record()

    first = repo.enqueue(record)
    second = repo.enqueue(record)

    assert first.enqueued is True
    assert second.enqueued is False
    assert second.deduped is True
    assert repo.list_records() == [record]


def test_terminal_record_is_not_re_enqueued():
    repo = InMemoryOutboxRepository()
    terminal = make_record(status=OutboxStatus.ATTEMPTED)
    repo.upsert(terminal)

    result = repo.enqueue(make_record(status=OutboxStatus.ENQUEUED))

    assert result.enqueued is False
    assert result.deduped is True
    assert repo.get(terminal.notification_id).status == OutboxStatus.ATTEMPTED


def test_cancel_non_terminal_older_versions():
    repo = InMemoryOutboxRepository()
    old = make_record(version=1)
    terminal = OutboxRecord(
        notification_id=notification_id_for("alert-1", 1, "device-2"),
        alert_id="alert-1",
        version=1,
        device_id="device-2",
        channel=Channel.FCM,
        status=OutboxStatus.FAILED,
    )
    current = make_record(version=2)
    repo.upsert(old)
    repo.upsert(terminal)
    repo.upsert(current)

    cancelled = repo.cancel_non_terminal_older_versions("alert-1", latest_version=2)

    assert cancelled == [old.notification_id]
    assert repo.get(old.notification_id).status == OutboxStatus.CANCELLED_SUPERSEDED
    assert repo.get(terminal.notification_id).status == OutboxStatus.FAILED
    assert repo.get(current.notification_id).status == OutboxStatus.ENQUEUED


def test_concurrent_duplicate_enqueue_creates_one_record():
    repo = InMemoryOutboxRepository()
    record = make_record()

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(lambda _: repo.enqueue(record), range(50)))

    assert sum(result.enqueued for result in results) == 1
    assert len(repo.list_records()) == 1
```

- [ ] **Step 2: Run outbox tests to verify they fail**

Run:

```bash
pytest tests/test_outbox.py -q
```

Expected: FAIL because `earthquake.repositories` does not exist.

- [ ] **Step 3: Implement repository interfaces and in-memory stores**

Create `src/earthquake/repositories.py`:

```python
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
                self._users_by_cell.get(previous.cell_id, set()).discard(location.user_id)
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
                self._records[notification_id] = replace(record, status=OutboxStatus.CANCELLED_SUPERSEDED)
                cancelled.append(notification_id)
            return cancelled
```

- [ ] **Step 4: Run outbox tests to verify they pass**

Run:

```bash
pytest tests/test_outbox.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/earthquake/repositories.py tests/test_outbox.py
git commit -m "feat: add in-memory repositories and outbox idempotency"
```

---

### Task 4: Eligibility And Targeting Services

**Files:**
- Create: `src/earthquake/services.py`
- Test: `tests/test_eligibility.py`
- Test: `tests/test_targeting.py`

- [ ] **Step 1: Write failing eligibility and targeting tests**

Create `tests/test_eligibility.py`:

```python
from earthquake.models import EarthquakeAlert, UserConfig, UserLocation, Channel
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
```

Create `tests/test_targeting.py`:

```python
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
```

- [ ] **Step 2: Run service tests to verify they fail**

Run:

```bash
pytest tests/test_eligibility.py tests/test_targeting.py -q
```

Expected: FAIL because `earthquake.services` does not exist.

- [ ] **Step 3: Implement targeting and eligibility**

Create `src/earthquake/services.py`:

```python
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
```

- [ ] **Step 4: Run service tests to verify they pass**

Run:

```bash
pytest tests/test_eligibility.py tests/test_targeting.py -q
```

Expected: PASS.

- [ ] **Step 5: Run existing tests for regressions**

Run:

```bash
pytest tests/test_geo.py tests/test_outbox.py tests/test_eligibility.py tests/test_targeting.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/earthquake/services.py tests/test_eligibility.py tests/test_targeting.py
git commit -m "feat: add targeting and eligibility services"
```

---

### Task 5: Supersession-Aware Alert Evaluation

**Files:**
- Modify: `src/earthquake/services.py`
- Test: `tests/test_supersession.py`

- [ ] **Step 1: Write failing supersession tests**

Create `tests/test_supersession.py`:

```python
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
```

- [ ] **Step 2: Run supersession tests**

Run:

```bash
pytest tests/test_supersession.py -q
```

Expected: FAIL because `SupersessionStore` and `AlertEvaluationService` do not exist yet.

- [ ] **Step 3: Implement supersession and alert evaluation**

Replace `src/earthquake/services.py` with:

```python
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
```

- [ ] **Step 4: Run supersession tests to verify they pass**

Run:

```bash
pytest tests/test_supersession.py -q
```

Expected: PASS.

- [ ] **Step 5: Run service regression tests**

Run:

```bash
pytest tests/test_eligibility.py tests/test_targeting.py tests/test_supersession.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/earthquake/services.py tests/test_supersession.py
git commit -m "feat: add supersession-aware alert evaluation"
```

---

### Task 6: FastAPI Thin Demo Layer With Dependency Injection

**Files:**
- Create: `src/earthquake/api.py`
- Test: `tests/test_api.py`

- [ ] **Step 1: Write failing API tests**

Create `tests/test_api.py`:

```python
from fastapi.testclient import TestClient

from earthquake.api import create_app


def test_demo_alert_evaluation_flow():
    client = TestClient(create_app())

    location_response = client.post(
        "/demo/users/user-1/location",
        json={"lat": 25.033, "lng": 121.5654, "device_id": "device-1", "channel": "fcm"},
    )
    assert location_response.status_code == 200
    assert location_response.json()["user_id"] == "user-1"
    assert location_response.json()["cell_id"]

    config_response = client.post(
        "/demo/users/user-1/config",
        json={"min_magnitude": 4.0, "max_distance_km": 100},
    )
    assert config_response.status_code == 200

    alert_response = client.post(
        "/demo/alerts/evaluate",
        json={
            "alert_id": "alert-1",
            "version": 1,
            "magnitude": 5.0,
            "lat": 25.033,
            "lng": 121.5654,
            "radius_km": 20,
        },
    )
    body = alert_response.json()

    assert alert_response.status_code == 200
    assert body["accepted"] is True
    assert body["candidate_user_ids"] == ["user-1"]
    assert body["eligible_user_ids"] == ["user-1"]
    assert len(body["enqueued_notification_ids"]) == 1


def test_api_dedupes_duplicate_alert_version():
    client = TestClient(create_app())
    client.post("/demo/users/user-1/location", json={"lat": 25.033, "lng": 121.5654, "device_id": "device-1", "channel": "fcm"})
    client.post("/demo/users/user-1/config", json={"min_magnitude": 4.0, "max_distance_km": 100})
    alert = {"alert_id": "alert-1", "version": 1, "magnitude": 5.0, "lat": 25.033, "lng": 121.5654, "radius_km": 20}

    first = client.post("/demo/alerts/evaluate", json=alert).json()
    second = client.post("/demo/alerts/evaluate", json=alert).json()

    assert first["enqueued_notification_ids"]
    assert second["enqueued_notification_ids"] == []
    assert second["deduped_notification_ids"] == first["enqueued_notification_ids"]


def test_outbox_endpoint_exposes_records():
    client = TestClient(create_app())
    client.post("/demo/users/user-1/location", json={"lat": 25.033, "lng": 121.5654, "device_id": "device-1", "channel": "fcm"})
    client.post("/demo/users/user-1/config", json={"min_magnitude": 4.0, "max_distance_km": 100})
    client.post("/demo/alerts/evaluate", json={"alert_id": "alert-1", "version": 1, "magnitude": 5.0, "lat": 25.033, "lng": 121.5654, "radius_km": 20})

    outbox = client.get("/demo/outbox").json()

    assert len(outbox) == 1
    assert outbox[0]["status"] == "ENQUEUED"


def test_validation_errors_are_422():
    client = TestClient(create_app())

    response = client.post(
        "/demo/users/user-1/location",
        json={"lat": 91, "lng": 121.5654, "device_id": "device-1", "channel": "fcm"},
    )

    assert response.status_code == 422


def test_create_app_uses_isolated_dependency_container_instances():
    first_client = TestClient(create_app())
    second_client = TestClient(create_app())
    first_client.post(
        "/demo/users/user-1/location",
        json={"lat": 25.033, "lng": 121.5654, "device_id": "device-1", "channel": "fcm"},
    )

    assert first_client.post(
        "/demo/alerts/evaluate",
        json={"alert_id": "alert-1", "version": 1, "magnitude": 5.0, "lat": 25.033, "lng": 121.5654, "radius_km": 20},
    ).json()["candidate_user_ids"] == ["user-1"]
    assert second_client.post(
        "/demo/alerts/evaluate",
        json={"alert_id": "alert-1", "version": 1, "magnitude": 5.0, "lat": 25.033, "lng": 121.5654, "radius_km": 20},
    ).json()["candidate_user_ids"] == []
```

- [ ] **Step 2: Run API tests to verify they fail**

Run:

```bash
pytest tests/test_api.py -q
```

Expected: FAIL because `earthquake.api` does not exist.

- [ ] **Step 3: Implement FastAPI app factory and DI providers**

Create `src/earthquake/api.py`:

```python
from __future__ import annotations

from dataclasses import asdict
from typing import Annotated

from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field

from earthquake.geo import H3GeoIndex
from earthquake.models import Channel, EarthquakeAlert, UserConfig, UserLocation
from earthquake.repositories import (
    ConfigRepository,
    InMemoryConfigRepository,
    InMemoryLocationRepository,
    InMemoryOutboxRepository,
    LocationRepository,
    OutboxRepository,
)
from earthquake.services import AlertEvaluationService, EligibilityPolicy, SupersessionStore, TargetingService


class AppContainer:
    def __init__(self) -> None:
        self.geo_index = H3GeoIndex(resolution=7)
        self.locations = InMemoryLocationRepository()
        self.configs = InMemoryConfigRepository()
        self.outbox = InMemoryOutboxRepository()
        self.supersession = SupersessionStore()
        self.eligibility = EligibilityPolicy()

    def evaluation_service(self) -> AlertEvaluationService:
        return AlertEvaluationService(
            targeting=TargetingService(self.geo_index, self.locations),
            eligibility=self.eligibility,
            configs=self.configs,
            outbox=self.outbox,
            supersession=self.supersession,
        )


class LocationRequest(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    device_id: str = Field(min_length=1)
    channel: Channel


class ConfigRequest(BaseModel):
    min_magnitude: float = Field(ge=0)
    max_distance_km: float = Field(gt=0)


class AlertRequest(BaseModel):
    alert_id: str = Field(min_length=1)
    version: int = Field(ge=0)
    magnitude: float = Field(ge=0)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_km: float = Field(gt=0)


def create_app(container: AppContainer | None = None) -> FastAPI:
    app = FastAPI(title="Earthquake Learning Modules")
    app.state.container = container or AppContainer()

    def get_location_repository() -> LocationRepository:
        return app.state.container.locations

    def get_config_repository() -> ConfigRepository:
        return app.state.container.configs

    def get_outbox_repository() -> OutboxRepository:
        return app.state.container.outbox

    def get_geo_index() -> H3GeoIndex:
        return app.state.container.geo_index

    def get_evaluation_service() -> AlertEvaluationService:
        return app.state.container.evaluation_service()

    @app.post("/demo/users/{user_id}/location")
    def update_location(
        user_id: str,
        request: LocationRequest,
        locations: Annotated[LocationRepository, Depends(get_location_repository)],
        geo_index: Annotated[H3GeoIndex, Depends(get_geo_index)],
    ) -> dict[str, str]:
        cell_id = geo_index.cell_for_location(request.lat, request.lng)
        location = UserLocation(
            user_id=user_id,
            device_id=request.device_id,
            channel=request.channel,
            lat=request.lat,
            lng=request.lng,
            cell_id=cell_id,
        )
        locations.upsert(location)
        return {"user_id": user_id, "device_id": request.device_id, "cell_id": cell_id}

    @app.post("/demo/users/{user_id}/config")
    def update_config(
        user_id: str,
        request: ConfigRequest,
        configs: Annotated[ConfigRepository, Depends(get_config_repository)],
    ) -> dict[str, float | str]:
        config = UserConfig(
            user_id=user_id,
            min_magnitude=request.min_magnitude,
            max_distance_km=request.max_distance_km,
        )
        configs.upsert(config)
        return asdict(config)

    @app.post("/demo/alerts/evaluate")
    def evaluate_alert(
        request: AlertRequest,
        service: Annotated[AlertEvaluationService, Depends(get_evaluation_service)],
    ) -> dict[str, object]:
        result = service.evaluate(
            EarthquakeAlert(
                alert_id=request.alert_id,
                version=request.version,
                magnitude=request.magnitude,
                lat=request.lat,
                lng=request.lng,
                radius_km=request.radius_km,
            )
        )
        return asdict(result)

    @app.get("/demo/outbox")
    def list_outbox(
        outbox: Annotated[OutboxRepository, Depends(get_outbox_repository)],
    ) -> list[dict[str, object]]:
        return [asdict(record) for record in outbox.list_records()]

    return app


app = create_app()
```

- [ ] **Step 4: Run API tests to verify they pass**

Run:

```bash
pytest tests/test_api.py -q
```

Expected: PASS.

- [ ] **Step 5: Run all tests**

Run:

```bash
pytest -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/earthquake/api.py tests/test_api.py
git commit -m "feat: add fastapi demo endpoints"
```

---

### Task 7: Documentation And Manual Demo

**Files:**
- Create: `README.md`
- Test: all tests

- [ ] **Step 1: Write README with setup and demo commands**

Create `README.md`:

````markdown
# Earthquake Learning Modules

This project implements first-phase learning modules for an earthquake notification system:

- H3 coarse spatial targeting.
- Haversine fine filtering for user distance preferences.
- Outbox idempotency with deterministic SHA-256 notification IDs.
- Supersession versioning for stale and out-of-order alert versions.
- Thin FastAPI demo endpoints using dependency injection.

## Setup

```bash
python -m pip install -e ".[dev]"
```

## Run Tests

```bash
pytest -q
```

## Run API

```bash
uvicorn earthquake.api:app --reload
```

## Demo Flow

```bash
curl -X POST http://127.0.0.1:8000/demo/users/user-1/location \
  -H "Content-Type: application/json" \
  -d "{\"lat\":25.033,\"lng\":121.5654,\"device_id\":\"device-1\",\"channel\":\"fcm\"}"

curl -X POST http://127.0.0.1:8000/demo/users/user-1/config \
  -H "Content-Type: application/json" \
  -d "{\"min_magnitude\":4.0,\"max_distance_km\":100}"

curl -X POST http://127.0.0.1:8000/demo/alerts/evaluate \
  -H "Content-Type: application/json" \
  -d "{\"alert_id\":\"alert-1\",\"version\":1,\"magnitude\":5.0,\"lat\":25.033,\"lng\":121.5654,\"radius_km\":20}"

curl http://127.0.0.1:8000/demo/outbox
```

## Future Extensions

- Add S2 behind the `GeoIndex` interface.
- Add Redis cell-to-device indexes.
- Add PostgreSQL outbox persistence.
- Add Redis Stream delivery queues.
- Add mock sender workers before real APNs and FCM vendors.
````

- [ ] **Step 2: Run all tests**

Run:

```bash
pytest -q
```

Expected: PASS.

- [ ] **Step 3: Check importable API app**

Run:

```bash
python -c "from earthquake.api import app; print(app.title)"
```

Expected:

```text
Earthquake Learning Modules
```

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "docs: add earthquake learning module demo instructions"
```

---

## Final Verification

- [ ] **Step 1: Run the full test suite**

Run:

```bash
pytest -q
```

Expected: all tests pass.

- [ ] **Step 2: Confirm git state**

Run:

```bash
git status --short
```

Expected: only intentionally untracked source notes remain, such as `mynote.txt` and the PDF, unless the user asks to track them.

- [ ] **Step 3: Review source boundaries**

Run:

```bash
rg "VENDOR_ACCEPTED|hash\\(|InMemory.*\\(" src/earthquake tests
```

Expected:

- `VENDOR_ACCEPTED` is not present in first-phase code.
- `hash(` is not used for notification IDs.
- Endpoint functions do not directly instantiate in-memory repositories; construction is isolated to `AppContainer`.

- [ ] **Step 4: Final commit if verification changed files**

If verification required changes:

```bash
git add .
git commit -m "test: verify earthquake learning modules"
```

If no files changed, do not create an empty commit.
