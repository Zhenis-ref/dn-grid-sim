from __future__ import annotations
import numpy as np


class Scenario:
    def __init__(self, steps: int, seed: int = 44):
        self.steps = steps
        self.rng = np.random.default_rng(seed)
        self._data = self._build()

    def _build(self):
        out = []
        x = np.linspace(0, 2*np.pi, self.steps, endpoint=False)
        solar = np.clip(50 * np.sin(np.linspace(-np.pi/2, 3*np.pi/2, self.steps)), 0, None)
        wind = 22 + 10*np.sin(5*x + 0.2) + self.rng.normal(0, 5.0, self.steps)
        load_total = 84 + 12*np.sin(x - 0.5) + 9*np.sin(3*x) + self.rng.normal(0, 3.5, self.steps)
        shock_idx = {18, 19, 20, 51, 52, 74}
        for i in range(self.steps):
            s = solar[i]
            w = wind[i]
            l = load_total[i]
            if i in shock_idx:
                s *= 0.45
                w *= 0.50
                l += 12
            out.append({
                "solar": float(max(0.0, s)),
                "wind": float(max(0.0, w)),
                "loads": {"N1": float(0.27*l), "N2": float(0.38*l), "N3": float(0.35*l)},
            })
        return out

    def at(self, t: int):
        return self._data[t]
