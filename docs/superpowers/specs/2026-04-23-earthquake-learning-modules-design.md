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

This architecture keeps future infrastructure replaceable. H3 can later be joined by S2 under the same `GeoIndex` interface. In-memory repositories can later be replaced by Redis and PostgreSQL repositories. A Redis Stream worker pipeline can later consume decisions produced by the same core modules.

## Data Flow

The demo flow for one alert evaluation is:

1. A user location is reported and indexed into H3 cells through `GeoIndex`.
2. A user notification config is stored with `min_magnitude` and `max_distance_km`.
3. An alert evaluation request arrives with `alert_id`, `version`, epicenter, radius, and magnitude.
4. `targeting` finds candidate users whose indexed cells intersect the alert area.
5. `EligibilityPolicy` filters candidates using magnitude and distance rules.
6. `Supersession` rejects stale alert versions or records a newer version.
7. `Supersession` cancels older non-terminal outbox records for the same `alert_id`.
8. `Outbox` computes `notification_id = hash(alert_id | version | device_id)` and enforces idempotency.
9. The API returns a demo response showing candidates, eligible users, enqueued notifications, deduped notifications, and cancelled superseded notifications.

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
- `EligibilityPolicy` treats missing user config as ineligible, so the system avoids accidental notifications.
- `Outbox` allows only one record per notification ID.
- `Outbox` does not re-enqueue records already in terminal states.
- `Supersession` drops stale alert versions.
- `Supersession` marks older non-terminal outbox records as `CANCELLED_SUPERSEDED` when a newer version of the same alert arrives.
- API responses should expose enough detail to explain the decision path, rather than only returning success or error.

Initial outbox statuses:

- `ENQUEUED`
- `ATTEMPTED`
- `VENDOR_ACCEPTED`
- `FAILED`
- `CANCELLED_SUPERSEDED`

Terminal statuses for first-phase idempotency:

- `ATTEMPTED`
- `VENDOR_ACCEPTED`
- `FAILED`
- `CANCELLED_SUPERSEDED`

The first phase does not implement real sender workers, so `ATTEMPTED` is treated as terminal for re-enqueue prevention. A future sender pipeline can refine the state machine to model vendor callbacks and transitions from `ATTEMPTED` to vendor-specific result states.

## Testing Strategy

Most tests should target the core library, not the API wrapper.

Required pytest coverage:

- `GeoIndex`: users inside an alert area are returned as candidates.
- `GeoIndex`: users outside an alert area are not returned as candidates.
- `EligibilityPolicy`: magnitude below user threshold is filtered out.
- `EligibilityPolicy`: users outside `max_distance_km` are filtered out.
- `Outbox`: duplicate `notification_id` enqueue attempts do not create duplicate records.
- `Outbox`: terminal records are not re-enqueued.
- `Supersession`: stale alert versions are rejected.
- `Supersession`: newer alert versions cancel older non-terminal outbox records.
- `FastAPI`: a demo alert evaluation endpoint returns candidates, eligible users, and enqueued notifications.

Integration tests can use in-memory repositories first. Later Redis and PostgreSQL integrations should reuse the same behavior tests through repository interface test suites.

## Future Extensions

The design deliberately leaves expansion paths:

- Add `S2GeoIndex` behind the existing `GeoIndex` interface.
- Add Redis-backed cell-to-device indexes for the hot path.
- Add PostgreSQL-backed `OutboxRepository`.
- Add Redis Stream queues for per-channel delivery jobs.
- Add stateless sender workers for APNs, FCM, and SMS mocks before real vendors.
- Add JWT authentication at the API gateway or FastAPI dependency layer.
- Add Docker Compose for Redis and PostgreSQL integration demos.
- Add load tests for targeting and outbox idempotency behavior.

## Open Decisions Deferred To The Implementation Plan

The implementation plan should decide exact package names, dependency versions, H3 resolution defaults, and the concrete test file layout. These are implementation mechanics and do not change the approved design boundaries.
