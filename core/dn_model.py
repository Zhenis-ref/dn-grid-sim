from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Dict


@dataclass
class DNParams:
    A: float
    k: float
    Ncrit: float
    p: float
    eps: float
    beta: float


def alpha(delta_n: float, delta_d: float, params: DNParams) -> float:
    gate = 1.0 + math.exp(-params.k * (delta_n - params.Ncrit))
    denom = gate * ((delta_d ** params.p) + params.eps)
    return params.A / denom


def dSdt(delta_n: float, delta_d: float, params: DNParams) -> float:
    return alpha(delta_n, delta_d, params) * delta_n + params.beta * delta_d


def delta_n(metrics: Dict[str, float], weights: Dict[str, float]) -> float:
    return (
        weights["w1"] * metrics["power_imbalance"]
        + weights["w2"] * metrics["load_ramp"]
        + weights["w3"] * metrics["res_ramp"]
        + weights.get("w4", 0.0) * metrics.get("node_imbalance", 0.0)
    )


def integrate_s(prev_s: float, dsdt: float, dt: float) -> float:
    return prev_s + dsdt * dt
