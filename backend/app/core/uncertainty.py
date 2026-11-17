"""Measurement uncertainty of Q, W and COP over a window (GUM, JCGM 100:2008, and Monte Carlo, JCGM 101:2008).

The limit errors of the instruments (Table 1 of the paper) are read as rectangular distributions,
u = a / sqrt(3). A calibration error of a sensor does not average out over a window - it is the same
offset in every sample - so each sensor enters as one bias, with its sensitivity summed over the samples.

    Q = m * sum_supply (i(t2, phi2) - i(t3, phi3)) * dt
    W = sum_cycle (P_comp + P_aux) * dt
    COP = Q / W,    u_rel(COP)^2 = u_rel(Q)^2 + u_rel(W)^2
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import psychro
from .cop import CopSettings, _masks, dt_hours

SQ3 = np.sqrt(3.0)


@dataclass(frozen=True)
class Instruments:
    t_limit: float = 0.425          # K, NTC class B
    rh_limit: float = 0.03          # SHT20, 20-80 % RH
    rh_limit_outside: float = 0.045
    flow_limit_rel: float = 0.05    # IRIS 250
    p_limit_w: float = 3.0          # Lumel N27P, 0.2 % of range
    aux_limit_w: float = 0.0        # the constant fan/automation power, taken as known


def _rh_limit(phi: np.ndarray, ins: Instruments) -> np.ndarray:
    return np.where((phi >= 0.2) & (phi <= 0.8), ins.rh_limit, ins.rh_limit_outside)


def _di_dt(t, phi, h=0.01):
    return (psychro.enthalpy(t + h, phi) - psychro.enthalpy(t - h, phi)) / (2 * h)


def _di_dphi(t, phi, h=1e-3):
    return (psychro.enthalpy(t, phi + h) - psychro.enthalpy(t, phi - h)) / (2 * h)


@dataclass
class Budget:
    q_kwh: float
    w_kwh: float
    w_comp_kwh: float
    cop: float
    cop_comp: float
    rows: list[dict]                 # one per input quantity
    u_rel: float                     # combined standard uncertainty of COP (with the constant power), relative
    u_rel_comp: float                # same for the compressor-only COP
    u_rel_q: float


def gum(w: pd.DataFrame, s: CopSettings = CopSettings(), ins: Instruments = Instruments()) -> Budget:
    heat, power = _masks(w)
    dt = dt_hours(w, s).where(w.index > w.index[0], 0.0).to_numpy()
    h, pw = heat.to_numpy(), power.to_numpy()
    t2, p2 = w["t2"].to_numpy(), w["rh_2"].to_numpy()
    t3, p3 = w["t3"].to_numpy(), w["rh_3"].to_numpy()
    di = w["delta_i"].to_numpy()
    p_kw = w["Moc_Czynna"].to_numpy() / 1000

    q = float(s.flow * np.sum(np.where(h, di * dt, 0)))
    t_power = float(np.sum(np.where(pw, dt, 0)))                       # h of rows with power counted
    w_comp = float(np.sum(np.where(pw, p_kw * dt, 0)))
    w_tot = w_comp + s.aux_kw * t_power
    if q <= 0 or w_tot <= 0:
        raise ValueError("no heat or no electrical energy in this window")

    def sens(values):  # dQ/d(bias) [kWh per unit of the input]
        return float(s.flow * np.sum(np.where(h, values * dt, 0)))

    lim2 = _rh_limit(np.nan_to_num(p2), ins)
    lim3 = _rh_limit(np.nan_to_num(p3), ins)
    q_inputs = [
        ("air flow", "rectangular ±%g %%" % (ins.flow_limit_rel * 100), ins.flow_limit_rel / SQ3, q, "kWh per unit", "Q"),
        ("T2", f"rectangular ±{ins.t_limit:g} K", ins.t_limit / SQ3, sens(_di_dt(t2, p2)), "kWh/K", "Q"),
        ("RH2", "rectangular ±%g %% RH" % (float(np.median(lim2)) * 100), float(np.median(lim2)) / SQ3,
         sens(_di_dphi(t2, p2)), "kWh per unit φ", "Q"),
        ("T3", f"rectangular ±{ins.t_limit:g} K", ins.t_limit / SQ3, -sens(_di_dt(t3, p3)), "kWh/K", "Q"),
        ("RH3", "rectangular ±%g %% RH" % (float(np.median(lim3)) * 100), float(np.median(lim3)) / SQ3,
         -sens(_di_dphi(t3, p3)), "kWh per unit φ", "Q"),
    ]
    rows = []
    for name, dist, u, c, unit, target in q_inputs:
        rows.append({"input": name, "distribution": dist, "u": u, "sensitivity": c, "unit": unit,
                     "rel_cop": abs(c) * u / q, "rel_cop_comp": abs(c) * u / q})
    u_p = ins.p_limit_w / 1000 / SQ3
    rows.append({"input": "compressor power", "distribution": f"rectangular ±{ins.p_limit_w:g} W", "u": u_p * 1000,
                 "sensitivity": -t_power, "unit": "kWh/kW", "rel_cop": t_power * u_p / w_tot,
                 "rel_cop_comp": t_power * u_p / w_comp if w_comp > 0 else 0.0})
    if ins.aux_limit_w > 0:
        u_a = ins.aux_limit_w / 1000 / SQ3
        rows.append({"input": "constant power", "distribution": f"rectangular ±{ins.aux_limit_w:g} W",
                     "u": u_a * 1000, "sensitivity": -t_power, "unit": "kWh/kW",
                     "rel_cop": t_power * u_a / w_tot, "rel_cop_comp": 0.0})

    u_rel = float(np.sqrt(sum(r["rel_cop"] ** 2 for r in rows)))
    u_rel_comp = float(np.sqrt(sum(r["rel_cop_comp"] ** 2 for r in rows)))
    u_rel_q = float(np.sqrt(sum(r["rel_cop"] ** 2 for r in rows if r["input"] in ("air flow", "T2", "RH2", "T3", "RH3"))))
    for r in rows:
        r["share"] = r["rel_cop"] ** 2 / u_rel**2 if u_rel > 0 else 0.0
    return Budget(q, w_tot, w_comp, q / w_tot, q / w_comp if w_comp > 0 else float("nan"), rows, u_rel, u_rel_comp,
                  u_rel_q)


@dataclass
class MonteCarlo:
    n: int
    mean: float
    std: float
    low: float                       # 2.5 % quantile
    high: float                      # 97.5 % quantile
    edges: list[float]
    counts: list[int]


def monte_carlo(w: pd.DataFrame, s: CopSettings = CopSettings(), ins: Instruments = Instruments(),
                n: int = 2000, seed: int = 1) -> MonteCarlo:
    """COP with the constant power, recomputed for n draws of the sensor biases."""
    rng = np.random.default_rng(seed)
    heat, power = _masks(w)
    dt = dt_hours(w, s).where(w.index > w.index[0], 0.0).to_numpy()
    hrows = heat.to_numpy()
    t2, p2 = w["t2"].to_numpy()[hrows], w["rh_2"].to_numpy()[hrows]
    t3, p3 = w["t3"].to_numpy()[hrows], w["rh_3"].to_numpy()[hrows]
    dth = dt[hrows]
    pw = power.to_numpy()
    p_kw = w["Moc_Czynna"].to_numpy()[pw] / 1000
    dtp = dt[pw]

    def u(a, size):
        return rng.uniform(-a, a, size)

    lim2 = float(np.median(_rh_limit(p2, ins)))
    lim3 = float(np.median(_rh_limit(p3, ins)))
    d_flow = u(ins.flow_limit_rel, n)
    d_t2, d_t3 = u(ins.t_limit, n), u(ins.t_limit, n)
    d_p2, d_p3 = u(lim2, n), u(lim3, n)
    d_p = u(ins.p_limit_w / 1000, n)
    d_aux = u(ins.aux_limit_w / 1000, n) if ins.aux_limit_w > 0 else np.zeros(n)

    i2 = psychro.enthalpy(t2[None, :] + d_t2[:, None], np.clip(p2[None, :] + d_p2[:, None], 0.001, 1.0))
    i3 = psychro.enthalpy(t3[None, :] + d_t3[:, None], np.clip(p3[None, :] + d_p3[:, None], 0.001, 1.0))
    q = s.flow * (1 + d_flow) * np.sum((i2 - i3) * dth[None, :], axis=1)
    w_tot = np.sum((p_kw[None, :] + d_p[:, None] + s.aux_kw + d_aux[:, None]) * dtp[None, :], axis=1)
    c = q / w_tot
    counts, edges = np.histogram(c, bins=30)
    return MonteCarlo(n, float(c.mean()), float(c.std(ddof=1)), float(np.quantile(c, 0.025)),
                      float(np.quantile(c, 0.975)), [float(e) for e in edges], [int(k) for k in counts])
