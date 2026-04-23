# Earthquake Learning Modules Design

## Purpose

Build the first phase of an earthquake notification project as learning-oriented technical modules. The goal is not to ship a full production notification service yet. The goal is to implement the core correctness and targeting concepts from `mynote.txt` and `Design an Earthquake notification system 2f290cd3ccd8805fa1a8da334c2a1e5c.pdf` in small, testable Python components.

The first implementation phase uses Python, FastAPI, and pytest. Core behavior lives in library modules, while FastAPI provides a thin demo layer for manual exploration.

## Scope

First phase includes these modules:

- `GeoIndex` abstraction with an H3 implementation.
- H3-based cell targeting for candidate users.
- `EligibilityPolicy` for magnitude and distance matching.
- `Outbox` repository interface with an in-memory implementation.
- `Supersession` versioning that cancels older non-terminal outbox records.
- Thin FastAPI demo endpoints that exercise the core modules.

First phase excludes these production components:

- Real APNs, FCM, or SMS delivery.
- Redis Stream worker pipeline.
- PostgreSQL persistence.
- Kafka or full event-source ingestion.
- Multi-service deployment.
- Authentication and JWT validation beyond clearly marked future extension points.

## Architecture

The project should use a core-library-first architecture. FastAPI parses requests and formats responses, but it should not contain the main business rules.

Proposed module boundaries:

- `geo`: Defines the `GeoIndex` interface and `H3GeoIndex` implementation.
- `targeting`: Uses `GeoIndex` and user location state to find candidate users for an alert area.
- `eligibility`: Applies user alert configuration, such as minimum magnitude and maximum distance.
- `outbox`: Defines notification state, notification ID generation, repository interface, and in-memory repository.
- `supersession`: Maintains `alert_id -> latest_version` and cancels older non-terminal outbox records.
- `api`: Exposes thin FastAPI demo endpoints over the core modules.

The API layer should use dependency injection from the first phase. FastAPI endpoints should use `Depends` provider functions, such as `get_outbox_repository()`, `get_supersession_store()`, and `get_geo_index()`, that return repository or service interfaces. Endpoints should not directly instantiate or import concrete in-memory repositories. This keeps future Redis, PostgreSQL, or S2 implementations outside the API handler code.

Core services should also receive dependencies through constructors or function arguments instead of importing concrete storage implementations. This keeps behavior tests reusable across in-memory, Redis, and PostgreSQL implementations.

This architecture keeps future infrastructure replaceable. H3 can later be joined by S2 under the same `GeoIndex` interface. In-memory repositories can later be replaced by Redis and PostgreSQL repositories. A Redis Stream worker pipeline can later consume decisions produced by the same core modules.

In-memory repositories should still be concurrency-safe for single-process FastAPI demos. `Outbox` and `Supersession` in-memory implementations should protect read-modify-write sections with a lock, such as `threading.RLock` for synchronous repositories or `asyncio.Lock` if the implementation becomes async. This models the same consistency boundaries that future PostgreSQL row-level locks or Redis atomic operations must preserve.

## Data Flow

The demo flow for one alert evaluation is:

1. A user location is reported and indexed into H3 cells through `GeoIndex`.
2. A user notification config is stored with `min_magnitude` and `max_distance_km`.
3. An alert evaluation request arrives with `alert_id`, `version`, epicenter, radius, and magnitude.
4. `targeting` performs coarse spatial filtering by finding H3 cells that intersect the alert area and returning users indexed in those cells.
5. `EligibilityPolicy` performs fine filtering with magnitude rules and Haversine distance from the alert epicenter to each user's actual reported latitude and longitude.
6. `Supersession` rejects stale alert versions or records a newer version.
7. `Supersession` cancels older non-terminal outbox records for the same `alert_id`.
8. `Outbox` computes `notification_id = sha256(alert_id | version | device_id)` and enforces idempotency.
9. The API returns a demo response showing candidates, eligible users, enqueued notifications, deduped notifications, and cancelled superseded notifications.

The two-phase spatial model is intentional. H3 is used for fast candidate lookup and can produce false positives near cell boundaries. Haversine fine filtering is the correctness layer for `max_distance_km`.

## API Demo Shape

The initial FastAPI layer should expose demo endpoints:

### `POST /demo/users/{user_id}/location`

Stores a user location and indexes it through `GeoIndex`.

Request:

```json
{
  "lat": 25.033,
  "lng": 121.5654,
  "device_id": "device-1",
  "channel": "fcm"
}
```

Response:

```json
{
  "user_id": "user-1",
  "device_id": "device-1",
  "cell_id": "h3-cell-id"
}
```

### `POST /demo/users/{user_id}/config`

Stores a user alert preference.

Request:

```json
{
  "min_magnitude": 4.5,
  "max_distance_km": 80
}
```

Response:

```json
{
  "user_id": "user-1",
  "min_magnitude": 4.5,
  "max_distance_km": 80
}
```

### `POST /demo/alerts/evaluate`

Runs targeting, eligibility, supersession, and outbox idempotency.

Request:

