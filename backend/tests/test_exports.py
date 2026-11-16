import io
import zipfile

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.main import app

client = TestClient(app)
API = "/api/v1"
WINDOW = {"start": "2025-02-22T08:24:58", "minutes": 30}


def _zip(**body):
    r = client.post(f"{API}/datasets/demo/export/figures", json={**WINDOW, **body})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    return zipfile.ZipFile(io.BytesIO(r.content))


def test_figures_zip_contents():
    z = _zip(kinds=["window", "blocks", "cycle"], format="svg", lang="pl")
    names = set(z.namelist())
    for f in ("parameters.txt", "window/temperatures.svg", "window/humidity.svg", "window/enthalpy.svg",
              "window/pressures.svg", "window/cop_running.svg", "window/data.csv", "blocks/cop_blocks.svg",
              "blocks/blocks.csv", "cycle/data.csv"):
        assert f in names
    assert any(n.startswith("cycle/cycle_") and n.endswith(".svg") for n in names)
    svg = z.read("window/temperatures.svg").decode()
    assert svg.lstrip().startswith("<?xml") and "Temperatura" in svg


def test_english_png_and_parameters():
    z = _zip(kinds=["blocks"], format="png", lang="en", cop={"mode": "corrected"})
    assert z.read("blocks/cop_blocks.png")[:8] == b"\x89PNG\r\n\x1a\n"
    params = z.read("parameters.txt").decode()
    assert "corrected" in params and "0.468" in params


def test_record_figures():
    z = _zip(kinds=["record"], format="pdf")
    assert z.read("record/cop_record.pdf")[:4] == b"%PDF"
    assert "record/hourly.csv" in z.namelist()


def test_workbook():
    r = client.post(f"{API}/datasets/demo/export/xlsx", json=WINDOW)
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Summary", "Blocks", "Window"]
    blocks = wb["Blocks"]
    assert blocks.max_row - 1 in (15, 16, 17)
    assert wb["Summary"]["B11"].value == pytest.approx(3.5, abs=0.3)
    assert wb["Window"].max_row > 800


def test_export_outside_record():
    r = client.post(f"{API}/datasets/demo/export/xlsx", json={"start": "2024-01-01T00:00:00"})
    assert r.status_code == 422
