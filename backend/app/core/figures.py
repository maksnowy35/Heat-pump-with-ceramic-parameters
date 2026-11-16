"""Figures in the style of the thesis, for a window, a cycle, the COP blocks and the whole record.

Every plotting script wrote its SVG files into a new python_test/runN folder on the desktop. This
module draws the same figures (with the labels in Polish for the thesis or in English for a paper)
and the API hands them out as one ZIP together with the data behind them.
"""
import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

CHANNEL = ["#1a78bd", "#c27c0e", "#4f9046", "#a8365c", "#7c5cb0"]
BLUE, GREEN, RED, ORANGE, GREY = "#1a78bd", "#3f8a3a", "#b4452f", "#d0761c", "#5b6b76"

LABELS = {
    "pl": {
        "temperatures": "Temperatury", "humidity": "Wilgotność", "enthalpy": "Entalpia", "pressures": "Ciśnienia",
        "T": "Temperatura [°C]", "RH": "Wilgotność względna [-]", "i": "Entalpia [kJ/kg]", "p": "Ciśnienie [bar]",
        "t_min": "Czas [min]", "t_s": "Czas [s]", "t_h": "Czas pracy [h]",
        "suction": "Ciśnienie ssania", "discharge": "Ciśnienie tłoczenia",
        "cop": "COP", "power": "Moc sprężarki [W]",
        "cop_comp": "bez mocy 0.45 kW", "cop_total": "COP całkowite",
        "solid": "Linia ciągła – warunki normalne",
        "dotted": "Linia kropkowana – nast_spr < 0.20 lub COP poza (1.5 – 12)",
        "cop_cmp": "Porównanie COP", "window": "Okno", "to": "do",
        "running": "COP narastająco", "cop_record": "COP skumulowany", "t3": "Temperatura T3 [°C]",
        "off": "sprężarka wyłączona", "gap": "brak danych", "supply": "nawiew",
        "heat": "Moc grzewcza", "el": "Moc elektryczna urządzenia", "w": "[W]",
    },
    "en": {
        "temperatures": "Temperatures", "humidity": "Relative humidity", "enthalpy": "Enthalpy", "pressures": "Pressures",
        "T": "Temperature [°C]", "RH": "Relative humidity [-]", "i": "Enthalpy [kJ/kg]", "p": "Pressure [bar(g)]",
        "t_min": "Time [min]", "t_s": "Time [s]", "t_h": "Operating time [h]",
        "suction": "Suction pressure", "discharge": "Discharge pressure",
        "cop": "COP", "power": "Compressor power [W]",
        "cop_comp": "compressor alone", "cop_total": "with fan and automation",
        "solid": "solid – trusted block",
        "dotted": "dotted – setpoint < 0.20 or COP outside 1.5–12",
        "cop_cmp": "COP in 2-minute blocks", "window": "Window", "to": "to",
        "running": "Running COP", "cop_record": "Running COP over the record", "t3": "Outdoor temperature T3 [°C]",
        "off": "compressor off", "gap": "no data", "supply": "supply",
        "heat": "Heating capacity", "el": "Electrical power, unit", "w": "[W]",
    },
}


def _style(ax):
    ax.grid(True, color="#d5dbd8", linewidth=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=8)


def _save(fig, fmt: str) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, dpi=200 if fmt == "png" else None, bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


def _stamp(ts: pd.Timestamp) -> str:
    return ts.strftime("%d.%m.%Y %H:%M:%S")


def _channels(ax, x, w: pd.DataFrame, prefix: str, label: str, lab: dict, ylabel: str):
    for k in range(1, 6):
        col = f"{prefix}{k}"
        if col in w and w[col].notna().any():
            ax.plot(x, w[col], color=CHANNEL[k - 1], linewidth=1.1, label=label.format(k))
    ax.set_ylabel(ylabel, fontsize=9)
    ax.legend(fontsize=7, loc="best")


