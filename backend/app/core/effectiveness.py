"""Temperature (and humidity) effectiveness of the regenerator, PN-EN 13141-8 Eq. (2) of the paper:

    eta = integral_supply (theta22 - theta21) dt / integral_exhaust (theta11 - theta21) dt * m22 / m11

theta21 - outdoor air entering in the supply half-cycle, theta22 - supply air leaving towards the room,
theta11 - room air entering in the exhaust half-cycle. With the heat pump running, the supply air is also
heated by the condenser, so the value is the apparent effectiveness of the whole unit; the regenerator
alone shows in the periods with the compressor off. The same expression on the humidity ratio gives the
moisture recovery.
"""
import numpy as np
import pandas as pd

from . import psychro
from .cop import cycle_ids


def per_cycle(df: pd.DataFrame, theta21: str = "t3", theta22: str = "t2", theta11: str = "t1",
              m_ratio: float = 1.0) -> pd.DataFrame:
    sup = ((df["nawiew"] == 1) & (df["wywiew"] == 0)).to_numpy()
    exh = ((df["nawiew"] == 0) & (df["wywiew"] == 1)).to_numpy()
    dt = df["dt_h"].clip(upper=10 / 3600).to_numpy()
    ids = cycle_ids(df)
    x = {c: psychro.humidity_ratio(df[c].to_numpy(), df[c.replace("t", "rh_")].to_numpy())
         for c in {theta21, theta22, theta11}}
    sd, ed = np.where(sup, dt, 0.0), np.where(exh, dt, 0.0)
    t21, t22, t11 = (df[c].to_numpy() for c in (theta21, theta22, theta11))
    f = pd.DataFrame({
        "id": ids, "n_s": sup.astype(int), "n_e": exh.astype(int), "sd": sd, "ed": ed,
        "t21": t21 * sd, "t22": t22 * sd, "t11": t11 * ed,
        "x21": x[theta21] * sd, "x22": x[theta22] * sd, "x11": x[theta11] * ed,
        "on": (df["nast_spr"].to_numpy() > 0).astype(int),
    })
    g = f[f["id"] > 0].groupby("id").sum()
    starts = pd.Series(df.index, index=ids).groupby(level=0).first()
    g = g[(g["n_s"] >= 5) & (g["n_e"] >= 5)]
    t21m = g["t21"] / g["sd"]
    x21m = g["x21"] / g["sd"]
    num_t, den_t = g["t22"] - g["t21"], g["t11"] - t21m * g["ed"]
    num_x, den_x = g["x22"] - g["x21"], g["x11"] - x21m * g["ed"]
    out = pd.DataFrame({
        "eta_t": (num_t / den_t.where(den_t.abs() > 1e-9)) * m_ratio,
        "eta_x": (num_x / den_x.where(den_x.abs() > 1e-12)) * m_ratio,
        "compressor": g["on"] > 0,
        "t_out": t21m,
        "dT": g["t11"] / g["ed"] - t21m,
    })
    out.index = pd.DatetimeIndex(starts.loc[out.index].to_numpy(), name="start")
    return out


def periods(c: pd.DataFrame, min_cycles: int = 10) -> list[dict]:
    """Runs of consecutive cycles with the compressor off: the regenerator alone."""
    if c.empty:
        return []
    off = (~c["compressor"]).to_numpy()
    edges = np.flatnonzero(np.diff(off.astype(int))) + 1
    starts, ends = np.r_[0, edges], np.r_[edges, len(off)]
    out = []
    for a, b in zip(starts, ends):
        if off[a] and b - a >= min_cycles:
            g = c.iloc[a:b]
            out.append({"start": g.index[0], "end": g.index[-1], "cycles": int(b - a),
                        "eta_t": float(g["eta_t"].median()), "eta_x": float(g["eta_x"].median()),
                        "t_out": float(g["t_out"].mean())})
    return out