```json
{
  "alert_id": "alert-2026-001",
  "version": 1,
  "magnitude": 5.5,
  "lat": 24.9,
  "lng": 121.2,
  "radius_km": 100
}
```

Response:

```json
{
  "alert_id": "alert-2026-001",
  "version": 1,
  "accepted": true,
  "candidate_user_ids": ["user-1"],
  "eligible_user_ids": ["user-1"],
  "enqueued_notification_ids": ["notification-hash"],
  "deduped_notification_ids": [],
  "cancelled_superseded_notification_ids": []
}
```

### `GET /demo/outbox`

Returns outbox records for learning and debugging.

Response:

```json
[
  {
    "notification_id": "notification-hash",
    "alert_id": "alert-2026-001",
    "version": 1,
    "device_id": "device-1",
    "channel": "fcm",
    "status": "ENQUEUED"
  }
]
```

## Error Handling And Edge Cases

Validation should stay focused on the learning modules:

- `GeoIndex` rejects invalid latitude, invalid longitude, non-positive radius, and invalid H3 resolution.
- `GeoIndex` should expose resolution as configuration, not as a hard-coded global. The first phase can use a constructor-configured default resolution and allow explicit override in tests. Dynamic resolution selection by alert radius is a future extension unless the implementation plan keeps it small.
- `EligibilityPolicy` treats missing user config as ineligible, so the system avoids accidental notifications.
- `EligibilityPolicy` uses Haversine distance against the user's actual reported latitude and longitude when evaluating `max_distance_km`.
- `Outbox` allows only one record per notification ID.
- `Outbox` does not re-enqueue records already in terminal states.
- `Supersession` drops stale alert versions.
- `Supersession` must reject out-of-order stale versions. If version 2 of an alert has already been accepted, a later arrival of version 1 for the same `alert_id` is rejected and must not create candidates, outbox records, or cancellations.
- `Supersession` marks older non-terminal outbox records as `CANCELLED_SUPERSEDED` when a newer version of the same alert arrives.
- `notification_id` generation must use a deterministic algorithm such as SHA-256. It must not use Python's built-in `hash()`, because that value is process-randomized and changes after restart.
- API responses should expose enough detail to explain the decision path, rather than only returning success or error.

First-phase outbox statuses:

- `ENQUEUED`
- `ATTEMPTED`
- `FAILED`
- `CANCELLED_SUPERSEDED`

Terminal statuses for first-phase idempotency:

- `ATTEMPTED`
- `FAILED`
- `CANCELLED_SUPERSEDED`

The first phase does not implement real sender workers, so `ATTEMPTED` is treated as terminal for re-enqueue prevention. `VENDOR_ACCEPTED` is deliberately excluded from first-phase code and should be added later with the sender worker pipeline. A future sender pipeline can refine the state machine to model vendor callbacks and transitions from `ATTEMPTED` to vendor-specific result states.

## Testing Strategy

Most tests should target the core library, not the API wrapper.

Required pytest coverage:

- `GeoIndex`: users inside an alert area are returned as candidates.
- `GeoIndex`: users outside an alert area are not returned as candidates.
- `GeoIndex`: resolution can be configured without changing targeting code.
- `EligibilityPolicy`: magnitude below user threshold is filtered out.
- `EligibilityPolicy`: users outside `max_distance_km` are filtered out.
- `EligibilityPolicy`: distance filtering uses Haversine fine filtering after H3 coarse filtering.
- `Outbox`: duplicate `notification_id` enqueue attempts do not create duplicate records.
- `Outbox`: notification IDs are deterministic SHA-256 values across repeated calls.
- `Outbox`: terminal records are not re-enqueued.
- `Outbox`: concurrent duplicate enqueue attempts still produce one record in the in-memory repository.
- `Supersession`: stale alert versions are rejected.
- `Supersession`: newer alert versions cancel older non-terminal outbox records.
- `Supersession`: concurrent or out-of-order version updates converge on the latest version.
- `FastAPI`: a demo alert evaluation endpoint returns candidates, eligible users, and enqueued notifications.
- `FastAPI`: endpoints receive repositories and services through dependency providers instead of directly constructing concrete in-memory repositories.

Integration tests can use in-memory repositories first. Later Redis and PostgreSQL integrations should reuse the same behavior tests through repository interface test suites.

## Future Extensions

The design deliberately leaves expansion paths:

- Add `S2GeoIndex` behind the existing `GeoIndex` interface.
- Add dynamic H3 resolution selection based on alert radius and performance targets.
- Add Redis-backed cell-to-device indexes for the hot path.
- Add PostgreSQL-backed `OutboxRepository`.
- Add Redis Stream queues for per-channel delivery jobs.
- Add stateless sender workers for APNs, FCM, and SMS mocks before real vendors.
- Add JWT authentication at the API gateway or FastAPI dependency layer.
- Add Docker Compose for Redis and PostgreSQL integration demos.
- Add load tests for targeting and outbox idempotency behavior.

## Open Decisions Deferred To The Implementation Plan

The implementation plan should decide exact package names, dependency versions, H3 resolution defaults, and the concrete test file layout. These are implementation mechanics and do not change the approved design boundaries.
