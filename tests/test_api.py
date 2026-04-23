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