def cycle_panel(w: pd.DataFrame, lang: str = "pl", fmt: str = "svg") -> bytes:
    """2 x 2 figure of one cycle: temperatures, humidity, enthalpy, pressures (120sPRZEDZIALY_new.py)."""
    lab = LABELS[lang]
    x = (w.index - w.index[0]).total_seconds()
    fig, axs = plt.subplots(2, 2, figsize=(11.7, 8.3), sharex=True)
    fig.suptitle(f"{lab['window']}: {_stamp(w.index[0])} {lab['to']} {_stamp(w.index[-1])}", fontsize=12)
    _channels(axs[0, 0], x, w, "t", "T{}", lab, lab["T"])
    _channels(axs[0, 1], x, w.rename(columns={f"rh_{k}": f"rh{k}" for k in range(1, 6)}), "rh", "RH{}", lab, lab["RH"])
    _channels(axs[1, 0], x, w.rename(columns={f"i_{k}": f"i{k}" for k in range(1, 6)}), "i", "I{}", lab, lab["i"])
    ax = axs[1, 1]
    ax.plot(x, w["p_ssania"], "o-", color=BLUE, markersize=2.5, linewidth=0.8, label=lab["suction"])
    ax.plot(x, w["p_tloczenia"], "o-", color=ORANGE, markersize=2.5, linewidth=0.8, label=lab["discharge"])
    ax.set_ylabel(lab["p"], fontsize=9)
    ax.legend(fontsize=7)
    for a, title in zip(axs.flat, ("temperatures", "humidity", "enthalpy", "pressures")):
        a.set_title(lab[title], fontsize=10)
        _style(a)
        a.set_xticks(np.arange(0, 121, 10))
        sup = (w["nawiew"] == 1).to_numpy()
        if sup.any():
            a.axvspan(x[sup][0], x[sup][-1], color="#c8a24a", alpha=0.10, linewidth=0)
    for a in axs[1, :]:
        a.set_xlabel(lab["t_s"], fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    return _save(fig, fmt)


def window_figures(w: pd.DataFrame, lang: str = "pl", fmt: str = "svg") -> dict[str, bytes]:
    """One figure per quantity over a window (wszystkie_wykr_2.py, wszystkieBezCOP2.py) + running COP."""
    lab = LABELS[lang]
    x = (w.index - w.index[0]).total_seconds() / 60
    span = f"{_stamp(w.index[0])} – {_stamp(w.index[-1])}"
    out = {}
    specs = [
        ("temperatures", "t", "T{}", lab["T"], w),
        ("humidity", "rh", "RH{}", lab["RH"], w.rename(columns={f"rh_{k}": f"rh{k}" for k in range(1, 6)})),
        ("enthalpy", "i", "I{}", lab["i"], w.rename(columns={f"i_{k}": f"i{k}" for k in range(1, 6)})),
    ]
    step = 3 if x[-1] <= 40 else 10
    for name, prefix, label, ylabel, frame in specs:
        fig, ax = plt.subplots(figsize=(12, 6))
        _channels(ax, x, frame, prefix, label, lab, ylabel)
        ax.set_title(f"{lab[name]} – {span}", fontsize=11)
        ax.set_xlabel(lab["t_min"], fontsize=9)
        ax.set_xticks(np.arange(0, x[-1] + 0.01, step))
        _style(ax)
        out[name] = _save(fig, fmt)

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(x, w["p_ssania"], "o-", color=BLUE, markersize=2, linewidth=0.7, label=lab["suction"])
    ax.plot(x, w["p_tloczenia"], "o-", color=ORANGE, markersize=2, linewidth=0.7, label=lab["discharge"])
    ax.set_title(f"{lab['pressures']} – {span}", fontsize=11)
    ax.set_xlabel(lab["t_min"], fontsize=9)
    ax.set_ylabel(lab["p"], fontsize=9)
    ax.set_xticks(np.arange(0, x[-1] + 0.01, step))
    ax.legend(fontsize=8)
    _style(ax)
    out["pressures"] = _save(fig, fmt)

    if "cop_running" in w:
        fig, ax = plt.subplots(figsize=(12, 6))
        ax.plot(x, w["cop_running"], color=BLUE, label=lab["cop_comp"])
        ax.plot(x, w["cop_total_running"], color=GREEN, label=lab["cop_total"])
        ax.set_ylabel(lab["cop"], fontsize=9)
        ax.set_xlabel(lab["t_min"], fontsize=9)
        ax.set_ylim(bottom=0)
        ax2 = ax.twinx()
        ax2.plot(x, w["Moc_Czynna"], color=RED, linewidth=0.8, alpha=0.8, label=lab["power"])
        ax2.set_ylabel(lab["power"], fontsize=9, color=RED)
        ax2.set_ylim(bottom=0)
        ax.set_title(f"{lab['running']} – {span}", fontsize=11)
        ax.legend(loc="upper left", fontsize=8)
        _style(ax)
        out["cop_running"] = _save(fig, fmt)
    return out


def blocks_figure(b: pd.DataFrame, title_span: str, minutes: float, lang: str = "pl", fmt: str = "svg") -> bytes:
    """COP per block, both variants, compressor power on the second axis (cop_blok30min_nowszy.py)."""
    lab = LABELS[lang]
    fig, ax = plt.subplots(figsize=(12, 6))
    width = 2.0
    for col, plot_col, ok_col, color, label in (
        ("cop", "cop_plot", "valid", BLUE, lab["cop_comp"]),
        ("cop_total", "cop_total_plot", "valid_total", GREEN, lab["cop_total"]),
    ):
        for _, r in b.iterrows():
            if pd.isna(r[plot_col]):
                continue
            ax.hlines(r[plot_col], r["minutes"], r["minutes"] + width, colors=color,
                      linestyles="-" if r[ok_col] else ":", linewidth=3)
    ax.set_xlim(0, minutes)
    ax.set_ylim(0, 14)
    ax.set_xlabel(lab["t_min"], fontsize=9)
    ax.set_ylabel(lab["cop"], fontsize=9)
    ax2 = ax.twinx()
    for _, r in b.iterrows():
        if pd.notna(r["P"]):
            ax2.hlines(r["P"], r["minutes"], r["minutes"] + width, colors=RED, linewidth=2)
    ax2.set_ylim(0, 5000)
    ax2.set_ylabel(lab["power"], fontsize=9, color=RED)
    ax2.tick_params(labelsize=8)
    handles = [Line2D([], [], color=BLUE, linewidth=3, label=lab["cop_comp"]),
               Line2D([], [], color=GREEN, linewidth=3, label=lab["cop_total"]),
               Line2D([], [], color=RED, linewidth=2, label=lab["power"])]
    handles += [Line2D([], [], color="black", linestyle="-", linewidth=3, label=lab["solid"]),
                Line2D([], [], color="black", linestyle=":", linewidth=3, label=lab["dotted"])]
    ax.legend(handles=handles, loc="upper left", fontsize=8)
    ax.set_title(f"{lab['cop_cmp']}\n{title_span}", fontsize=11)
    _style(ax)
    return _save(fig, fmt)


def record_figures(c: pd.DataFrame, off: list, gaps: list, lang: str = "pl", fmt: str = "svg",
                   max_points: int = 4000) -> dict[str, bytes]:
    """Whole-record figures (nowy_skumulowane4.py, skumulowany_5najnowszy.py)."""
    lab = LABELS[lang]
    if len(c) > max_points:
        step = max(1, int(np.ceil((c.index[-1] - c.index[0]).total_seconds() / max_points)))
        c = c.resample(f"{step}s").mean()
    origin = c.index[0]
    h = (c.index - origin).total_seconds() / 3600

    def bands(ax):
        for a, b_ in off:
            ax.axvspan((a - origin).total_seconds() / 3600, (b_ - origin).total_seconds() / 3600,
                       color=GREY, alpha=0.12, linewidth=0)
        for a, b_ in gaps:
            ax.axvspan((a - origin).total_seconds() / 3600, (b_ - origin).total_seconds() / 3600,
                       color=RED, alpha=0.10, linewidth=0)

    out = {}
    fig, ax = plt.subplots(figsize=(15, 6))
    ax.plot(h, c["cop_smooth"], color=BLUE, label=lab["cop_comp"])
    ax.plot(h, c["cop_total_smooth"], color=GREEN, label=lab["cop_total"])
    bands(ax)
    ax.set_xlabel(lab["t_h"], fontsize=9)
    ax.set_ylabel(lab["cop"], fontsize=9)
    ax.set_xlim(0, h[-1])
    ax.set_ylim(bottom=0)
    ax.set_title(lab["cop_record"], fontsize=11)
    ax.legend(fontsize=8)
    _style(ax)
    out["cop_record"] = _save(fig, fmt)

    fig, ax = plt.subplots(figsize=(15, 6))
    ax.plot(h, c["t3"], color=BLUE)
    bands(ax)
    ax.set_xlabel(lab["t_h"], fontsize=9)
    ax.set_ylabel(lab["t3"], fontsize=9)
    ax.set_xlim(0, h[-1])
    _style(ax)
    out["t3"] = _save(fig, fmt)

    fig, ax = plt.subplots(figsize=(15, 6))
    ax.plot(h, c["p_ssania"], color=BLUE, label=lab["suction"])
    ax.plot(h, c["p_tloczenia"], color=ORANGE, label=lab["discharge"])
    bands(ax)
    ax.set_xlabel(lab["t_h"], fontsize=9)
    ax.set_ylabel(lab["p"], fontsize=9)
    ax.set_xlim(0, h[-1])
    ax.legend(fontsize=8)
    _style(ax)
    out["pressures"] = _save(fig, fmt)
    return out
