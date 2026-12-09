"""Corporate component: the Python port must reproduce Project 1's JavaScript engine
exactly before any capstone change (known answers from engine.cjs, run 2026-12-09)."""
from dataclasses import replace
from datetime import date

import pytest

from desk import corporate as c

P1 = {"base": 344.196361178531, "low": 210.55983521130713, "high": 489.7215817276402,
      "ev": 147784.0526201039, "reverse_g": 0.07073519634590894}
P1_GRID_ROW_75 = [348.77, 360.9, 375.31, 392.76, 414.36]


@pytest.fixture(scope="module")
def d():
    return c.load_p1_inputs()


def test_project1_known_answers(d):
    v = c.value(d)
    assert v.price == pytest.approx(P1["base"], abs=1e-9)
    assert v.ev == pytest.approx(P1["ev"], abs=1e-6)
    assert c.value(d, d["cases"]["low"]).price == pytest.approx(P1["low"], abs=1e-9)
    assert c.value(d, d["cases"]["high"]).price == pytest.approx(P1["high"], abs=1e-9)
    assert c.reverse_growth(d) == pytest.approx(P1["reverse_g"], abs=1e-12)
    assert [round(x, 2) for x in c.sensitivity(d)[1]["values"]] == P1_GRID_ROW_75
    assert v.action == "DO NOT INITIATE"


def test_statements_articulate_and_checks_bite(d):
    f = c.forecast(d)
    for y in f["years"]:
        assert abs(y["bsResidual"]) < 1e-5 and abs(y["cashResidual"]) < 1e-5
    broken = {**d, "historical": {**d["historical"], "cash": d["historical"]["cash"] + 1}}
    with pytest.raises(c.ValuationError):
        c.forecast(broken)


def test_driver_bounds_refuse(d):
    with pytest.raises(c.ValuationError):
        c.value(d, {"terminalGrowth": 0.05})
    with pytest.raises(c.ValuationError):
        c.value(d, {"compGrowthFY2027": 0.20})


def test_special_dividend_moves_value_by_the_dividend(d):
    m = c.Market(date(2026, 11, 30), 1079.73, "close", 443.129349, 13300.0, 30.0)
    with_div = c.value(d, {"rf": 0.0493, "beta": 0.85}, m).price
    without = c.value(d, {"rf": 0.0493, "beta": 0.85}, replace(m, special_dividend_total=0.0)).price
    assert without - with_div == pytest.approx(13300.0 / 444.427, abs=0.01)


def test_implied_return_is_the_rate_that_prices_the_cash_flows(d):
    m = c.Market.project1(d)
    r = c.implied_wacc(d, {}, m)
    f = c.forecast(d, {})
    per_share = c._value_at_rate(d, f, m, r, f["parameters"]["terminalGrowth"])[2]
    assert per_share == pytest.approx(m.price, rel=1e-6)
    # beta moves the DCF value and the required return, never the implied return
    k1 = c.implied_cost_of_equity(d, {"beta": 0.5}, m)
    k2 = c.implied_cost_of_equity(d, {"beta": 1.2}, m)
    assert k1 == pytest.approx(k2, abs=1e-12)


def test_higher_price_lowers_implied_return(d):
    m = c.Market.project1(d)
    assert c.implied_cost_of_equity(d, {}, replace(m, price=1200)) < c.implied_cost_of_equity(d, {}, m)
