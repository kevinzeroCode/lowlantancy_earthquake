# Earthquake Learning Modules

This project implements first-phase learning modules for an earthquake notification system:

- H3 coarse spatial targeting.
- Haversine fine filtering for user distance preferences.
- Outbox idempotency with deterministic SHA-256 notification IDs.
- Supersession versioning for stale and out-of-order alert versions.
- Thin FastAPI demo endpoints using dependency injection.

## What This Project Shows

This repo is intentionally not a full production earthquake platform. It is a focused first-phase implementation of the hardest correctness and targeting pieces:

- How to turn location updates into H3-indexed candidate lookups.
- How to separate coarse geo filtering from fine distance-based eligibility.
- How to prevent duplicate notifications with a deterministic notification ID.
- How to converge on the newest alert version when updates arrive out of order.
- How to keep the API layer thin so storage and infrastructure can be replaced later.

## Architecture

The code is split into a small core library plus a thin FastAPI wrapper:

- `src/earthquake/geo.py`: H3 indexing, validation, and Haversine distance.
- `src/earthquake/repositories.py`: Repository protocols and concurrency-safe in-memory implementations.
- `src/earthquake/services.py`: Targeting, eligibility, supersession, and alert evaluation logic.
- `src/earthquake/api.py`: FastAPI endpoints and dependency wiring.
- `tests/`: Behavior-focused pytest coverage for each module.

## System Diagram

```mermaid
flowchart LR
    A[Client]
    B[FastAPI Demo Endpoints]
    C[GeoIndex / H3GeoIndex]
    D[LocationRepository]
    E[ConfigRepository]
    F[TargetingService]
    G[EligibilityPolicy]
    H[SupersessionStore]
    I[OutboxRepository]
    J[Outbox Records]

    A -->|POST /demo/users/{user_id}/location| B
    A -->|POST /demo/users/{user_id}/config| B
    A -->|POST /demo/alerts/evaluate| B
    B --> C
    B --> D
    B --> E
    B --> F
    F --> C
    F --> D
    B --> G
    G --> E
    B --> H
    B --> I
    I --> J

    subgraph Coarse Filtering
        C
        D
        F
    end

    subgraph Fine Filtering
        G
        E
    end

    subgraph Correctness
        H
        I
        J
    end
```

## Setup

```bash
python -m pip install -e ".[dev]"
```

## Run Tests

```bash
python -m pytest -q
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

## How To Present This Work

If you want to demo this project in a portfolio, interview, or design review, present it in this order:

1. Start from the problem:
   "An earthquake notification system needs low-latency targeting, duplicate prevention, and correct handling of alert updates."

2. Explain the system split:
   "I did not build the whole microservice platform first. I isolated the core decision logic into testable modules."

3. Show the targeting pipeline:
   "The system uses H3 for coarse spatial filtering, then applies Haversine distance and user config for final eligibility."

4. Show the correctness pipeline:
   "The system uses a deterministic SHA-256 notification ID for dedupe and a supersession store to reject stale alert versions and cancel older non-terminal notifications."

5. Show the API boundary:
   "FastAPI is just a thin wrapper. Repositories and geo index implementations are injected, so Redis, PostgreSQL, or S2 can replace the in-memory layer later."

6. Show test evidence:
   "The project is built test-first. Geo, outbox, supersession, and API flow all have dedicated pytest coverage."

## Short Demo Script

Use this narrative when presenting:

- "First I register a user location."
- "Then I save that user's alert preference."
- "Then I evaluate an earthquake alert."
- "The system first finds H3 cell candidates, then filters by distance and magnitude."
- "The outbox records the notification once with a deterministic ID."
- "If I send the same alert version again, it dedupes."
- "If I send a newer version, the older non-terminal notification becomes `CANCELLED_SUPERSEDED`."

## What To Emphasize

The strongest parts of this implementation are:

- Correctness over surface area.
- Replaceable architecture through dependency injection and repository interfaces.
- Explicit handling of race-sensitive in-memory state with locks.
- Two-phase geo filtering instead of relying on H3 cells alone.
- Clear upgrade path to Redis, PostgreSQL, Redis Streams, and sender workers.

## What To Say Is Not Implemented Yet

Be explicit about the boundary. This increases credibility.

- No real APNs or FCM integration yet.
- No Redis or PostgreSQL persistence yet.
- No queue workers yet.
- No JWT/auth gateway yet.
- No production scaling or observability yet.

The right framing is:

"This phase proves the core notification decision logic and extension boundaries before adding real infrastructure."

## Future Extensions

- Add S2 behind the `GeoIndex` interface.
- Add Redis cell-to-device indexes.
- Add PostgreSQL outbox persistence.
- Add Redis Stream delivery queues.
- Add mock sender workers before real APNs and FCM vendors.
