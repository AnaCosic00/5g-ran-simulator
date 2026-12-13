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


def test_movement_with_fractional_time_step() -> None:
    simulation = Simulation(time_step=0.5)
    device = UserEquipment(1, 10, 20, velocity_x=4, velocity_y=-3)
    simulation.devices = [device]
    simulation.move_devices()
    assert (device.x, device.y) == (12, 18.5)


def test_reflection_preserves_remaining_travel() -> None:
    simulation = Simulation()
    device = UserEquipment(1, 99, 2, velocity_x=4, velocity_y=-5)
    simulation.devices = [device]
    simulation.move_devices()
    assert (device.x, device.y) == (97, 3)
    assert (device.velocity_x, device.velocity_y) == (-4, 5)


def test_exact_edge_after_multiple_crossings() -> None:
    simulation = Simulation(time_step=50)
    device = UserEquipment(1, 50, 50, velocity_x=-5, velocity_y=5)
    simulation.devices = [device]
    simulation.move_devices()
    assert (device.x, device.y) == (0, 100)
    assert (device.velocity_x, device.velocity_y) == (5, -5)


def test_ticks_keep_initial_association() -> None:
    simulation = Simulation()
    device = UserEquipment(1, 20, 20, velocity_x=60)
    simulation.devices = [device]
    assert simulation.tick == 0
    simulation.step()
    assert simulation.tick == 1
    assert device.x == 80
    assert device.connected_base_station_id == 1
    simulation.run(steps=2)
    assert simulation.tick == 3
    assert device.connected_base_station_id == 1


def test_reproducible_movement() -> None:
    first = Simulation()
    second = Simulation()
    assert first.devices == second.devices
    assert any(d.velocity_x or d.velocity_y for d in first.devices)
    for _ in range(10):
        first.step()
        second.step()
        assert first.devices == second.devices
