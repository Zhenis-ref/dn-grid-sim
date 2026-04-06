from __future__ import annotations
import numpy as np


class Scenario:
    def __init__(self, steps: int, seed: int = 45):
        self.steps = steps
        self.rng = np.random.default_rng(seed)
        self._data = self._build()

    def _build(self):
        out = []
        x = np.linspace(0, 2*np.pi, self.steps, endpoint=False)
        solar = np.clip(32 * np.sin(np.linspace(-np.pi/2, 3*np.pi/2, self.steps)), 0, None)
        wind = 16 + 4*np.sin(4*x + 0.9) + self.rng.normal(0, 2.0, self.steps)
        load_total = 86 + 6*np.sin(x) + self.rng.normal(0, 1.5, self.steps)
        for i in range(self.steps):
            if 30 <= i <= 60:
                load_total[i] += 3.5
                wind[i] *= 0.85
            out.append({
                "solar": float(max(0.0, solar[i])),
                "wind": float(max(0.0, wind[i])),
                "loads": {"N1": float(0.30*load_total[i]), "N2": float(0.33*load_total[i]), "N3": float(0.37*load_total[i])},
            })
        return out

    def at(self, t: int):
        return self._data[t]
