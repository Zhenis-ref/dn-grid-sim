from __future__ import annotations
import numpy as np


class Scenario:
    def __init__(self, steps: int, seed: int = 43):
        self.steps = steps
        self.rng = np.random.default_rng(seed)
        self._data = self._build()

    def _build(self):
        out = []
        x = np.linspace(0, 2*np.pi, self.steps, endpoint=False)
        solar = np.clip(48 * np.sin(np.linspace(-np.pi/2, 3*np.pi/2, self.steps)), 0, None)
        cloud = 1.0 - 0.18 * np.maximum(0, np.sin(4*x + 0.7))
        solar *= cloud
        wind = 24 + 8*np.sin(3*x + 1.4) + self.rng.normal(0, 2.8, self.steps)
        load_total = 80 + 9*np.sin(x - 0.4) + 4*np.sin(2*x + 0.8) + self.rng.normal(0, 1.8, self.steps)
        for i in range(self.steps):
            out.append({
                "solar": float(max(0.0, solar[i])),
                "wind": float(max(0.0, wind[i])),
                "loads": {"N1": float(0.28*load_total[i]), "N2": float(0.37*load_total[i]), "N3": float(0.35*load_total[i])},
            })
        return out

    def at(self, t: int):
        return self._data[t]
