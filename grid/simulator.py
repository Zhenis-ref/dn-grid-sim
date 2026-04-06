from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List
import copy
import numpy as np

from core.dn_model import DNParams, dSdt, delta_n, integrate_s
from grid.assets import Generator, Renewable, Battery
from grid.network import SimpleNetwork


@dataclass
class StepResult:
    t: int
    delta_n: float
    delta_d: float
    dsdt: float
    S: float
    imbalance: float
    unserved: float
    curtailment: float
    cost: float
    switches: float
    critical: int
    node_imbalance: float


class GridSimulator:
    def __init__(self, config: Dict, scenario):
        self.config = config
        self.scenario = scenario
        self.dt = config["sim"]["dt"]
        self.steps = config["sim"]["steps"]
        self.params = DNParams(**config["model"])
        self.net = SimpleNetwork(config["system"]["node_flow_limit"])
        self.reset()

    def reset(self) -> None:
        eta = self.config["system"]["battery_eta"]
        soc_init = self.config["system"]["battery_soc_init"]
        self.base = Generator("base", "N1", 25.0, 85.0, 4.0, 1.0, 55.0, "base")
        self.flex = Generator("flex", "N2", 0.0, 55.0, 12.0, 2.2, 18.0, "flex")
        self.solar = Renewable("solar", "N3", 0.0, 0.0, "solar")
        self.wind = Renewable("wind", "N2", 0.0, 0.0, "wind")
        self.bess = Battery("bess", "N3", 20.0, 20.0, soc_init, 0.1, 0.95, eta, 80.0)
        self.S = 0.0
        self.prev_total_load = None
        self.prev_res = None
        self.prev_controls = np.array([self.base.setpoint, self.flex.setpoint, self.bess.dispatch], dtype=float)

    def clone_state(self):
        return copy.deepcopy((self.base, self.flex, self.solar, self.wind, self.bess, self.S, self.prev_total_load, self.prev_res, self.prev_controls))

    def restore_state(self, state):
        self.base, self.flex, self.solar, self.wind, self.bess, self.S, self.prev_total_load, self.prev_res, self.prev_controls = copy.deepcopy(state)

    def step(self, t: int, control: Dict[str, float]) -> StepResult:
        prof = self.scenario.at(t)
        self.solar.available = prof["solar"]
        self.wind.available = prof["wind"]
        self.solar.dispatch = min(control.get("solar_dispatch", self.solar.available), self.solar.available)
        self.wind.dispatch = min(control.get("wind_dispatch", self.wind.available), self.wind.available)

        new_base = self.base.clip_target(control.get("base_setpoint", self.base.setpoint))
        new_flex = self.flex.clip_target(control.get("flex_setpoint", self.flex.setpoint))
        self.base.setpoint = new_base
        self.flex.setpoint = new_flex

        b_req = control.get("battery_dispatch", 0.0)
        b_actual = self.bess.feasible_dispatch(b_req, self.dt)
        self.bess.apply(b_actual, self.dt)

        loads = prof["loads"]
        injections = {
            "N1": self.base.setpoint,
            "N2": self.flex.setpoint + self.wind.dispatch,
            "N3": self.solar.dispatch + max(0.0, self.bess.dispatch),
        }
        if self.bess.dispatch < 0:
            loads = dict(loads)
            loads["N3"] += abs(self.bess.dispatch)

        balances = self.net.node_balances(injections, loads)
        transfer_penalty, clipped = self.net.transfer_penalty(balances)
        total_gen = sum(injections.values())
        total_load = sum(loads.values())
        imbalance_raw = abs(total_gen - total_load)
        unserved = max(0.0, total_load - total_gen) + transfer_penalty
        curtailment = max(0.0, self.solar.available - self.solar.dispatch) + max(0.0, self.wind.available - self.wind.dispatch)
        node_imbalance = float(np.var(np.array(list(clipped.values())) / self.config["system"]["pnorm"]))

        prev_load = total_load if self.prev_total_load is None else self.prev_total_load
        prev_res = (self.solar.dispatch + self.wind.dispatch) if self.prev_res is None else self.prev_res
        load_ramp = abs(total_load - prev_load) / self.config["system"]["rnorm"]
        res_ramp = abs((self.solar.dispatch + self.wind.dispatch) - prev_res) / self.config["system"]["rnorm"]
        dn = delta_n(
            {
                "power_imbalance": imbalance_raw / self.config["system"]["pnorm"],
                "load_ramp": load_ramp,
                "res_ramp": res_ramp,
                "node_imbalance": node_imbalance,
            },
            {"w1": 0.55, "w2": 0.20, "w3": 0.20, "w4": 0.05},
        )

        util = np.array([
            self.base.setpoint / self.base.p_max,
            0.0 if self.flex.p_max == 0 else self.flex.setpoint / max(self.flex.p_max, 1e-9),
            self.solar.dispatch / max(self.solar.available, 1e-9) if self.solar.available > 0 else 0.0,
            self.wind.dispatch / max(self.wind.available, 1e-9) if self.wind.available > 0 else 0.0,
            abs(self.bess.dispatch) / max(self.bess.p_max_discharge, self.bess.p_max_charge),
        ])
        controls = np.array([self.base.setpoint, self.flex.setpoint, self.bess.dispatch], dtype=float)
        d_mix = float(np.var(util))
        d_ctrl = float(np.var((controls - self.prev_controls) / np.array([self.base.ramp_rate, self.flex.ramp_rate, self.bess.p_max_discharge])))
        d_node = node_imbalance
        dd = 0.45 * d_mix + 0.30 * d_ctrl + 0.25 * d_node

        ds = dSdt(dn, dd, self.params)
        self.S = integrate_s(self.S, ds, self.dt)

        switches = float(np.sum(np.abs(controls - self.prev_controls) > np.array([1.0, 1.0, 1.0])))
        cost = (
            self.base.cost * self.base.setpoint
            + self.flex.cost * self.flex.setpoint
            + 0.35 * abs(self.bess.dispatch)
            + 2.5 * curtailment
            + 12.0 * unserved
        ) / 100.0
        critical = int(dn > self.params.Ncrit or ds > 8.0 or unserved > 0.0)

        self.prev_total_load = total_load
        self.prev_res = self.solar.dispatch + self.wind.dispatch
        self.prev_controls = controls

        return StepResult(t, dn, dd, ds, self.S, imbalance_raw, unserved, curtailment, cost, switches, critical, node_imbalance)
