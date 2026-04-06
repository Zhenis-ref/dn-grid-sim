from __future__ import annotations
import os
import matplotlib.pyplot as plt


def plot_timeseries(results_by_mode, outdir: str, scenario: str):
    os.makedirs(outdir, exist_ok=True)
    fields = [("delta_n", "Delta N"), ("delta_d", "Delta D"), ("dsdt", "dS/dt"), ("S", "S(t)")]
    t = [r.t for r in next(iter(results_by_mode.values()))]
    for field, label in fields:
        plt.figure(figsize=(9, 4.5))
        for mode, results in results_by_mode.items():
            plt.plot(t, [getattr(r, field) for r in results], label=mode)
        plt.xlabel("t")
        plt.ylabel(label)
        plt.title(f"{label} — {scenario}")
        plt.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(outdir, f"{scenario}_{field}.png"), dpi=150)
        plt.close()
