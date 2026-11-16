"""Downloads: thesis-style figures with their data as a ZIP, and the COP results as an Excel workbook."""
import io
import zipfile
from datetime import datetime

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import cop, dataset, figures, window

KINDS = ("window", "blocks", "cycle", "record")


def _csv(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(float_format="%.5g").encode("utf-8")


def _meta(name: str, s: cop.CopSettings, start, minutes, version: str) -> str:
    return "\n".join([
        f"record:      {name}",
        f"window:      {pd.Timestamp(start):%d.%m.%Y %H:%M:%S}, {minutes:g} min",
        f"calculation: {s.mode} (flow {s.flow:g}, constant power {s.aux_kw:g} kW)",
        f"trusted:     setpoint >= {s.min_setpoint:g}, COP {s.cop_min:g}-{s.cop_max:g}",
        f"generated:   {datetime.now():%d.%m.%Y %H:%M:%S}, HeatFlip {version}",
        "",
    ])


def figures_zip(df: pd.DataFrame, name: str, start, minutes: float, kinds: list[str], fmt: str, lang: str,
                s: cop.CopSettings, version: str) -> bytes:
    start = pd.Timestamp(start)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("parameters.txt", _meta(name, s, start, minutes, version))
        if "window" in kinds or "blocks" in kinds:
            w = window.series(df, start, minutes, s)
            if not w.empty:
                if "window" in kinds:
                    for key, data in figures.window_figures(w, lang, fmt).items():
                        z.writestr(f"window/{key}.{fmt}", data)
                    cols = [c for c in w.columns if c not in ("seconds",)]
                    z.writestr("window/data.csv", _csv(w[cols]))
                if "blocks" in kinds:
                    b = cop.blocks(w, s)
                    span = f"{w.index[0]:%d.%m.%Y %H:%M:%S} – {w.index[-1]:%d.%m.%Y %H:%M:%S}"
                    z.writestr(f"blocks/cop_blocks.{fmt}", figures.blocks_figure(b, span, minutes, lang, fmt))
                    z.writestr("blocks/blocks.csv", _csv(b))
        if "cycle" in kinds:
            cs = window.cycle_start(df, start)
            if cs is not None:
                c = window.series(df, cs, 2, s)
                z.writestr(f"cycle/cycle_{cs:%Y%m%d_%H%M%S}.{fmt}", figures.cycle_panel(c, lang, fmt))
                z.writestr("cycle/data.csv", _csv(c))
        if "record" in kinds:
            c = cop.cumulative(df, s)
            summ = dataset.summarize(df)
            gaps = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b, _ in summ.gaps]
            for key, data in figures.record_figures(c, cop.off_segments(df), gaps, lang, fmt).items():
                z.writestr(f"record/{key}.{fmt}", data)
            z.writestr("record/hourly.csv", _csv(c.resample("1h").mean()))
    return buf.getvalue()


HEADER = PatternFill("solid", fgColor="1D2A33")
UNTRUSTED = PatternFill("solid", fgColor="EEF1EF")


