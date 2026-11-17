import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core import dataset, effectiveness, psychro, uncertainty
from app.core.cop import settings
from app.main import app
from tests.conftest import make_record

client = TestClient(app)


@pytest.fixture(scope="module")
def w():
    return dataset.derive(make_record(minutes=30, start="2025-03-02 08:00:00"))


def test_flow_only_gives_its_own_uncertainty(w):
    ins = uncertainty.Instruments(t_limit=0, rh_limit=0, rh_limit_outside=0, p_limit_w=0)
    b = uncertainty.gum(w, ins=ins)
    assert b.u_rel == pytest.approx(0.05 / np.sqrt(3), rel=1e-6)


def test_temperature_sensitivity_matches_a_direct_perturbation(w):
    b = uncertainty.gum(w)
    row = next(r for r in b.rows if r["input"] == "T2")
    w2 = w.copy()
    w2["t2"] += 0.1
    w2["i_2"] = psychro.enthalpy(w2["t2"].to_numpy(), w2["rh_2"].to_numpy())
    w2["delta_i"] = w2["i_2"] - w2["i_3"]
    b2 = uncertainty.gum(w2)
    assert (b2.q_kwh - b.q_kwh) / 0.1 == pytest.approx(row["sensitivity"], rel=0.01)


def test_monte_carlo_agrees_with_gum(w):
    b = uncertainty.gum(w)
    mc = uncertainty.monte_carlo(w, n=6000)
    assert mc.mean == pytest.approx(b.cop, rel=0.01)
    assert mc.std / mc.mean == pytest.approx(b.u_rel, rel=0.08)
    assert sum(mc.counts) == 6000


def test_shares_add_up(w):
    b = uncertainty.gum(w)
    assert sum(r["share"] for r in b.rows) == pytest.approx(1.0)


def test_demo_window_order_of_the_paper():
    """The paper gives U = 8.9 % (k = 2) on the heating capacity, dominated by air flow and humidity."""
    r = client.post("/api/v1/datasets/demo/uncertainty", json={"start": "2025-02-24T05:35:00", "n": 1000}).json()
    assert 0.06 < 2 * r["u_rel_q"] < 0.14
    top2 = sorted(r["rows"], key=lambda x: -x["share"])[:2]
    assert {t["input"] for t in top2} <= {"air flow", "RH2", "RH3"}


def test_effectiveness_of_an_ideal_and_a_half_regenerator():
    r = make_record(minutes=20, t3=0.0, rh3=0.8)
    r["t1"] = 20.0
    r["nast_spr"] = 0.0
    for eta in (1.0, 0.5):
        r["t2"] = 0.0 + eta * 20.0
        c = effectiveness.per_cycle(dataset.derive(r))
        assert c["eta_t"].median() == pytest.approx(eta, abs=1e-6)
        assert not c["compressor"].any()


def test_demo_regenerator_alone_above_90_percent():
    body = client.post("/api/v1/datasets/demo/effectiveness", json={}).json()
    assert len(body["periods"]) == 1
    assert 0.88 < body["periods"][0]["eta_t"] < 0.95
    assert len(body["hours"]) == len(body["eta_t"]) > 1000


def test_cop_vs_tout_has_error_bars():
    pts = client.post("/api/v1/datasets/demo/cop-vs-tout", json={}).json()
    u = [p["u_rel"] for p in pts]
    assert all(0.03 < x < 0.12 for x in u)
    assert u[-1] > u[0]          # smaller enthalpy rise at higher T3, larger relative uncertainty
