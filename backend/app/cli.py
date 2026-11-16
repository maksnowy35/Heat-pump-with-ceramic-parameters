"""Command line: the same analysis without the browser, for batch work on report files.

    python -m app.cli summary  report1.xlsx [report2.xlsx ...]
    python -m app.cli windows  report.xlsx [-n 8] [--minutes 30]
    python -m app.cli cop      report.xlsx --start "22.02.2025 08:24:58" [--minutes 30] [--mode corrected]
    python -m app.cli figures  report.xlsx --start "22.02.2025 08:24:58" -o figures/ [--lang en] [--format png]
"""
import argparse
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

from . import __version__
from .core import cop, dataset, exports, windows


def _load(paths: list[str]) -> pd.DataFrame:
    files = [(p, Path(p).read_bytes()) for p in paths]
    return dataset.derive(dataset.load(files))


def _start(text: str) -> pd.Timestamp:
    try:
        return pd.to_datetime(text, format=dataset.TIME_FORMAT)
    except ValueError:
        return pd.Timestamp(text)


def cmd_summary(a) -> int:
    df = _load(a.reports)
    s = dataset.summarize(df)
    print(f"{s.rows} rows, {s.start} - {s.end}, every {s.sampling_s:g} s")
    print(f"compressor on {s.compressor_on:.0%} of the rows, T3 {s.t_out_range[0]:.1f} ... {s.t_out_range[1]:.1f} °C")
    print(f"rows without supply/exhaust flags: {s.missing_flags}")
    for g in s.gaps:
        print(f"gap {g[0]} -> {g[1]} ({g[2]} h)")
    return 0


def cmd_windows(a) -> int:
    df = _load(a.reports)
    for c in windows.suggest(df, a.minutes, a.n):
        print(f"{pd.Timestamp(c.start):%d.%m.%Y %H:%M:%S}  T3 {c.t3_mean:5.1f} °C  σ(T3) {c.t3_std:.2f} K")
    return 0


def cmd_cop(a) -> int:
    df = _load(a.reports)
    t0 = _start(a.start)
    w = df.loc[t0: t0 + pd.Timedelta(minutes=a.minutes)]
    if w.empty:
        print("no data in this window", file=sys.stderr)
        return 1
    b = cop.blocks(w, cop.settings(a.mode))
    s = cop.block_summary(b)
    for ts, r in b.iterrows():
        flag = "" if r["valid_total"] and r["complete"] else "  (not trusted)"
        print(f"{ts:%H:%M:%S}  COP {r['cop_total']:5.2f}  comp {r['cop']:5.2f}  P {r['P']:5.0f} W{flag}")
    print(f"COP {s['cop_total']:.2f} with fan and automation, {s['cop']:.2f} compressor alone, "
          f"{s['valid']}/{s['blocks']} blocks, T3 {s['t_out']:.1f} °C ({a.mode})")
    return 0


def cmd_figures(a) -> int:
    df = _load(a.reports)
    data = exports.figures_zip(df, ", ".join(a.reports), _start(a.start), a.minutes, a.kinds, a.format, a.lang,
                               cop.settings(a.mode), __version__)
    out = Path(a.output)
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(out)
        print(f"{len(z.namelist())} files in {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli", description="HeatFlip from the command line")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("summary", help="what is in the reports")
    s.add_argument("reports", nargs="+")
    s.set_defaults(fn=cmd_summary)

    s = sub.add_parser("windows", help="steady windows across the outdoor temperatures")
    s.add_argument("reports", nargs="+")
    s.add_argument("-n", type=int, default=8)
    s.add_argument("--minutes", type=int, default=30)
    s.set_defaults(fn=cmd_windows)

    for name, fn, helptext in (("cop", cmd_cop, "COP per block for a window"),
                               ("figures", cmd_figures, "figures of a window in the style of the thesis")):
        s = sub.add_parser(name, help=helptext)
        s.add_argument("reports", nargs="+")
        s.add_argument("--start", required=True, help='"dd.mm.yyyy HH:MM:SS" or ISO')
        s.add_argument("--minutes", type=float, default=30)
        s.add_argument("--mode", choices=["scripts", "corrected"], default="scripts")
        if name == "figures":
            s.add_argument("-o", "--output", default="figures")
            s.add_argument("--kinds", nargs="+", default=["window", "blocks", "cycle"], choices=list(exports.KINDS))
            s.add_argument("--format", choices=["svg", "png", "pdf"], default="svg")
            s.add_argument("--lang", choices=["pl", "en"], default="pl")
        s.set_defaults(fn=fn)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
