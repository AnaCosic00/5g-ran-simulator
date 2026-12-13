"""Run a single round of device association in a 100 by 100 area."""

from math import hypot
from random import Random

from .models import BaseStation, UserEquipment


class Simulation:
    def __init__(self) -> None:
        rng = Random(42)
        self.base_stations = [
            BaseStation(id=1, x=20, y=20, max_capacity=4),
            BaseStation(id=2, x=80, y=20, max_capacity=4),
            BaseStation(id=3, x=50, y=80, max_capacity=4),
        ]
        self.devices = [
            UserEquipment(id=device_id, x=rng.randint(0, 100), y=rng.randint(0, 100))
            for device_id in range(1, 11)
        ]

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

    def print_results(self) -> None:
        for station in self.base_stations:
            load = sum(
                device.connected_base_station_id == station.id for device in self.devices
            )
            print(f"gNodeB {station.id} ({station.x}, {station.y})  {load}/{station.max_capacity} devices")

        print()
        for device in self.devices:
            station_id = device.connected_base_station_id
            target = f"gNodeB {station_id}" if station_id is not None else "Disconnected"
            print(f"UE {device.id:2} ({device.x:3}, {device.y:3}) -> {target}")


if __name__ == "__main__":
    simulation = Simulation()
    simulation.associate_devices()
    simulation.print_results()
