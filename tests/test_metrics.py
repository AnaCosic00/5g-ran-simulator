from math import inf, nan

import pytest

from backend.metrics import (
    PerformanceConfig, dbm_to_mw, latency_ms, linear_to_db, sinr_linear, throughput_mbps,
)
from backend.models import BaseStation, UserEquipment
from backend.simulation import Simulation, handover_demo


def test_power_units_and_interference() -> None:
    assert dbm_to_mw(0) == 1
    assert dbm_to_mw(-30) == pytest.approx(0.001)
    assert linear_to_db(100) == 20
    assert linear_to_db(0.1) == -10
    assert sinr_linear(-80, [], -100) == pytest.approx(100)
    assert sinr_linear(-80, [-90, -90], -90) == pytest.approx(10 / 3)


@pytest.mark.parametrize("value", [nan, inf, -inf])
def test_nonfinite_inputs(value: float) -> None:
    with pytest.raises(ValueError):
        dbm_to_mw(value)
    with pytest.raises(ValueError):
        linear_to_db(value)
    with pytest.raises(ValueError):
        sinr_linear(-80, [value], -100)
    with pytest.raises(ValueError):
        PerformanceConfig(noise_dbm=value)


def test_invalid_ranges() -> None:
    for ratio in (-1, 0):
        with pytest.raises(ValueError):
            linear_to_db(ratio)
    for dbm in (-4000, 4000):
        with pytest.raises(ValueError):
            dbm_to_mw(dbm)
    with pytest.raises(ValueError):
        PerformanceConfig(bandwidth_mhz=0)
    with pytest.raises(ValueError):
        PerformanceConfig(efficiency=1.1)
    with pytest.raises(ValueError):
        PerformanceConfig(base_latency_ms=-5)
    with pytest.raises(ValueError):
        throughput_mbps(1, 0, PerformanceConfig())
    with pytest.raises(ValueError):
        latency_ms(1, 1.1, PerformanceConfig())


def test_sharing_and_latency_bounds() -> None:
    config = PerformanceConfig()
    assert throughput_mbps(3, 1, config) == 28
    assert throughput_mbps(3, 2, config) == 14
    assert throughput_mbps(0, 1, config) == 0
    assert latency_ms(0, 1, config) == 20
    assert latency_ms(1, 0.5, config) == 12.5
    assert 5 <= latency_ms(100, 0, config) < latency_ms(1, 0, config) < 12.5


def test_aggregation_and_threshold() -> None:
    config = PerformanceConfig(bandwidth_mhz=10, efficiency=0.5, noise_dbm=-50)
    sim = Simulation(minimum_rsrp_dbm=-20, performance=config)
    sim.base_stations = [BaseStation(1, 0, 0, 2)]
    sim.devices = [UserEquipment(i, x, 0) for i, x in enumerate([0, 10, 0])]
    sim.associate_devices()
    snapshot = sim.metrics_history[0]
    first, second, offline = snapshot.devices
    assert first.sinr_db == pytest.approx(30)
    assert second.throughput_mbps == pytest.approx(2.5)
    assert offline.throughput_mbps == 0
    assert offline.serving_rsrp_dbm is offline.sinr_db is offline.latency_ms is None
    cell = snapshot.cells[0]
    assert cell.load_percent == 100
    assert cell.average_rsrp_dbm == -35
    assert cell.average_sinr_db == pytest.approx(15)
    network = snapshot.network
    assert (network.total_devices, network.connected_devices, network.disconnected_devices) == (3, 2, 1)
    assert network.coverage_percent == pytest.approx(100 / 3)
    assert network.total_throughput_mbps == cell.throughput_mbps == first.throughput_mbps + 2.5
    assert network.average_throughput_mbps == cell.throughput_mbps / 2
    assert network.average_latency_ms == pytest.approx((15 + 5 / 1001 + 17.5) / 2)


@pytest.mark.parametrize("count", [0, 1])
def test_no_connections(count: int) -> None:
    sim = Simulation()
    sim.devices = sim.devices[:count]
    sim.base_stations = [BaseStation(1, 0, 0, 0)]
    sim.step()
    snapshot = sim.metrics_history[-1]
    cell = snapshot.cells[0]
    assert cell.load_percent == cell.throughput_mbps == 0
    assert cell.average_rsrp_dbm is cell.average_sinr_db is None
    network = snapshot.network
    assert network.disconnected_devices == count
    assert network.total_throughput_mbps == network.coverage_percent == 0
    assert network.average_throughput_mbps is network.average_latency_ms is None
    assert network.average_sinr_db is network.average_rsrp_dbm is None


def test_snapshot_history_and_network_totals() -> None:
    sim = Simulation(time_step=0.25)
    sim.step()
    sim.step()
    assert [(s.tick, s.timestamp_s) for s in sim.metrics_history] == [(0, 0), (1, 0.25), (2, 0.5)]
    initial = sim.metrics_history[0]
    assert initial.cells[2].load_percent == 50
    assert initial.network.total_throughput_mbps == pytest.approx(
        sum(cell.throughput_mbps for cell in initial.cells)
    )
    assert initial.network.average_rsrp_dbm == pytest.approx(
        sum(d.serving_rsrp_dbm for d in initial.devices) / 10
    )
    sim.devices[0].serving_rsrp_dbm = None
    sim.base_stations[0].max_capacity = 99
    assert initial.cells[0].max_capacity == 4
    assert initial.devices[0].serving_rsrp_dbm is not None
    assert initial.devices[0].sinr_db != sim.metrics_history[-1].devices[0].sinr_db


def test_handover_snapshot_uses_new_serving_cell() -> None:
    sim = handover_demo()
    for _ in range(8):
        sim.step()
    before, after = sim.metrics_history[-2:]
    assert before.network.total_handovers == 0
    assert after.network.total_handovers == 1
    assert before.devices[0].station_id == 1
    assert after.devices[0].station_id == 2
    assert [cell.load_percent for cell in after.cells] == [0, 100]
    assert after.cells[0].throughput_mbps == 0
    assert after.cells[1].throughput_mbps == after.network.total_throughput_mbps > 0
    event = sim.handover_history[0]
    expected = sinr_linear(event.target_rsrp_dbm, [event.source_rsrp_dbm], -100)
    assert after.network.average_sinr_db == pytest.approx(linear_to_db(expected))
