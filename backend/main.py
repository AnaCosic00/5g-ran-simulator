"""Run with python -m uvicorn backend.main:app using one worker."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .handover import HandoverEvent
from .metrics import NetworkMetrics, SimulationSnapshot
from .schemas import (
    DeviceResponse, Health, ResetRequest, SimulationConfig, SimulationState,
    SimulationStatus, StartRequest, StationResponse, StepRequest,
)
from .service import HISTORY_LIMIT, SimulationService
from .runner import LifecycleConflict, SimulationRunner
from .websocket_manager import WebSocketManager

ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

Limit = Annotated[int, Query(ge=1, le=HISTORY_LIMIT, description="Latest entries in chronological order")]


def create_app() -> FastAPI:
    service: SimulationService
    runner: SimulationRunner

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        nonlocal service, runner
        service = SimulationService()
        runner = SimulationRunner(service, WebSocketManager())
        app.state.runner = runner
        try:
            yield
        finally:
            await runner.shutdown()

    app = FastAPI(
        lifespan=lifespan,
        title="5G RAN Simulator",
        version="0.7.0",
        description="Educational approximation of selected 5G RAN concepts. "
        "One local simulation, manually stepped or automatically advanced. "
        "Subscribe to /ws/simulation for state updates. "
        "Coordinates in meters, velocities in m/s and timestamps in seconds.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ORIGINS,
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

    @app.exception_handler(LifecycleConflict)
    async def conflict(request: Request, exc: LifecycleConflict) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.websocket("/ws/simulation")
    async def stream(socket: WebSocket) -> None:
        # Native clients may omit Origin. Validate every browser origin explicitly.
        origins = socket.headers.getlist("origin")
        if origins and (len(origins) != 1 or origins[0] not in ORIGINS):
            await socket.close(code=1008)
            return
        try:
            await runner.clients.connect(socket, runner.message)
            while (await socket.receive())["type"] != "websocket.disconnect":
                pass
        except WebSocketDisconnect:
            pass
        finally:
            await runner.clients.disconnect(socket)

    @app.get("/api/simulation/status")
    async def status() -> SimulationStatus:
        """Read lifecycle, clock, wall interval and connected client count."""
        return runner.status()

    @app.post("/api/simulation/start")
    async def start(body: StartRequest = StartRequest()) -> SimulationStatus:
        """Start from stopped. The first automatic tick follows one real interval."""
        return await runner.start(body.update_interval_s)

    @app.post("/api/simulation/pause")
    async def pause() -> SimulationStatus:
        """Pause automatic ticks, keeping state and permitting manual steps."""
        return await runner.pause()

    @app.post("/api/simulation/resume")
    async def resume() -> SimulationStatus:
        """Resume with the previous wall-clock interval."""
        return await runner.start()

    @app.post("/api/simulation/step")
    async def step(body: StepRequest) -> SimulationState:
        """Advance 1–100 ticks atomically and return the final state."""
        return await runner.step(body.steps)

    @app.post("/api/simulation/reset")
    async def reset(body: ResetRequest = ResetRequest()) -> SimulationState:
        """Stop the loop, restore defaults and clear histories. Choose default or demo."""
        return await runner.restart(body.scenario)

    @app.post("/api/simulation/config")
    async def configure(body: SimulationConfig) -> SimulationState:
        """Stop the loop and update supplied parameters, retaining others. Restart the scenario
        at tick zero, clearing handovers and replacing history with the initial snapshot.
        """
        return await runner.restart(changes=body)

    return app


app = create_app()
