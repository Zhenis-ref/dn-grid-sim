from __future__ import annotations
import argparse
import csv
import os
import sys
from statistics import mean, median, stdev
from typing import Dict, List, Any

import yaml

ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.controller import BaseController, DeltaNOnlyController, FullDNController
from core.metrics import summarize
from grid.simulator import GridSimulator


def load_config() -> Dict[str, Any]:
    with open(os.path.join(ROOT, "config", "base.yaml"), "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_scenario(name: str, steps: int, seed: int):
    module = __import__(f"scenarios.{name}", fromlist=["Scenario"])
    return module.Scenario(steps=steps, seed=seed)


def run_mode(config: Dict[str, Any], scenario, controller) -> List[Any]:
    sim = GridSimulator(config, scenario)
    results = []
    for t in range(config["sim"]["steps"]):
        control = controller.choose(sim, t)
        results.append(sim.step(t, control))
    return results


def safe_stat_std(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    return stdev(values)


def aggregate_metrics(rows: List[Dict[str, Any]], metric_names: List[str]) -> List[Dict[str, Any]]:
    grouped: Dict[tuple, List[Dict[str, Any]]] = {}
    for row in rows:
        key = (row["scenario"], row["mode"])
        grouped.setdefault(key, []).append(row)

    aggregated = []
    for (scenario, mode), items in grouped.items():
        agg_row: Dict[str, Any] = {
            "scenario": scenario,
            "mode": mode,
            "runs": len(items),
        }

        for metric in metric_names:
            values = [float(item[metric]) for item in items]
            agg_row[f"{metric}_mean"] = mean(values)
            agg_row[f"{metric}_median"] = median(values)
            agg_row[f"{metric}_std"] = safe_stat_std(values)
            agg_row[f"{metric}_min"] = min(values)
            agg_row[f"{metric}_max"] = max(values)

        aggregated.append(agg_row)

    return aggregated


def save_csv(path: str, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--scenarios",
        nargs="+",
        default=["normal", "stress_test"],
        choices=["normal", "high_res", "stress_test", "critical_zone"],
        help="Список сценариев для batch-run",
    )
    parser.add_argument("--seed_start", type=int, default=1, help="Начальный seed")
    parser.add_argument("--seed_end", type=int, default=20, help="Конечный seed включительно")
    args = parser.parse_args()

    config = load_config()
    outdir = os.path.join(ROOT, "experiments", "outputs")
    os.makedirs(outdir, exist_ok=True)

    metric_names = [
        "sum_imbalance",
        "unserved_energy",
        "curtailment",
        "balancing_cost",
        "switches",
        "critical_episodes",
        "mean_delta_n",
        "max_delta_n",
        "mean_delta_d",
        "max_delta_d",
        "mean_dsdt",
        "max_dsdt",
        "integral_S",
        "time_above_Ncrit",
        "time_above_dsdt",
    ]

    raw_rows: List[Dict[str, Any]] = []

    seeds = list(range(args.seed_start, args.seed_end + 1))
    total_runs = len(args.scenarios) * len(seeds) * 3
    run_counter = 0

    for scenario_name in args.scenarios:
        for seed in seeds:
            scenario = load_scenario(
                scenario_name,
                config["sim"]["steps"],
                seed,
            )

            modes = {
                "baseline": BaseController(),
                "deltaN_only": DeltaNOnlyController(),
                "full_dn": FullDNController(config["controller"]),
            }

            print(f"\nScenario={scenario_name}, seed={seed}")

            for mode_name, controller in modes.items():
                run_counter += 1
                print(f"  [{run_counter}/{total_runs}] running {mode_name} ...")

                results = run_mode(config, scenario, controller)
                summary = summarize(results)

                row = {
                    "scenario": scenario_name,
                    "seed": seed,
                    "mode": mode_name,
                }
                row.update(summary)
                raw_rows.append(row)

    aggregated_rows = aggregate_metrics(raw_rows, metric_names)

    raw_csv = os.path.join(outdir, "batch_results_raw.csv")
    agg_csv = os.path.join(outdir, "batch_results_aggregated.csv")

    save_csv(raw_csv, raw_rows)
    save_csv(agg_csv, aggregated_rows)

    print("\n=== Batch run finished ===")
    print(f"Raw results saved to: {raw_csv}")
    print(f"Aggregated results saved to: {agg_csv}")

    print("\n=== Aggregated summary ===")
    for row in aggregated_rows:
        print(f"\nScenario: {row['scenario']} | Mode: {row['mode']} | Runs: {row['runs']}")
        print(f"  unserved_energy_mean: {row['unserved_energy_mean']:.6f}")
        print(f"  critical_episodes_mean: {row['critical_episodes_mean']:.6f}")
        print(f"  balancing_cost_mean: {row['balancing_cost_mean']:.6f}")
        print(f"  sum_imbalance_mean: {row['sum_imbalance_mean']:.6f}")
        print(f"  switches_mean: {row['switches_mean']:.6f}")
        print(f"  mean_delta_n_mean: {row['mean_delta_n_mean']:.6f}")
        print(f"  mean_delta_d_mean: {row['mean_delta_d_mean']:.6f}")
        print(f"  mean_dsdt_mean: {row['mean_dsdt_mean']:.6f}")
        print(f"  integral_S_mean: {row['integral_S_mean']:.6f}")


if __name__ == "__main__":
    main()