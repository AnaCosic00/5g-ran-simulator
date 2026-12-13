"""Objects in the virtual network."""

from dataclasses import dataclass


@dataclass
class BaseStation:
    """A gNodeB with a maximum number of connected devices."""

    id: int
    x: float
    y: float
    max_capacity: int


@dataclass
class UserEquipment:
    """A device starts disconnected."""

    id: int
    x: float
    y: float
    connected_base_station_id: int | None = None
    velocity_x: float = 0.0
    velocity_y: float = 0.0
