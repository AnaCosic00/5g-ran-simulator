"""Educational NR A3-inspired mobility model.

This simplified comparison omits RRC signaling and the full 3GPP A3 procedure.
"""

from collections import Counter
from dataclasses import dataclass
from math import isclose, isfinite

from .models import BaseStation, UserEquipment


@dataclass(frozen=True)
class HandoverEvent:
    tick: int
    timestamp_s: float
    ue_id: int
    source_id: int
    target_id: int
    source_rsrp_dbm: float
    target_rsrp_dbm: float


@dataclass(frozen=True)
class HandoverConfig:
    hysteresis_db: float = 3.0
    time_to_trigger_s: float = 3.0
    minimum_target_rsrp_dbm: float = -110.0

    def __post_init__(self) -> None:
        if not isfinite(self.hysteresis_db) or self.hysteresis_db < 0:
            raise ValueError("Hysteresis must be finite and non-negative")
        if not isfinite(self.time_to_trigger_s) or self.time_to_trigger_s < 0:
            raise ValueError("Time-to-trigger must be finite and non-negative")
        if not isfinite(self.minimum_target_rsrp_dbm):
            raise ValueError("Minimum target RSRP must be finite")


def ready_target(
    device: UserEquipment, available: set[int], config: HandoverConfig, time_step: float
) -> int | None:
    """Track one continuous run of qualifying measurements per device."""
    serving = device.serving_rsrp_dbm
    if device.connected_base_station_id is None or serving is None:
        device.reset_handover()
        return None

    candidates = device.candidate_rsrp_dbm
    eligible = [
        cell for cell, power in candidates.items()
        if cell in available and power >= config.minimum_target_rsrp_dbm
        and power > serving + config.hysteresis_db
    ]
    if not eligible:
        device.reset_handover()
        return None

    target = max(eligible, key=candidates.__getitem__)
    if target != device.pending_target_id:
        # The first qualifying sample starts the clock at zero.
        device.pending_target_id = target
        device.pending_elapsed_s = 0.0
    else:
        device.pending_elapsed_s += time_step

    elapsed = device.pending_elapsed_s
    trigger = config.time_to_trigger_s
    if elapsed >= trigger or isclose(elapsed, trigger, rel_tol=1e-12):
        return target
    return None


def evaluate_handovers(
    devices: list[UserEquipment],
    stations: list[BaseStation],
    config: HandoverConfig,
    tick: int,
    time_step: float,
) -> list[HandoverEvent]:
    """Decide from a common load snapshot, then allocate slots in UE list order."""
    loads = Counter(d.connected_base_station_id for d in devices)
    capacity = {station.id: station.max_capacity for station in stations}
    available = {cell for cell in capacity if loads[cell] < capacity[cell]}
    decisions = [
        (device, ready_target(device, available, config, time_step))
        for device in devices
    ]
    events = []
    for device, target in decisions:
        source = device.connected_base_station_id
        power = device.serving_rsrp_dbm
        if target is None or source is None or power is None:
            continue
        device.reset_handover()
        if loads[target] >= capacity[target]:
            continue

        target_power = device.candidate_rsrp_dbm.pop(target)
        device.candidate_rsrp_dbm[source] = power
        device.serving_rsrp_dbm = target_power
        device.connected_base_station_id = target
        loads[source] -= 1
        loads[target] += 1
        events.append(HandoverEvent(
            tick, tick * time_step, device.id, source, target, power, target_power
        ))

    # A pending timer cannot continue through a full-cell interval.
    for device in devices:
        pending = device.pending_target_id
        if pending is not None and loads[pending] >= capacity[pending]:
            device.reset_handover()
    return events
