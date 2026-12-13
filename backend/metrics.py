"""Educational estimates only. RSRP proxies for received power with full
co-channel interference from every neighbor, even idle cells. This is not
a standards-compliant SINR measurement or measured network performance.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite, log, log10, log1p
from statistics import mean

from .models import BaseStation, UserEquipment


def dbm_to_mw(dbm: float) -> float:
    if not isfinite(dbm):
        raise ValueError("Power in dBm must be finite")
    try:
        power = 10.0 ** (dbm / 10)
    except OverflowError as error:
        raise ValueError("Power exceeds numeric range") from error
    if power == 0:
        raise ValueError("Power is too small to represent")
    return power


def linear_to_db(ratio: float) -> float:
    if not isfinite(ratio) or ratio <= 0:
        raise ValueError("Power ratio must be positive and finite")
    return 10 * log10(ratio)


@dataclass(frozen=True)
class PerformanceConfig:
    bandwidth_mhz: float = 20.0
    noise_dbm: float = -100.0
    efficiency: float = 0.7
    base_latency_ms: float = 5.0

    def __post_init__(self) -> None:
        dbm_to_mw(self.noise_dbm)
        if not isfinite(self.bandwidth_mhz) or self.bandwidth_mhz <= 0:
            raise ValueError("Bandwidth must be positive and finite")
        if not 0 <= self.efficiency <= 1:
            raise ValueError("Efficiency must be between zero and one")
        if not isfinite(4 * self.base_latency_ms) or self.base_latency_ms <= 0:
            raise ValueError("Base latency must be positive with a finite upper bound")


@dataclass(frozen=True)
class DeviceMetrics:
    ue_id: int
    station_id: int | None
    serving_rsrp_dbm: float | None
    sinr_db: float | None
    throughput_mbps: float
    latency_ms: float | None


@dataclass(frozen=True)
class CellMetrics:
    station_id: int
    connected_devices: int
    max_capacity: int
    load_percent: float
    throughput_mbps: float
    average_rsrp_dbm: float | None
    average_sinr_db: float | None


@dataclass(frozen=True)
class NetworkMetrics:
    total_devices: int
    connected_devices: int
    disconnected_devices: int
    average_rsrp_dbm: float | None
    average_sinr_db: float | None
    average_throughput_mbps: float | None
    total_throughput_mbps: float
    average_latency_ms: float | None
    coverage_percent: float
    total_handovers: int


@dataclass(frozen=True)
class SimulationSnapshot:
    tick: int
    timestamp_s: float
    devices: tuple[DeviceMetrics, ...]
    cells: tuple[CellMetrics, ...]
    network: NetworkMetrics


def sinr_linear(serving_dbm: float, neighbors_dbm: Iterable[float], noise_dbm: float) -> float:
    """Sum interference and effective noise in milliwatts before dividing."""
    interference = sum(dbm_to_mw(power) for power in neighbors_dbm)
    ratio = dbm_to_mw(serving_dbm) / (interference + dbm_to_mw(noise_dbm))
    if not isfinite(ratio) or ratio <= 0:
        raise ValueError("SINR outside representable range")
    return ratio


def throughput_mbps(sinr: float, count: int, config: PerformanceConfig) -> float:
    """Equal bandwidth sharing. MHz times bits/s/Hz gives Mbps."""
    if count <= 0 or not isfinite(sinr) or sinr < 0:
        raise ValueError("Expected a positive device count and non-negative finite SINR")
    rate = config.efficiency * (config.bandwidth_mhz / count) * (log1p(sinr) / log(2))
    if not isfinite(rate):
        raise ValueError("Throughput exceeds numeric range")
    return rate


def latency_ms(sinr: float, utilization: float, config: PerformanceConfig) -> float:
    """Heuristic: base * (1 + 2u + 1/(1+SINR)). Load u adds up to two
    base delays and weak linear SINR adds up to one. Range: base to 4 * base.
    """
    if not 0 <= utilization <= 1 or not isfinite(sinr) or sinr < 0:
        raise ValueError("Expected utilization in [0, 1] and non-negative finite SINR")
    return config.base_latency_ms * (1 + 2 * utilization + 1 / (1 + sinr))


def _average(values: Iterable[float | None]) -> float | None:
    """Arithmetic mean in displayed units, excluding unavailable readings."""
    readings = [value for value in values if value is not None]
    return mean(readings) if readings else None


def _total(devices: Iterable[DeviceMetrics]) -> float:
    total = sum((device.throughput_mbps for device in devices), 0.0)
    if not isfinite(total):
        raise ValueError("Aggregate throughput exceeds numeric range")
    return total


def build_snapshot(
    devices: list[UserEquipment], stations: list[BaseStation], config: PerformanceConfig,
    *, tick: int, timestamp_s: float, minimum_rsrp_dbm: float, total_handovers: int,
) -> SimulationSnapshot:
    """Coverage counts connected UEs meeting the serving threshold over all UEs."""
    counts = Counter(d.connected_base_station_id for d in devices)
    utilization = {
        s.id: counts[s.id] / s.max_capacity if s.max_capacity else 0.0 for s in stations
    }
    readings: list[DeviceMetrics] = []
    by_cell: dict[int, list[DeviceMetrics]] = {s.id: [] for s in stations}
    for ue in devices:
        cell = ue.connected_base_station_id
        power = ue.serving_rsrp_dbm
        if cell is None or power is None:
            reading = DeviceMetrics(ue.id, cell, None, None, 0.0, None)
        else:
            ratio = sinr_linear(power, ue.candidate_rsrp_dbm.values(), config.noise_dbm)
            reading = DeviceMetrics(
                ue.id, cell, power, linear_to_db(ratio),
                throughput_mbps(ratio, counts[cell], config),
                latency_ms(ratio, utilization[cell], config),
            )
        readings.append(reading)
        if cell is not None:
            by_cell[cell].append(reading)

    cells = []
    for station in stations:
        members = by_cell[station.id]
        cells.append(CellMetrics(
            station.id, len(members), station.max_capacity,
            100 * utilization[station.id], _total(members),
            _average(d.serving_rsrp_dbm for d in members),
            _average(d.sinr_db for d in members),
        ))

    connected = [d for d in readings if d.station_id is not None]
    covered = sum(
        d.serving_rsrp_dbm is not None and d.serving_rsrp_dbm >= minimum_rsrp_dbm
        for d in connected
    )
    network = NetworkMetrics(
        total_devices=len(devices),
        connected_devices=len(connected),
        disconnected_devices=len(devices) - len(connected),
        average_rsrp_dbm=_average(d.serving_rsrp_dbm for d in connected),
        average_sinr_db=_average(d.sinr_db for d in connected),
        average_throughput_mbps=_average(d.throughput_mbps for d in connected),
        total_throughput_mbps=_total(connected),
        average_latency_ms=_average(d.latency_ms for d in connected),
        coverage_percent=100 * covered / len(devices) if devices else 0.0,
        total_handovers=total_handovers,
    )
    return SimulationSnapshot(tick, timestamp_s, tuple(readings), tuple(cells), network)
