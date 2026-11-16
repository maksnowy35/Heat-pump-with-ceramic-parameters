from app import cli
from app.core import dataset
from tests.conftest import make_record


def _report(tmp_path):
    f = tmp_path / "report.xlsx"
    f.write_bytes(dataset.to_excel(make_record(minutes=40, start="2025-03-02 08:00:00")))
    return str(f)


def test_summary_and_cop(tmp_path, capsys):
    rep = _report(tmp_path)
    assert cli.main(["summary", rep]) == 0
    assert "1200 rows" in capsys.readouterr().out
    assert cli.main(["cop", rep, "--start", "02.03.2025 08:00:00", "--minutes", "30"]) == 0
    out = capsys.readouterr().out
    assert "COP" in out and "(scripts)" in out


def test_figures(tmp_path, capsys):
    rep = _report(tmp_path)
    out = tmp_path / "fig"
    assert cli.main(["figures", rep, "--start", "02.03.2025 08:00:00", "-o", str(out), "--kinds", "blocks",
                     "--format", "png", "--lang", "en"]) == 0
    assert (out / "blocks" / "cop_blocks.png").exists() and (out / "parameters.txt").exists()


def test_window_outside(tmp_path, capsys):
    assert cli.main(["cop", _report(tmp_path), "--start", "01.01.2024 00:00:00"]) == 1
