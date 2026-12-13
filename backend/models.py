"""Positions are in meters and velocity components are in meters per second."""

from dataclasses import dataclass, field


@dataclass
class BaseStation:
    """A gNodeB with a maximum number of connected devices."""

    id: int
    x: float
    y: float
    max_capacity: int
    reference_signal_power_dbm: float = 20.0


@dataclass
class UserEquipment:
    """A device starts disconnected."""

    id: int
    x: float
    y: float
    connected_base_station_id: int | None = None
    velocity_x: float = 0.0
    velocity_y: float = 0.0
    serving_rsrp_dbm: float | None = None
    candidate_rsrp_dbm: dict[int, float] = field(default_factory=dict)
    pending_target_id: int | None = None
    pending_elapsed_s: float = 0.0

    def reset_handover(self) -> None:
        self.pending_target_id = None
        self.pending_elapsed_s = 0.0
