"""Run with python -m uvicorn backend.main:app using one worker."""

from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .handover import HandoverEvent
from .metrics import NetworkMetrics, SimulationSnapshot
from .schemas import (
    DeviceResponse, Health, ResetRequest, SimulationConfig, SimulationState,
    StationResponse, StepRequest,
)
from .service import SimulationService

Limit = Annotated[int, Query(ge=1, le=1000, description="Latest entries in chronological order")]


def create_app() -> FastAPI:
    app = FastAPI(
        title="5G RAN Simulator",
        version="0.6.0",
        description="Educational approximation of selected 5G RAN concepts. "
        "No standards compliance. One shared simulation advances only on request. "
        "Coordinates in meters, velocities in m/s and timestamps in seconds.",
    )
    service = SimulationService()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Never echo invalid raw values such as NaN or Infinity into JSON.
        details = [
            {key: error[key] for key in ("loc", "msg", "type")}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": details})

    @app.get("/api/health")
    def health() -> Health:
        """Check that the server is responding."""
        return Health()

    @app.get("/api/simulation/state")
    def state() -> SimulationState:
        """Read the topology, connections, configuration and latest KPIs."""
        return service.state()

    @app.get("/api/devices")
    def devices() -> list[DeviceResponse]:
        """List all devices with serving and neighboring signals and estimated KPIs."""
        return service.state().devices

    @app.get("/api/devices/{device_id}", responses={404: {"description": "Unknown UE"}})
    def device(device_id: int) -> DeviceResponse:
        """Look up one device by its integer ID."""
        for ue in service.state().devices:
            if ue.id == device_id:
                return ue
        raise HTTPException(404, detail=f"Device {device_id} not found")

    @app.get("/api/base-stations")
    def stations() -> list[StationResponse]:
        """List gNodeBs, connected UE IDs and estimated cell metrics."""
        return service.state().base_stations

    @app.get("/api/metrics")
    def metrics() -> NetworkMetrics:
        """Read network KPIs for the most recent completed tick."""
        return service.history(1)[0].network

    @app.get("/api/metrics/history")
    def history(limit: Limit = 100) -> list[SimulationSnapshot]:
        """Read recent snapshots, including tick zero when within the limit."""
        return service.history(limit)

    @app.get("/api/handovers")
    def handovers(limit: Limit = 100) -> list[HandoverEvent]:
        """Read recent successful transfers in time order."""
        return service.handovers(limit)

    @app.post("/api/simulation/step")
    def step(body: StepRequest) -> SimulationState:
        """Advance 1–100 ticks atomically and return the final state."""
        return service.step(body.steps)

    @app.post("/api/simulation/reset")
    def reset(body: ResetRequest = ResetRequest()) -> SimulationState:
        """Restore default parameters and clear both histories. Choose default or demo."""
        return service.reset(body.scenario)

    @app.post("/api/simulation/config")
    def configure(body: SimulationConfig) -> SimulationState:
        """Update supplied parameters, retaining others. Restart the current scenario
        at tick zero, clearing handovers and replacing history with the initial snapshot.
        """
        return service.configure(body)

    return app


app = create_app()
