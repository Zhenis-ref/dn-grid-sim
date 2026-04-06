from __future__ import annotations
import argparse
import os
import sys
import yaml

ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.controller import BaseController, DeltaNOnlyController, FullDNController
from core.metrics import summarize
from grid.simulator import GridSimulator
from visualizer.plots import plot_timeseries


def load_config():
    with open(os.path.join(ROOT, "config", "base.yaml"), "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_scenario(name: str, steps: int, seed: int):
    module = __import__(f"scenarios.{name}", fromlist=["Scenario"])
    return module.Scenario(steps=steps, seed=seed)


def run_mode(config, scenario, controller):
    sim = GridSimulator(config, scenario)
    results = []
    for t in range(config["sim"]["steps"]):
        control = controller.choose(sim, t)
        results.append(sim.step(t, control))
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", default="normal", choices=["normal", "high_res", "stress_test", "critical_zone"])
    args = parser.parse_args()

    config = load_config()
    scenario = load_scenario(args.scenario, config["sim"]["steps"], config["sim"]["seed"])
    modes = {
        "baseline": BaseController(),
        "deltaN_only": DeltaNOnlyController(),
        "full_dn": FullDNController(config["controller"]),
    }
    results_by_mode = {name: run_mode(config, scenario, ctrl) for name, ctrl in modes.items()}
    summary = {name: summarize(results) for name, results in results_by_mode.items()}

    print(f"Scenario: {args.scenario}\n")
    for mode, metrics in summary.items():
        print(f"== {mode} ==")
        for k, v in metrics.items():
            print(f"{k}: {v}")
        print()

    outdir = os.path.join(ROOT, "experiments", "outputs")
    os.makedirs(outdir, exist_ok=True)
    plot_timeseries(results_by_mode, outdir, args.scenario)
    print(f"Plots saved to: {outdir}")


if __name__ == "__main__":
    main()
