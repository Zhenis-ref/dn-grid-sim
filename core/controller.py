from __future__ import annotations
from typing import Dict
import numpy as np


class BaseController:
    name = "baseline"

    def choose(self, sim, t: int) -> Dict[str, float]:
        prof = sim.scenario.at(t)
        load = sum(prof["loads"].values())
        res = prof["solar"] + prof["wind"]

        target_net = max(0.0, load - res)
        flex_target = min(sim.flex.p_max, max(0.0, target_net - sim.base.setpoint))
        base_target = sim.base.setpoint

        residual = load - (base_target + flex_target + res)
        battery = sim.bess.feasible_dispatch(residual, sim.dt)

        solar_dispatch = prof["solar"]
        wind_dispatch = prof["wind"]

        surplus_after = (base_target + flex_target + res + max(0.0, battery)) - (
            load + max(0.0, -battery)
        )
        if surplus_after > 0:
            solar_dispatch = max(0.0, solar_dispatch - surplus_after)

        return {
            "base_setpoint": float(base_target),
            "flex_setpoint": float(flex_target),
            "battery_dispatch": float(battery),
            "solar_dispatch": float(solar_dispatch),
            "wind_dispatch": float(wind_dispatch),
        }


class DeltaNOnlyController:
    name = "deltaN_only"

    def choose(self, sim, t: int) -> Dict[str, float]:
        prof = sim.scenario.at(t)
        load = sum(prof["loads"].values())

        base_options = np.linspace(
            max(sim.base.p_min, sim.base.setpoint - sim.base.ramp_rate),
            min(sim.base.p_max, sim.base.setpoint + sim.base.ramp_rate),
            5,
        )
        flex_options = np.linspace(
            max(sim.flex.p_min, sim.flex.setpoint - sim.flex.ramp_rate),
            min(sim.flex.p_max, sim.flex.setpoint + sim.flex.ramp_rate),
            7,
        )
        bat_options = np.linspace(-sim.bess.p_max_charge, sim.bess.p_max_discharge, 9)

        best = None
        for b in base_options:
            for f in flex_options:
                for u in bat_options:
                    batt = sim.bess.feasible_dispatch(float(u), sim.dt)
                    supply = b + f + prof["solar"] + prof["wind"] + max(0.0, batt)
                    demand = load + max(0.0, -batt)
                    score = abs(supply - demand)

                    if best is None or score < best[0]:
                        best = (score, b, f, batt)

        _, b, f, batt = best
        return {
            "base_setpoint": float(b),
            "flex_setpoint": float(f),
            "battery_dispatch": float(batt),
            "solar_dispatch": float(prof["solar"]),
            "wind_dispatch": float(prof["wind"]),
        }


class FullDNController:
    name = "full_dn"

    def __init__(self, weights: Dict[str, float]):
        self.weights = weights

    def choose(self, sim, t: int) -> Dict[str, float]:
        prof = sim.scenario.at(t)

        base_options = np.linspace(
            max(sim.base.p_min, sim.base.setpoint - sim.base.ramp_rate),
            min(sim.base.p_max, sim.base.setpoint + sim.base.ramp_rate),
            5,
        )
        flex_options = np.linspace(
            max(sim.flex.p_min, sim.flex.setpoint - sim.flex.ramp_rate),
            min(sim.flex.p_max, sim.flex.setpoint + sim.flex.ramp_rate),
            7,
        )
        bat_options = np.linspace(-sim.bess.p_max_charge, sim.bess.p_max_discharge, 9)

        # Curtailment допускаем только как вторичную меру.
        # При стрессе лучше сначала пытаться покрывать нагрузку, а не "успокаивать" режим.
        solar_fracs = [1.0, 0.9, 0.8] if prof["solar"] > 5 else [1.0]
        wind_fracs = [1.0, 0.9, 0.8] if prof["wind"] > 5 else [1.0]

        saved = sim.clone_state()
        best = None

        for b in base_options:
            for f in flex_options:
                for u in bat_options:
                    batt = sim.bess.feasible_dispatch(float(u), sim.dt)

                    for sf in solar_fracs:
                        for wf in wind_fracs:
                            control = {
                                "base_setpoint": float(b),
                                "flex_setpoint": float(f),
                                "battery_dispatch": float(batt),
                                "solar_dispatch": float(prof["solar"] * sf),
                                "wind_dispatch": float(prof["wind"] * wf),
                            }

                            sim.restore_state(saved)
                            res = sim.step(t, control)

                            # Главный инженерный приоритет:
                            # нельзя жертвовать покрытием нагрузки ради "красивых" DN-метрик.
                            deficit_penalty = 25.0 * res.unserved
                            imbalance_penalty = 6.0 * abs(res.imbalance)

                            # Критические режимы должны бить сильно.
                            critical_penalty = 80.0 if res.critical else 0.0

                            # Переключения наказываем умеренно, чтобы не было нервного управления.
                            switch_penalty = 1.8 * res.switches

                            # Curtailment — допустим, но не бесплатно.
                            curtailment_penalty = 0.8 * res.curtailment

                            # Обычная стоимость управления.
                            cost_penalty = res.cost

                            # DN-часть оставляем, но делаем её вторичным уровнем после надёжности.
                            dn_penalty = (
                                self.weights["wN"] * res.delta_n
                                + self.weights["wD"] * res.delta_d
                                + self.weights["wS"] * res.dsdt
                            )

                            J = (
                                1000.0 * deficit_penalty
                                + 120.0 * imbalance_penalty
                                + critical_penalty
                                + switch_penalty
                                + curtailment_penalty
                                + self.weights["wC"] * cost_penalty
                                + dn_penalty
                            )

                            if best is None or J < best[0]:
                                best = (J, control)

        sim.restore_state(saved)
        return best[1]