from __future__ import annotations
from typing import Dict, List
import numpy as np


def summarize(results) -> Dict[str, float]:
    arr = lambda field: np.array([getattr(r, field) for r in results], dtype=float)
    out = {
        "sum_imbalance": float(arr("imbalance").sum()),
        "unserved_energy": float(arr("unserved").sum()),
        "curtailment": float(arr("curtailment").sum()),
        "balancing_cost": float(arr("cost").sum()),
        "switches": float(arr("switches").sum()),
        "critical_episodes": int(arr("critical").sum()),
        "mean_delta_n": float(arr("delta_n").mean()),
        "max_delta_n": float(arr("delta_n").max()),
        "mean_delta_d": float(arr("delta_d").mean()),
        "max_delta_d": float(arr("delta_d").max()),
        "mean_dsdt": float(arr("dsdt").mean()),
        "max_dsdt": float(arr("dsdt").max()),
        "integral_S": float(arr("S")[-1]),
        "time_above_Ncrit": int(np.sum(arr("delta_n") > 0.35)),
        "time_above_dsdt": int(np.sum(arr("dsdt") > 8.0)),
    }
    return out
