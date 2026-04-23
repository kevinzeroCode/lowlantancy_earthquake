from dataclasses import asdict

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
        locations: LocationRepository = Depends(get_location_repository),
        geo_index: H3GeoIndex = Depends(get_geo_index),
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
        configs: ConfigRepository = Depends(get_config_repository),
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
        service: AlertEvaluationService = Depends(get_evaluation_service),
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
        outbox: OutboxRepository = Depends(get_outbox_repository),
    ) -> list[dict[str, object]]:
        return [asdict(record) for record in outbox.list_records()]

    return app


app = create_app()
