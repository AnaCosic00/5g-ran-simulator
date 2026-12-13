from backend.models import BaseStation, UserEquipment
from backend.simulation import Simulation


def test_distance() -> None:
    device = UserEquipment(id=1, x=2, y=3)
    station = BaseStation(id=1, x=5, y=7, max_capacity=1)
    assert Simulation.distance(device, station) == 5


def test_nearest_station() -> None:
    simulation = Simulation()
    device = UserEquipment(id=1, x=79, y=21)
    simulation.devices = [device]

    simulation.associate_devices()

    assert device.connected_base_station_id == 2


def test_capacity_fallback_and_exhaustion() -> None:
    simulation = Simulation()
    simulation.base_stations = [
        BaseStation(id=1, x=0, y=0, max_capacity=1),
        BaseStation(id=2, x=10, y=0, max_capacity=1),
    ]
    simulation.devices = [UserEquipment(id=i, x=i, y=0) for i in range(1, 4)]

    simulation.associate_devices()

    assert [device.connected_base_station_id for device in simulation.devices] == [
        1, 2, None
    ]
