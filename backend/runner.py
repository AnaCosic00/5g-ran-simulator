"""Lifecycle and state publication for one local simulation."""

import asyncio
import logging

from .schemas import (
    Lifecycle, Scenario, SimulationConfig, SimulationState, SimulationStatus, StateMessage,
)
from .service import SimulationService
from .websocket_manager import WebSocketManager


class LifecycleConflict(Exception):
    """The requested transition is invalid for the current simulation status."""


class SimulationRunner:
    def __init__(self, service: SimulationService, clients: WebSocketManager) -> None:
        self.service = service
        self.clients = clients
        self.lifecycle: Lifecycle = "stopped"
        self.interval = 1.0
        self._task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

    def status(self) -> SimulationStatus:
        latest = self.service.history(1)[0]
        return SimulationStatus(
            status=self.lifecycle, tick=latest.tick, timestamp_s=latest.timestamp_s,
            update_interval_s=self.interval, connected_clients=self.clients.count,
        )

    def message(self, state: SimulationState | None = None, new_count: int = 0) -> str:
        current = state or self.service.state()
        return StateMessage(
            **vars(current), status=self.lifecycle, update_interval_s=self.interval,
            new_handovers=self.service.handovers(new_count) if new_count else [],
        ).model_dump_json()

    def _publish(self, state: SimulationState | None = None, new_count: int = 0) -> None:
        if self.clients.count:
            self.clients.broadcast(self.message(state, new_count))

    async def start(self, interval: float | None = None) -> SimulationStatus:
        """A missing interval resumes the paused loop at its previous cadence."""
        async with self._lock:
            if interval is None:
                if self.lifecycle != "paused":
                    raise LifecycleConflict("Only a paused simulation can resume")
            elif self.lifecycle != "stopped":
                raise LifecycleConflict("Already started. Resume if paused or reset first.")
            else:
                self.interval = interval
            self.lifecycle = "running"
            self._task = asyncio.create_task(self._loop())
            self._publish()
            return self.status()

    async def _loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(self.interval)
                async with self._lock:
                    self._advance(1)
        except Exception:
            logging.exception("Automatic simulation stopped")
            self.lifecycle = "stopped"
            self._publish()

    def _advance(self, steps: int) -> SimulationState:
        before = self.service.history(1)[0].network.total_handovers
        state = self.service.step(steps)
        self._publish(state, state.metrics.total_handovers - before)
        return state

    async def step(self, steps: int) -> SimulationState:
        async with self._lock:
            if self.lifecycle == "running":
                raise LifecycleConflict("Pause automatic simulation before manual stepping")
            return self._advance(steps)

    async def _cancel(self) -> None:
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None

    async def pause(self) -> SimulationStatus:
        async with self._lock:
            if self.lifecycle != "running":
                raise LifecycleConflict("Only a running simulation can pause")
            await self._cancel()
            self.lifecycle = "paused"
            self._publish()
            return self.status()

    async def restart(
        self, scenario: Scenario = "default", changes: SimulationConfig | None = None
    ) -> SimulationState:
        async with self._lock:
            await self._cancel()
            self.lifecycle = "stopped"
            self.interval = 1.0
            state = self.service.configure(changes) if changes else self.service.reset(scenario)
            self._publish(state)
            return state

    async def shutdown(self) -> None:
        async with self._lock:
            await self._cancel()
            self.lifecycle = "stopped"
        await self.clients.shutdown()
