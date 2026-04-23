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

## Future Extensions

- Add S2 behind the `GeoIndex` interface.
- Add Redis cell-to-device indexes.
- Add PostgreSQL outbox persistence.
- Add Redis Stream delivery queues.
- Add mock sender workers before real APNs and FCM vendors.
