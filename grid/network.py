from __future__ import annotations
from typing import Dict, Tuple


class SimpleNetwork:
    def __init__(self, flow_limit: float):
        self.flow_limit = flow_limit
        self.links = [("N1", "N2"), ("N2", "N3"), ("N1", "N3")]

    def node_balances(self, injections: Dict[str, float], loads: Dict[str, float]) -> Dict[str, float]:
        return {n: injections.get(n, 0.0) - loads.get(n, 0.0) for n in set(injections) | set(loads)}

    def transfer_penalty(self, balances: Dict[str, float]) -> Tuple[float, Dict[str, float]]:
        # crude quasi-stationary proxy: penalize node deficits that exceed what neighbors could plausibly absorb
        over = 0.0
        clipped = {}
        for node, bal in balances.items():
            clipped[node] = max(-self.flow_limit, min(self.flow_limit, bal))
            over += max(0.0, abs(bal) - self.flow_limit)
        return over, clipped
