"""Educational log-distance model. RSRP is an approximation, not a 3GPP measurement."""

from dataclasses import dataclass
from math import isfinite, log10


@dataclass(frozen=True)
class RadioModel:
    reference_distance_m: float = 1.0
    reference_loss_db: float = 40.0
    path_loss_exponent: float = 3.0

    def __post_init__(self) -> None:
        if not isfinite(self.reference_distance_m) or self.reference_distance_m <= 0:
            raise ValueError("Reference distance must be finite and positive")
        if not isfinite(self.reference_loss_db) or self.reference_loss_db < 0:
            raise ValueError("Reference loss must be finite and non-negative")
        if not isfinite(self.path_loss_exponent) or self.path_loss_exponent <= 0:
            raise ValueError("Path loss exponent must be finite and positive")

    def path_loss_db(self, distance_m: float) -> float:
        if not isfinite(distance_m) or distance_m < 0:
            raise ValueError("Distance must be finite and non-negative")
        if distance_m <= self.reference_distance_m:
            return self.reference_loss_db
        # Subtract logs to avoid overflow in the distance ratio.
        log_ratio = log10(distance_m) - log10(self.reference_distance_m)
        loss = self.reference_loss_db + 10 * log_ratio * self.path_loss_exponent
        if not isfinite(loss):
            raise ValueError("Path loss exceeds numeric range")
        return loss

    def estimate_rsrp_dbm(self, distance_m: float, transmit_power_dbm: float) -> float:
        if not isfinite(transmit_power_dbm):
            raise ValueError("Transmit power must be finite")
        power = transmit_power_dbm - self.path_loss_db(distance_m)
        if not isfinite(power):
            raise ValueError("Received power exceeds numeric range")
        return power
