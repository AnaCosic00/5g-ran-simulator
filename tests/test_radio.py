import pytest

from backend.models import BaseStation, UserEquipment
from backend.radio import RadioModel
from backend.simulation import Simulation


def test_default_loss_and_received_power() -> None:
    radio = RadioModel()
    assert radio.path_loss_db(10) == 70
    assert radio.estimate_rsrp_dbm(10, 20) == -50
    assert radio.estimate_rsrp_dbm(100, 20) == -80


def test_custom_model_and_distance_clamp() -> None:
    radio = RadioModel(reference_distance_m=2, reference_loss_db=35, path_loss_exponent=2)
    for distance in (0, 1, 2):
        assert radio.path_loss_db(distance) == 35
    assert radio.path_loss_db(20) == pytest.approx(55)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_inputs(value: float) -> None:
    with pytest.raises(ValueError):
        RadioModel().path_loss_db(value)
    with pytest.raises(ValueError):
        RadioModel().estimate_rsrp_dbm(1, value)
    with pytest.raises(ValueError):
        Simulation(minimum_rsrp_dbm=value)
    with pytest.raises(ValueError):
        RadioModel(reference_distance_m=value)
    with pytest.raises(ValueError):
        RadioModel(reference_loss_db=value)
    with pytest.raises(ValueError):
        RadioModel(path_loss_exponent=value)


def test_invalid_parameters() -> None:
    with pytest.raises(ValueError):
        RadioModel().path_loss_db(-1)
    with pytest.raises(ValueError):
        RadioModel(reference_distance_m=0)
    with pytest.raises(ValueError):
        RadioModel(reference_loss_db=-1)
    with pytest.raises(ValueError):
        RadioModel(path_loss_exponent=0)


def test_movement_and_threshold_without_reassignment(capsys: pytest.CaptureFixture[str]) -> None:
    simulation = Simulation(minimum_rsrp_dbm=-20)
    simulation.base_stations = [
        BaseStation(1, 0, 0, 1),
        BaseStation(2, 10, 0, 1, reference_signal_power_dbm=25),
        BaseStation(3, 20, 0, 1),
    ]
    device = UserEquipment(1, 0, 0, velocity_x=10)
    simulation.devices = [device]
    simulation.associate_devices()
    assert device.serving_rsrp_dbm == -20
    assert device.candidate_rsrp_dbm.keys() == {2, 3}
    assert device.candidate_rsrp_dbm[2] == -45
    simulation.print_results()
    assert "below minimum=False" in capsys.readouterr().out

    simulation.step()
    assert device.connected_base_station_id == 1
    assert device.serving_rsrp_dbm == -50
    assert device.candidate_rsrp_dbm == {2: -15, 3: -50}
    simulation.print_results()
    output = capsys.readouterr().out
    assert "below minimum=True" in output
    assert "strongest candidate=gNodeB 2" in output


def test_disconnected_device_measures_full_station() -> None:
    simulation = Simulation()
    simulation.base_stations = [BaseStation(1, 0, 0, 1)]
    first, second = UserEquipment(1, 0, 0), UserEquipment(2, 0, 0)
    assert first.candidate_rsrp_dbm is not second.candidate_rsrp_dbm
    simulation.devices = [first, second]
    simulation.associate_devices()
    assert first.candidate_rsrp_dbm == {}
    assert second.serving_rsrp_dbm is None
    assert second.candidate_rsrp_dbm == {1: -20}
