"""One shared simulation per application instance."""

from dataclasses import asdict
from threading import RLock

from .handover import HandoverConfig, HandoverEvent
from .metrics import PerformanceConfig, SimulationSnapshot
from .radio import RadioModel
from .schemas import DeviceResponse, Scenario, SimulationConfig, SimulationState, StationResponse
from .simulation import Simulation, handover_demo

HISTORY_LIMIT = 1000


class SimulationService:
    def __init__(self) -> None:
        self._lock = RLock()
        self.reset()

    def reset(self, scenario: Scenario = "default") -> SimulationState:
        with self._lock:
            return self._start(scenario, SimulationConfig())

    def configure(self, changes: SimulationConfig) -> SimulationState:
        with self._lock:
            config = self._config.model_copy(update=changes.model_dump(exclude_unset=True))
            return self._start(self._scenario, config)

    def _start(self, scenario: Scenario, config: SimulationConfig) -> SimulationState:
        """Build the new simulation completely before replacing the active one."""
        sim = handover_demo() if scenario == "demo" else Simulation()
        sim.time_step = config.time_step
        sim.minimum_rsrp_dbm = config.minimum_rsrp_dbm
        sim.handover = HandoverConfig(
            config.hysteresis_db, config.time_to_trigger_s, config.minimum_target_rsrp_dbm
        )
        sim.radio = RadioModel(
            config.reference_distance_m, config.reference_loss_db, config.path_loss_exponent
        )
        sim.performance = PerformanceConfig(
            config.bandwidth_mhz, config.noise_dbm, config.efficiency, config.base_latency_ms
        )
        for station in sim.base_stations:
            station.reference_signal_power_dbm = config.reference_signal_power_dbm
        sim.associate_devices()
        self._simulation = sim
        self._scenario = scenario
        self._config = config
        return self.state()

    def step(self, steps: int) -> SimulationState:
        with self._lock:
            for _ in range(steps):
                self._simulation.step()
            self._simulation.retain_recent_history(HISTORY_LIMIT)
            return self.state()

    def state(self) -> SimulationState:
        """Copy mutable UE data under the lock. Snapshot records are already frozen."""
        with self._lock:
            sim = self._simulation
            latest = sim.metrics_history[-1]
            devices = [
                DeviceResponse(**asdict(ue), metrics=metrics)
                for ue, metrics in zip(sim.devices, latest.devices, strict=True)
            ]
            stations = [
                StationResponse(
                    **asdict(station), metrics=metrics,
                    connected_device_ids=[
                        ue.id for ue in devices if ue.connected_base_station_id == station.id
                    ],
                )
                for station, metrics in zip(sim.base_stations, latest.cells, strict=True)
            ]
            return SimulationState(
                tick=latest.tick, timestamp_s=latest.timestamp_s,
                scenario=self._scenario, config=self._config.model_copy(),
                devices=devices, base_stations=stations, metrics=latest.network,
            )

    def history(self, limit: int) -> list[SimulationSnapshot]:
        with self._lock:
            return self._simulation.metrics_history[-limit:]

    def handovers(self, limit: int) -> list[HandoverEvent]:
        with self._lock:
            return self._simulation.handover_history[-limit:]
