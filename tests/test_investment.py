"""Investment component: Project 2's engine reused - parity with its submitted result,
no look-ahead, the point-in-time signal and the new single-name cap."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from desk import investment as e
from desk.system import load_prices, load_vintages


@pytest.fixture(scope="module")
def px():
    return load_prices()


@pytest.fixture(scope="module")
def vin():
    return load_vintages()


def test_project2_parity_on_its_own_review_date(px, vin):
    d = e.decide(px[e.TICKERS], vin, "2026-09-30", replace(e.MAPLE, max_weight=()))
    assert e.fmt_w(d.result.weights) == "75 / 0 / 0 / 25"
    assert d.result.exp_return == pytest.approx(0.0604, abs=0.00005)   # Project 2: 6.04%
    assert d.result.worst12 == pytest.approx(-0.132, abs=0.0005)        # Project 2: -13.2%


# Lab 14 / Lab 15 Meridian training inputs (course known answers, reused from Project 2's tests)
M_ASSETS = ["Bills", "10-year", "IG", "Equity"]
M_MU = np.array([0.035, 0.043, 0.050, 0.080])
M_VOL = np.array([0.005, 0.07, 0.06, 0.16])
M_CORR = np.array([[1.00, 0.10, 0.05, 0.00], [0.10, 1.00, 0.80, -0.10],
                   [0.05, 0.80, 1.00, 0.25], [0.00, -0.10, 0.25, 1.00]])
MERIDIAN = e.Mandate(target_return=0.065, reserve_min=0.03, reserve_assets=("Bills", "10-year"),
                     loss_limit=None, annual_cost_bps=0.0, max_weight=())


def test_lab14_and_lab15_known_answers_still_hold():
    inp = e.Inputs(assets=M_ASSETS, mu=M_MU, cov=e.cov_from_corr(M_VOL, M_CORR))
    w = np.array([0, 0, 0.4, 0.6])
    assert round(e.port_vol(w, inp.cov) * 100, 2) == 10.46     # 9.90 = correlation term missing
    res = e.search(inp, MERIDIAN)
    assert [round(x * 100) for x in res.weights] == [0, 20, 25, 55]
    assert (round(res.exp_return * 100, 2), round(res.vol * 100, 2)) == (6.51, 9.44)


def test_no_look_ahead(px):
    r = e.monthly_returns(px)
    assert e.returns_through(r, "2026-09-30").index.max() <= pd.Timestamp("2026-09-30")


def test_stale_gs2_vintage_refused(vin):
    with pytest.raises(e.DataGateError):
        e.gs2_as_known(vin, "2026-11-15")
    assert e.gs2_as_known(vin, "2026-11-30").value == pytest.approx(0.0474)


def test_single_name_cap_is_a_hard_rule(px, vin):
    m = replace(e.MAPLE, max_weight=(("COST", 0.05),))
    d = e.decide(px, vin, "2026-11-30", m, mu_override={"COST": 0.30})
    assert d.result.weights[d.inputs.assets.index("COST")] <= 0.05 + 1e-12


def test_data_gate_refuses_a_gap(tmp_path, px):
    bad = px.drop(px.index[100]).reset_index()
    bad["date"] = bad["date"].dt.strftime("%Y-%m-%d")
    p = tmp_path / "p.csv"
    bad.to_csv(p, index=False)
    with pytest.raises(e.DataGateError):
        e.load_prices(p)
