import pytest

from backend.handover import HandoverConfig, ready_target
from backend.models import BaseStation, UserEquipment
from backend.simulation import Simulation, handover_demo


def test_demo_event_and_measurements(capsys: pytest.CaptureFixture[str]) -> None:
    sim = handover_demo()
    sim.run(7)
    ue = sim.devices[0]
    assert sim.total_handovers == 0
    assert (ue.pending_target_id, ue.pending_elapsed_s) == (2, 2)
    sim.step()
    assert sim.total_handovers == 1
    event = sim.handover_history[0]
    assert (event.tick, event.timestamp_s, event.ue_id) == (8, 8, 1)
    assert (event.source_id, event.target_id) == (1, 2)
    assert event.source_rsrp_dbm == sim.radio.estimate_rsrp_dbm(80, 20)
    assert event.target_rsrp_dbm == ue.serving_rsrp_dbm == -20
    assert ue.candidate_rsrp_dbm == {1: event.source_rsrp_dbm}
    assert ue.connected_base_station_id == 2
    assert ue.pending_target_id is None
    sim.print_results()
    output = capsys.readouterr().out
    assert "Handover at 8 s" in output
    assert "Total handovers: 1" in output


def test_strict_margin_and_minimum_target() -> None:
    ue = UserEquipment(1, 0, 0, 1, serving_rsrp_dbm=-113)
    config = HandoverConfig(time_to_trigger_s=0)
    ue.candidate_rsrp_dbm = {2: -110}
    assert ready_target(ue, {2}, config, 1) is None
    ue.serving_rsrp_dbm = -120
    ue.candidate_rsrp_dbm[2] = -111
    assert ready_target(ue, {2}, config, 1) is None
    ue.candidate_rsrp_dbm[2] = -110
    assert ready_target(ue, {2}, config, 1) == 2


def test_change_and_loss_reset_timer() -> None:
    ue = UserEquipment(1, 0, 0, 1, serving_rsrp_dbm=-80)
    ue.candidate_rsrp_dbm = {2: -50, 3: -60}
    config = HandoverConfig()
    for _ in range(3):
        assert ready_target(ue, {2, 3}, config, 1) is None
    assert (ue.pending_target_id, ue.pending_elapsed_s) == (2, 2)
    ue.candidate_rsrp_dbm[3] = -40
    assert ready_target(ue, {2, 3}, config, 1) is None
    assert (ue.pending_target_id, ue.pending_elapsed_s) == (3, 0)
    ue.serving_rsrp_dbm = -41
    assert ready_target(ue, {2, 3}, config, 1) is None
    assert (ue.pending_target_id, ue.pending_elapsed_s) == (None, 0)


@pytest.mark.parametrize("dt,trigger_tick", [(0.5, 7), (0.1, 31), (2, 3)])
def test_elapsed_seconds(dt: float, trigger_tick: int) -> None:
    sim = Simulation(time_step=dt)
    sim.base_stations = [BaseStation(1, 0, 0, 1), BaseStation(2, 10, 0, 1)]
    ue = UserEquipment(1, 0, 0)
    sim.devices = [ue]
    sim.associate_devices()
    ue.x = 10
    for _ in range(trigger_tick - 1):
        sim.step()
        assert ue.connected_base_station_id == 1
    sim.step()
    assert ue.connected_base_station_id == 2
    assert sim.handover_history[0].timestamp_s == pytest.approx(trigger_tick * dt)


def test_contention_fallback_and_disconnected_device() -> None:
    sim = Simulation(handover=HandoverConfig(time_to_trigger_s=0))
    sim.base_stations = [
        BaseStation(1, 0, 0, 3), BaseStation(2, 90, 0, 1), BaseStation(3, 80, 0, 1)
    ]
    sim.devices = [UserEquipment(i, 0, 0) for i in range(6)]
    sim.associate_devices()
    # Free both targets before three connected devices compete for them.
    sim.devices = sim.devices[:3] + [sim.devices[-1]]
    for ue in sim.devices:
        ue.x = 90
    for expected in ([2, 1, 1, None], [2, 3, 1, None], [2, 3, 1, None]):
        sim.step()
        connections = [ue.connected_base_station_id for ue in sim.devices]
        assert connections == expected
        for station in sim.base_stations:
            assert connections.count(station.id) <= station.max_capacity
    assert sim.total_handovers == 2
    assert [event.tick for event in sim.handover_history] == [1, 2]


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf"), -1])
def test_invalid_config(value: float) -> None:
    with pytest.raises(ValueError):
        HandoverConfig(hysteresis_db=value)
    with pytest.raises(ValueError):
        HandoverConfig(time_to_trigger_s=value)
    if value != -1:
        with pytest.raises(ValueError):
            HandoverConfig(minimum_target_rsrp_dbm=value)
