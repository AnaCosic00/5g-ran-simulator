"""Simulate device movement, radio measurements and handovers."""

from math import hypot, isfinite
from random import Random

from .handover import HandoverConfig, HandoverEvent, evaluate_handovers
from .metrics import PerformanceConfig, SimulationSnapshot, build_snapshot
from .models import BaseStation, UserEquipment
from .radio import RadioModel

AREA_SIZE = 100  # meters


class Simulation:
    """Each tick advances time by time_step seconds."""

    def __init__(
        self,
        time_step: float = 1.0,
        minimum_rsrp_dbm: float = -110.0,
        radio: RadioModel | None = None,
        handover: HandoverConfig | None = None,
        performance: PerformanceConfig | None = None,
    ) -> None:
        if not isfinite(minimum_rsrp_dbm):
            raise ValueError("Minimum RSRP must be finite")
        self.minimum_rsrp_dbm = minimum_rsrp_dbm
        self.radio = radio if radio is not None else RadioModel()
        if not isfinite(time_step) or time_step <= 0:
            raise ValueError("time_step must be positive and finite")
        self.time_step = time_step
        self.tick = 0
        self.performance = performance or PerformanceConfig()
        self.metrics_history: list[SimulationSnapshot] = []
        self.handover = handover or HandoverConfig()
        self.handover_history: list[HandoverEvent] = []
        self._expired_handovers = 0
        self._associated = False
        rng = Random(42)
        self.base_stations = [
            BaseStation(id=1, x=20, y=20, max_capacity=4),
            BaseStation(id=2, x=80, y=20, max_capacity=4),
            BaseStation(id=3, x=50, y=80, max_capacity=4),
        ]
        self.devices = [
            UserEquipment(
                id=device_id, x=rng.randint(0, AREA_SIZE), y=rng.randint(0, AREA_SIZE)
            )
            for device_id in range(1, 11)
        ]
        # Draw velocities after positions to preserve the original layout.
        for device in self.devices:
            device.velocity_x = rng.uniform(-5, 5)
            device.velocity_y = rng.uniform(-5, 5)

    @staticmethod
    def distance(device: UserEquipment, station: BaseStation) -> float:
        return hypot(device.x - station.x, device.y - station.y)

    def associate_devices(self) -> None:
        """Assign devices in list order, starting with all slots free."""
        loads = {station.id: 0 for station in self.base_stations}
        for device in self.devices:
            device.reset_handover()
            available = [
                station
                for station in self.base_stations
                if loads[station.id] < station.max_capacity
            ]
            if not available:
                device.connected_base_station_id = None
                continue

            nearest = min(available, key=lambda station: self.distance(device, station))
            device.connected_base_station_id = nearest.id
            loads[nearest.id] += 1
        self.update_measurements()
        self._associated = True
        self.metrics_history.append(self._snapshot())

    def _snapshot(self) -> SimulationSnapshot:
        return build_snapshot(
            self.devices, self.base_stations, self.performance,
            tick=self.tick, timestamp_s=self.tick * self.time_step,
            minimum_rsrp_dbm=self.minimum_rsrp_dbm, total_handovers=self.total_handovers,
        )

    def update_measurements(self) -> None:
        """Measure every station, including full cells, without changing connections."""
        for device in self.devices:
            measurements = {
                station.id: self.radio.estimate_rsrp_dbm(
                    self.distance(device, station), station.reference_signal_power_dbm
                )
                for station in self.base_stations
            }
            serving_id = device.connected_base_station_id
            device.serving_rsrp_dbm = (
                measurements.pop(serving_id, None) if serving_id is not None else None
            )
            device.candidate_rsrp_dbm = measurements

    def _move_axis(self, position: float, velocity: float) -> tuple[float, float]:
        # A round trip spans two area widths, even for steps crossing many edges.
        offset = (position + velocity * self.time_step) % (2 * AREA_SIZE)
        if offset == 0:
            return 0.0, abs(velocity)
        if offset == AREA_SIZE:
            return float(AREA_SIZE), -abs(velocity)
        if offset > AREA_SIZE:
            return 2 * AREA_SIZE - offset, -velocity
        return offset, velocity

    def move_devices(self) -> None:
        for device in self.devices:
            device.x, device.velocity_x = self._move_axis(device.x, device.velocity_x)
            device.y, device.velocity_y = self._move_axis(device.y, device.velocity_y)

    def step(self) -> None:
        if not self._associated:
            self.associate_devices()
        self.move_devices()
        self.update_measurements()
        self.tick += 1
        events = evaluate_handovers(
            self.devices, self.base_stations, self.handover, self.tick, self.time_step
        )
        self.handover_history.extend(events)
        self.metrics_history.append(self._snapshot())

    @property
    def total_handovers(self) -> int:
        return self._expired_handovers + len(self.handover_history)

    def retain_recent_history(self, limit: int) -> None:
        """Bound service memory while preserving cumulative KPIs across eviction."""
        if limit < 1:
            raise ValueError("History limit must be positive")
        self._expired_handovers += max(0, len(self.handover_history) - limit)
        del self.handover_history[:-limit]
        del self.metrics_history[:-limit]

    def run(self, steps: int) -> None:
        """Print the starting state and each subsequent tick."""
        if steps < 0:
            raise ValueError("steps must be non-negative")
        if not self._associated:
            self.associate_devices()
        self.print_results()
        for _ in range(steps):
            self.step()
            self.print_results()

    def print_results(self) -> None:
        print(f"\nTick {self.tick} | minimum RSRP {self.minimum_rsrp_dbm:g} dBm")
        print(f"Total handovers: {self.total_handovers}")
        for event in self.handover_history:
            if event.tick == self.tick:
                print(
                    f"Handover at {event.timestamp_s:g} s | UE {event.ue_id}: "
                    f"gNodeB {event.source_id} ({event.source_rsrp_dbm:.2f} dBm) -> "
                    f"gNodeB {event.target_id} ({event.target_rsrp_dbm:.2f} dBm)"
                )
        snapshot = self.metrics_history[-1] if self.metrics_history else self._snapshot()
        network = snapshot.network

        def display(value: float | None) -> str:
            return "N/A" if value is None else f"{value:.2f}"

        print(
            f"Network at {snapshot.timestamp_s:g} s | devices={network.total_devices} "
            f"connected={network.connected_devices} disconnected={network.disconnected_devices} "
            f"coverage={network.coverage_percent:.1f}%"
        )
        print(
            f"Estimated throughput={network.total_throughput_mbps:.2f} Mbps | "
            f"Connected UE averages: {display(network.average_throughput_mbps)} Mbps, "
            f"RSRP={display(network.average_rsrp_dbm)} dBm, "
            f"SINR={display(network.average_sinr_db)} dB, "
            f"latency={display(network.average_latency_ms)} ms"
        )
        for station, cell in zip(self.base_stations, snapshot.cells):
            print(
                f"gNodeB {station.id} ({station.x}, {station.y}) m  "
                f"{cell.connected_devices}/{cell.max_capacity} devices "
                f"load={cell.load_percent:.1f}% | {cell.throughput_mbps:.2f} Mbps"
            )

        print()
        for device in self.devices:
            station_id = device.connected_base_station_id
            target = f"gNodeB {station_id}" if station_id is not None else "Disconnected"
            power = device.serving_rsrp_dbm
            serving = "N/A" if power is None else f"{power:.2f} dBm"
            below = "N/A" if power is None else str(power < self.minimum_rsrp_dbm)
            candidates = device.candidate_rsrp_dbm
            strongest = "N/A"
            if candidates:
                best = max(candidates, key=candidates.__getitem__)
                strongest = f"gNodeB {best} ({candidates[best]:.2f} dBm)"
            print(
                f"UE {device.id:2} position=({device.x:6.2f}, {device.y:6.2f}) m "
                f"velocity=({device.velocity_x:+5.2f}, {device.velocity_y:+5.2f}) m/s "
                f"-> {target} | RSRP={serving} | below minimum={below} "
                f"| strongest candidate={strongest}"
            )


def handover_demo() -> Simulation:
    """One UE travels from station 1 toward station 2 at 10 m/s."""
    simulation = Simulation()
    simulation.base_stations = [BaseStation(1, 10, 50, 1), BaseStation(2, 90, 50, 1)]
    simulation.devices = [UserEquipment(1, 10, 50, velocity_x=10)]
    return simulation


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="Run the handover example")
    if parser.parse_args().demo:
        handover_demo().run(steps=8)
    else:
        Simulation().run(steps=5)
