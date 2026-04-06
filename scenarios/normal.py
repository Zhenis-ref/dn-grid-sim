from __future__ import annotations
import numpy as np


class Scenario:
    def __init__(self, steps: int, seed: int = 42):
        self.steps = steps
        self.rng = np.random.default_rng(seed)
        self._data = self._build()

    def _build(self):
        out = []
        x = np.linspace(0, 2*np.pi, self.steps, endpoint=False)
        solar = np.clip(35 * np.sin(np.linspace(-np.pi/2, 3*np.pi/2, self.steps)), 0, None)
        wind = 18 + 5*np.sin(2*x + 0.6) + self.rng.normal(0, 1.5, self.steps)
        load_total = 78 + 10*np.sin(x - 0.8) + 5*np.sin(2*x) + self.rng.normal(0, 1.2, self.steps)
        for i in range(self.steps):
            l1 = 0.30 * load_total[i]
            l2 = 0.35 * load_total[i]
            l3 = 0.35 * load_total[i]
            out.append({"solar": float(max(0.0, solar[i])), "wind": float(max(0.0, wind[i])), "loads": {"N1": float(l1), "N2": float(l2), "N3": float(l3)}})
        return out

    def at(self, t: int):
        return self._data[t]
