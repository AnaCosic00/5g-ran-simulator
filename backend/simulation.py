"""Simulate device movement with fixed initial station associations."""

from math import hypot, isfinite
from random import Random

from .models import BaseStation, UserEquipment

AREA_SIZE = 100


class Simulation:
    def __init__(self, time_step: float = 1.0) -> None:
        if not isfinite(time_step) or time_step <= 0:
            raise ValueError("time_step must be positive and finite")
        self.time_step = time_step
        self.tick = 0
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
        self._associated = True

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
        self.tick += 1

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
        print(f"\nTick {self.tick}")
        for station in self.base_stations:
            load = sum(
                device.connected_base_station_id == station.id for device in self.devices
            )
            print(f"gNodeB {station.id} ({station.x}, {station.y})  {load}/{station.max_capacity} devices")

        print()
        for device in self.devices:
            station_id = device.connected_base_station_id
            target = f"gNodeB {station_id}" if station_id is not None else "Disconnected"
            print(
                f"UE {device.id:2} position=({device.x:6.2f}, {device.y:6.2f}) "
                f"velocity=({device.velocity_x:+5.2f}, {device.velocity_y:+5.2f}) "
                f"-> {target}"
            )


if __name__ == "__main__":
    simulation = Simulation(time_step=1.0)
    simulation.run(steps=5)
