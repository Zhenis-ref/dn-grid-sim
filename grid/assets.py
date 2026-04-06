from __future__ import annotations
from dataclasses import dataclass


@dataclass
class Generator:
    name: str
    node: str
    p_min: float
    p_max: float
    ramp_rate: float
    cost: float
    setpoint: float
    kind: str

    def clip_target(self, target: float) -> float:
        low = max(self.p_min, self.setpoint - self.ramp_rate)
        high = min(self.p_max, self.setpoint + self.ramp_rate)
        return max(low, min(high, target))


@dataclass
class Renewable:
    name: str
    node: str
    available: float
    dispatch: float
    kind: str


@dataclass
class Battery:
    name: str
    node: str
    p_max_charge: float
    p_max_discharge: float
    soc: float
    soc_min: float
    soc_max: float
    eta: float
    energy_capacity: float
    dispatch: float = 0.0

    def feasible_dispatch(self, request: float, dt: float) -> float:
        # dispatch > 0 means discharge to grid, < 0 means charge from grid
        if request >= 0:
            max_from_soc = (self.soc - self.soc_min) * self.energy_capacity * self.eta / max(dt, 1e-9)
            return max(0.0, min(request, self.p_max_discharge, max_from_soc))
        max_to_soc = (self.soc_max - self.soc) * self.energy_capacity / (self.eta * max(dt, 1e-9))
        return -max(0.0, min(abs(request), self.p_max_charge, max_to_soc))

    def apply(self, dispatch: float, dt: float) -> None:
        self.dispatch = dispatch
        if dispatch >= 0:
            self.soc -= dispatch * dt / (self.energy_capacity * self.eta)
        else:
            self.soc += abs(dispatch) * dt * self.eta / self.energy_capacity
        self.soc = max(self.soc_min, min(self.soc_max, self.soc))