def _header(ws, row: int, names: list[str]):
    for j, n in enumerate(names, start=1):
        c = ws.cell(row=row, column=j, value=n)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HEADER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def workbook(df: pd.DataFrame, name: str, start, minutes: float, s: cop.CopSettings, version: str) -> bytes:
    """Summary, block table with a chart, and the window time series."""
    start = pd.Timestamp(start)
    w = window.series(df, start, minutes, s)
    b = cop.blocks(w, s) if not w.empty else pd.DataFrame()
    summary = cop.block_summary(b) if len(b) else {}
    wb = Workbook()

    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = "COP of a measurement window"
    ws["A1"].font = Font(bold=True, size=14)
    rows = [
        ("Record", name),
        ("Window start", start.to_pydatetime()),
        ("Length [min]", minutes),
        ("Calculation", s.mode),
        ("Flow in Q = flow·Δi", s.flow),
        ("Constant power [kW]", s.aux_kw),
        ("Trusted blocks", f"setpoint ≥ {s.min_setpoint:g}, COP {s.cop_min:g}–{s.cop_max:g}"),
        ("", ""),
        ("COP, fan and automation included", summary.get("cop_total")),
        ("COP, compressor alone", summary.get("cop")),
        ("COP from the energy sums", summary.get("cop_total_energy")),
        ("Trusted blocks / all", f"{summary.get('valid', 0)} / {summary.get('blocks', 0)}"),
        ("Compressor power [W]", summary.get("p_comp")),
        ("Outdoor temperature T3 [°C]", summary.get("t_out")),
        ("", ""),
        ("Generated", f"{datetime.now():%d.%m.%Y %H:%M}, HeatFlip {version}"),
    ]
    for i, (k, v) in enumerate(rows, start=3):
        ws.cell(row=i, column=1, value=k).font = Font(bold=bool(k) and i >= 11 and i <= 16)
        c = ws.cell(row=i, column=2, value=v)
        if isinstance(v, float):
            c.number_format = "0.00"
        if k == "Window start":
            c.number_format = "dd.mm.yyyy hh:mm:ss"
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 34

    bs = wb.create_sheet("Blocks")
    names = ["Block start", "Q [kWh]", "W comp [kWh]", "W [kWh]", "COP comp", "COP", "Setpoint max",
             "P comp [W]", "T3 [°C]", "Trusted", "Complete"]
    _header(bs, 1, names)
    for i, (ts, r) in enumerate(b.iterrows(), start=2):
        vals = [ts.to_pydatetime(), r["Q"], r["W"], r["W_total"], r["cop"], r["cop_total"], r["nast_spr"], r["P"],
                r["t3"], bool(r["valid_total"]), bool(r["complete"])]
        for j, v in enumerate(vals, start=1):
            c = bs.cell(row=i, column=j, value=None if (isinstance(v, float) and pd.isna(v)) else v)
            c.number_format = ["dd.mm.yyyy hh:mm:ss", "0.0000", "0.0000", "0.0000", "0.00", "0.00", "0.00",
                               "0", "0.0", "General", "General"][j - 1]
            if not (r["valid_total"] and r["complete"]):
                c.fill = UNTRUSTED
                c.font = Font(italic=True, color="5B6B76")
    bs.freeze_panes = "B2"
    for j, wdt in enumerate([20, 10, 13, 10, 10, 9, 13, 11, 9, 9, 10], start=1):
        bs.column_dimensions[get_column_letter(j)].width = wdt
    if len(b):
        chart = LineChart()
        chart.title = "COP per block"
        chart.y_axis.title = "COP"
        chart.x_axis.title = "block"
        chart.height, chart.width = 8, 18
        data = Reference(bs, min_col=5, max_col=6, min_row=1, max_row=len(b) + 1)
        chart.add_data(data, titles_from_data=True)
        ws.add_chart(chart, "D3")

    if not w.empty:
        tw = wb.create_sheet("Window")
        cols = ["t1", "t2", "t3", "t4", "t5", "rh_1", "rh_2", "rh_3", "rh_4", "rh_5", "i_1", "i_2", "i_3", "i_4",
                "i_5", "p_ssania", "p_tloczenia", "superheat", "Moc_Czynna", "nast_spr", "nawiew", "wywiew"]
        _header(tw, 1, ["Time"] + cols)
        for i, (ts, r) in enumerate(w[cols].iterrows(), start=2):
            tw.cell(row=i, column=1, value=ts.to_pydatetime()).number_format = "dd.mm.yyyy hh:mm:ss"
            for j, c in enumerate(cols, start=2):
                v = r[c]
                tw.cell(row=i, column=j, value=None if pd.isna(v) else float(v))
        tw.freeze_panes = "B2"
        tw.column_dimensions["A"].width = 20

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
