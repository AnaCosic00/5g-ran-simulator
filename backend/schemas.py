"""HTTP contracts. Reuse immutable simulator records for nested KPI data."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .handover import HandoverEvent
from .metrics import CellMetrics, DeviceMetrics, NetworkMetrics

Scenario = Literal["default", "demo"]
Lifecycle = Literal["stopped", "running", "paused"]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class StepRequest(RequestModel):
    steps: int = Field(ge=1, le=100)


class StartRequest(RequestModel):
    update_interval_s: float = Field(1.0, ge=0.1, le=5, description="Wall seconds per tick")


class SimulationStatus(BaseModel):
    status: Lifecycle
    tick: int
    timestamp_s: float
    update_interval_s: float
    connected_clients: int


class ResetRequest(RequestModel):
    scenario: Scenario = "default"


class SimulationConfig(RequestModel):
    """Only supplied fields change on POST. Bounds keep power calculations finite."""

    time_step: float = Field(1, gt=0, le=3600, description="Seconds per tick")
    minimum_rsrp_dbm: float = Field(-110, ge=-300, le=100)
    hysteresis_db: float = Field(3, ge=0, le=400)
    time_to_trigger_s: float = Field(3, ge=0, le=86400)
    minimum_target_rsrp_dbm: float = Field(-110, ge=-300, le=100)
    reference_distance_m: float = Field(1, ge=0.001, le=10000)
    reference_loss_db: float = Field(40, ge=0, le=300)
    path_loss_exponent: float = Field(3, gt=0, le=10)
    reference_signal_power_dbm: float = Field(20, ge=-300, le=100)
    bandwidth_mhz: float = Field(20, gt=0, le=10000)
    noise_dbm: float = Field(-100, ge=-300, le=100)
    efficiency: float = Field(0.7, ge=0, le=1)
    base_latency_ms: float = Field(5, gt=0, le=60000)


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class DeviceResponse(BaseModel):
    id: int
    x: float
    y: float
    velocity_x: float
    velocity_y: float
    connected_base_station_id: int | None
    serving_rsrp_dbm: float | None
    candidate_rsrp_dbm: dict[int, float]
    pending_target_id: int | None
    pending_elapsed_s: float
    metrics: DeviceMetrics


class StationResponse(BaseModel):
    id: int
    x: float
    y: float
    max_capacity: int
    reference_signal_power_dbm: float
    connected_device_ids: list[int]
    metrics: CellMetrics


class SimulationState(BaseModel):
    tick: int
    timestamp_s: float
    scenario: Scenario
    config: SimulationConfig
    devices: list[DeviceResponse]
    base_stations: list[StationResponse]
    metrics: NetworkMetrics


class StateMessage(SimulationState):
    type: Literal["state"] = "state"
    status: Lifecycle
    update_interval_s: float
    new_handovers: list[HandoverEvent]
